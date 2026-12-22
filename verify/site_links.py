#!/usr/bin/env python3
"""Verify internal site links, HTML fragments, sitemap URLs, and twist-j links.

Standard library only. Offline against the local site checkout, and when
--canon-repo DIR (or TWISTJ_CANON_REPO) is set, also checks every
github.com/mathorn1973/twist-j and raw.githubusercontent.com/mathorn1973/twist-j
blob/tree/raw path and #L<a>(-L<b>) line range against that Git repository.
"""

import argparse
import os
import posixpath
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

SITE_ROOT = Path(__file__).resolve().parents[1]
SITE_ORIGIN = "https://twistj.com"
TWISTJ_REPO_URL = "https://github.com/mathorn1973/twist-j/"
TWISTJ_RAW_URL = "https://raw.githubusercontent.com/mathorn1973/twist-j/"

SKIP_DIR_PARTS = {".git", "node_modules", "__pycache__"}
SKIP_SCHEMES = {"mailto", "tel", "data", "javascript", "twistj-lab"}

# App pages that interpret hash fragments dynamically (not static element IDs).
DYNAMIC_HASH_PATHS = {
    "evo/index.html",
    "fractal/index.html",
    "pentaplex/index.html",
    "oq/index.html",
}


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []

    def handle_starttag(self, tag, attrs):
        attr_map = dict(attrs)
        if attr_map.get("id"):
            self.ids.add(attr_map["id"])
        if tag == "a" and attr_map.get("name"):
            self.ids.add(attr_map["name"])
        for key in ("href", "src"):
            val = attr_map.get(key)
            if val is not None:
                self.links.append((tag, key, val))
        if tag == "link" and attr_map.get("rel") == "canonical" and attr_map.get("href"):
            pass


def iter_site_files():
    for path in sorted(SITE_ROOT.rglob("*")):
        if not path.is_file():
            continue
        rel_parts = path.relative_to(SITE_ROOT).parts
        if any(part in SKIP_DIR_PARTS for part in rel_parts):
            continue
        yield path


def parse_html_pages():
    pages = {}
    for path in iter_site_files():
        if path.suffix.lower() != ".html":
            continue
        rel = path.relative_to(SITE_ROOT).as_posix()
        parser = PageParser()
        parser.feed(path.read_text(encoding="utf-8"))
        parser.close()
        pages[rel] = parser
    return pages


def extract_markdown_and_text_links(path: Path):
    text = path.read_text(encoding="utf-8")
    urls = []
    if path.suffix.lower() == ".md":
        for match in re.finditer(r"\[[^\]]*\]\(([^)\s]+)\)", text):
            urls.append(match.group(1))
    else:
        for match in re.finditer(r"\((https?://[^)\s]+)\)", text):
            urls.append(match.group(1))
    return urls


def resolve_local_path(source_rel: str, target_path: str):
    """Map a local href/src path or twistj.com path to a repo-relative path."""
    if not target_path:
        return source_rel
    decoded = unquote(target_path)
    if decoded.startswith("/"):
        norm = posixpath.normpath(decoded.lstrip("/"))
    else:
        base_dir = posixpath.dirname(source_rel)
        norm = posixpath.normpath(posixpath.join(base_dir, decoded))
    if norm in ("", "."):
        return "index.html"
    if norm.startswith("../"):
        return None
    full = SITE_ROOT / norm
    if full.is_dir():
        idx = posixpath.join(norm, "index.html")
        return idx if (SITE_ROOT / idx).is_file() else None
    if full.is_file():
        return norm
    return None


def git_check_cache(canon_repo: Path):
    ref_exists = {}
    tree_cache = {}
    blob_lines = {}

    def ref_ok(ref: str) -> bool:
        if ref in ref_exists:
            return ref_exists[ref]
        candidates = (ref, f"refs/tags/{ref}", f"refs/heads/{ref}", f"refs/remotes/origin/{ref}")
        for cand in candidates:
            res = subprocess.run(
                ["git", "-C", str(canon_repo), "rev-parse", "--verify", "--quiet", f"{cand}^{{commit}}"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if res.returncode == 0:
                ref_exists[ref] = res.stdout.decode("utf-8").strip()
                return True
        ref_exists[ref] = None
        return False

    def check_target(kind: str, ref: str, path: str, line_start=None, line_end=None):
        if not ref_ok(ref):
            return f"unknown twist-j ref {ref!r}"
        commit = ref_exists[ref]
        obj = f"{commit}:{path}"
        key = (commit, path)
        if key not in tree_cache:
            res = subprocess.run(
                ["git", "-C", str(canon_repo), "cat-file", "-t", obj],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            tree_cache[key] = res.stdout.decode("utf-8").strip() if res.returncode == 0 else None
        obj_type = tree_cache[key]
        if obj_type is None:
            return f"missing path {path!r} at {ref}"
        if kind == "tree" and obj_type != "tree":
            return f"expected directory for tree link {path!r} at {ref}, got {obj_type}"
        if kind == "blob" and obj_type != "blob":
            return f"expected file for blob link {path!r} at {ref}, got {obj_type}"
        if line_start is not None:
            if obj_type != "blob":
                return f"line anchor on non-blob {path!r} at {ref}"
            if key not in blob_lines:
                res = subprocess.run(
                    ["git", "-C", str(canon_repo), "show", obj],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )
                if res.returncode != 0:
                    return f"cannot read blob {path!r} at {ref}"
                blob_lines[key] = len(res.stdout.splitlines())
            total = blob_lines[key]
            end = line_end if line_end is not None else line_start
            if line_start < 1 or end < line_start or end > total:
                return f"line range #L{line_start}" + (f"-L{line_end}" if line_end else "") + f" out of bounds (1..{total}) in {path}@{ref}"
        return None

    return check_target


def parse_twistj_url(url: str):
    parts = urlsplit(url)
    base = f"{parts.scheme}://{parts.netloc}{parts.path}"
    if base.startswith(TWISTJ_REPO_URL):
        rest = base[len(TWISTJ_REPO_URL):]
        match = re.match(r"^(blob|tree)/([^/]+)/(.+)$", rest)
        if not match:
            return None
        kind, ref, path = match.group(1), unquote(match.group(2)), unquote(match.group(3)).rstrip("/")
    elif base.startswith(TWISTJ_RAW_URL):
        rest = base[len(TWISTJ_RAW_URL):]
        match = re.match(r"^([^/]+)/(.+)$", rest)
        if not match:
            return None
        kind, ref, path = "blob", unquote(match.group(1)), unquote(match.group(2)).rstrip("/")
    else:
        return None

    line_start = line_end = None
    frag_match = re.fullmatch(r"L(\d+)(?:-L(\d+))?", parts.fragment)
    if frag_match:
        line_start = int(frag_match.group(1))
        line_end = int(frag_match.group(2)) if frag_match.group(2) else None
    return kind, ref, path, line_start, line_end


def check_url(source_rel: str, raw_url: str, pages: dict, canon_checker, errors: list, stats: dict):
    url = raw_url.strip()
    if not url:
        return
    if url.startswith(("{{", "${")):
        return
    parts = urlsplit(url)
    if parts.scheme in SKIP_SCHEMES:
        return

    if parts.scheme in ("http", "https"):
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin == SITE_ORIGIN:
            target = resolve_local_path(source_rel, parts.path if parts.path.startswith("/") else "/" + parts.path)
            if target is None:
                errors.append(f"{source_rel}: broken twistj.com URL {url}")
                return
            stats["local"] += 1
            if parts.fragment and target in pages and target not in DYNAMIC_HASH_PATHS:
                frag = unquote(parts.fragment)
                if frag not in pages[target].ids:
                    errors.append(f"{source_rel}: missing fragment #{frag} in {target} (from {url})")
                else:
                    stats["fragments"] += 1
            return
        if canon_checker is not None:
            parsed = parse_twistj_url(url)
            if parsed is not None:
                kind, ref, path, ls, le = parsed
                err = canon_checker(kind, ref, path, ls, le)
                if err:
                    errors.append(f"{source_rel}: {url} -> {err}")
                else:
                    stats["twistj"] += 1
        return

    # Relative or root-relative link
    target = resolve_local_path(source_rel, parts.path)
    if target is None:
        errors.append(f"{source_rel}: broken local link {url}")
        return
    stats["local"] += 1
    if parts.fragment and target in pages and target not in DYNAMIC_HASH_PATHS:
        frag = unquote(parts.fragment)
        if frag not in pages[target].ids:
            errors.append(f"{source_rel}: missing fragment #{frag} in {target} (from {url})")
        else:
            stats["fragments"] += 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--canon-repo",
        type=Path,
        default=Path(os.environ["TWISTJ_CANON_REPO"]) if os.environ.get("TWISTJ_CANON_REPO") else None,
        help="Optional path to mathorn1973/twist-j checkout (or set TWISTJ_CANON_REPO).",
    )
    args = parser.parse_args()

    pages = parse_html_pages()
    canon_checker = git_check_cache(args.canon_repo.resolve()) if args.canon_repo else None
    errors = []
    stats = {"local": 0, "fragments": 0, "twistj": 0, "sitemap": 0}

    for rel, parsed in sorted(pages.items()):
        for _tag, key, val in parsed.links:
            if key == "canonical":
                check_url(rel, val, pages, canon_checker, errors, stats)
            else:
                check_url(rel, val, pages, canon_checker, errors, stats)

    for doc_rel in ("llms.txt", "logos/logos.md"):
        doc_path = SITE_ROOT / doc_rel
        if doc_path.is_file():
            for url in extract_markdown_and_text_links(doc_path):
                check_url(doc_rel, url, pages, canon_checker, errors, stats)

    sitemap_path = SITE_ROOT / "sitemap.xml"
    if sitemap_path.is_file():
        tree = ET.parse(sitemap_path)
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        for loc in tree.findall(".//s:loc", ns):
            url = (loc.text or "").strip()
            parts = urlsplit(url)
            target = resolve_local_path("sitemap.xml", parts.path.lstrip("/") or "index.html")
            if target is None:
                errors.append(f"sitemap.xml: missing target for {url}")
            else:
                stats["sitemap"] += 1

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(f"Link check FAILED with {len(errors)} error(s).", file=sys.stderr)
        return 1

    extra = f", {stats['twistj']} twist-j links/lines" if canon_checker else " (twist-j check skipped: no --canon-repo)"
    print(
        f"Verified {len(pages)} HTML pages, {stats['local']} local links, "
        f"{stats['fragments']} fragments, {stats['sitemap']} sitemap URLs{extra}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
