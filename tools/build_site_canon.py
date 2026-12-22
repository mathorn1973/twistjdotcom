#!/usr/bin/env python3
"""Generate Canon-coupled site pages from twist-j STATUS.md and REGISTRY.tsv.

Standard library only. Writes deterministic UTF-8 with LF line endings.

Targets:
  index.html
  llms.txt
  questions/index.html
  canon/index.html

Usage:
  python3 -B tools/build_site_canon.py --canon-repo /path/to/twist-j
  python3 -B tools/build_site_canon.py --canon-repo /path/to/twist-j --check
"""

import argparse
import csv
import hashlib
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

SITE_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_DIR = SITE_ROOT / "tools" / "site_templates"
REPO_URL = "https://github.com/mathorn1973/twist-j"
STATUS_ORDER = ("T", "D", "C", "H", "O", "F")

REQUIRED_STATUS_FIELDS = (
    "STATE",
    "CANON",
    "AUTHORITY",
    "TAG",
    "CONTENT_COMMIT",
    "CANON_SHA256",
    "CANON_BYTES",
)

TEMPLATE_OUTPUTS = (
    ("index.html.tmpl", "index.html"),
    ("llms.txt.tmpl", "llms.txt"),
    ("questions_index.html.tmpl", "questions/index.html"),
    ("canon_index.html.tmpl", "canon/index.html"),
)

AGENT_CARD_BASE = {
    "name": "TWIST-J",
    "hub": "https://twistj.com",
    "axiom": {
        "statement": "J = 1 + zeta_5^2",
        "label": "axiom",
    },
    "twist_unit": {
        "j": "zeta_5 = exp(2*pi*i/5)",
        "relation": "j^5 = 1",
        "label": "definition",
    },
    "architecture": {
        "state_space": "Omega = N_0 x F_5^6",
        "update": "autonomous deterministic map U: Omega -> Omega",
        "normative_kind": "definition",
        "declared_separately_from_axiom": True,
        "uniquely_derived_from_J": False,
    },
    "kernel": {
        "claim_id": "J-STEP",
        "basis": ["1", "j", "j^2", "j^3"],
        "matrix_rows_M_J": [
            [1, 0, -1, 1],
            [0, 1, -1, 0],
            [1, 0, 0, 0],
            [0, 1, -1, 1],
        ],
        "entries": "{-1, 0, 1}",
        "det": 1,
        "trace": 3,
        "charpoly": "x^4 - 3*x^3 + 4*x^2 - 2*x + 1",
        "step_rule": "(a,b,c,d) -> (a-c+d, b-c, a, b-c+d)",
        "cost_per_step": "4 additions, 0 multiplications",
        "label": "T",
        "verifier": "https://twistj.com/verify/kernel_identities.py",
    },
    "polar": {
        "modulus": "1/phi",
        "argument": "2*pi/5",
        "label": "identity",
    },
    "identities": [
        "J*phi = j",
        "(J-1)^3 = j",
        "J^5 = phi^(-5)",
        "pi = -5i*Li_1(J)",
        "phi = -j^2 - j^3",
    ],
    "decomposition": {
        "measure_split": "the trace and conformal directions carry Gram weight 1/p, the spatial base ker(Tr) carries weight 1, and d/(d + 1) = 3/4 exactly",
        "measure_split_id": "MEASURE-SPATIAL-ONLY",
        "measure_split_label": "T",
        "cell_reading": "time is the clock tick; space is the three F_5 directions of ker Tr_4",
        "cell_reading_id": "KERNEL-CELL-DICTIONARY",
        "cell_reading_label": "D",
    },
    "reading": {
        "statements": [
            "Time is a counter.",
            "Space is read through commutators.",
            "The modulus and argument of J are read as two abelian force channels; no uniqueness or completeness is claimed.",
        ],
        "dictionary_ids": [
            "TIME-CUT-READING",
            "AXIOM-PROJECTION-DICTIONARY",
            "FORCE-AS-CURVATURE",
        ],
        "label": "D",
    },
    "decoder": {
        "kind": "typed partial interface",
        "input": "forward U-orbits",
        "order": ["matter", "geometry", "clock"],
        "feeds_back_into_update": False,
        "totality": "open",
        "reading_family_classification": "open",
        "overlap_compatibility": "open",
        "physical_completeness": "open",
        "global_uniqueness_required": False,
    },
    "parameters": "the declared architecture contains no fitted dimensionless parameter; its one SI calibration anchor is the electron mass",
    "status_taxonomy": {
        "order": "T-LOCK > T > D > C > H > O > F",
        "T-LOCK": "immutable theorem",
        "T": "theorem proved",
        "D": "derived",
        "C": "computationally verified at finite range",
        "H": "hypothesis with explicit falsification condition",
        "O": "open obligation",
        "F": "falsified, archived as first-class result",
        "LOCK": "immutable datum",
        "rule": "no summary is stronger than its label",
        "public_maximum": "T",
        "public_note": "the public line carries no T-LOCK; internal LOCK grade data enters at its evidential grade",
    },
    "sources": {
        "canon": "https://twistj.com/canon/",
        "canon_core": "https://twistj.com/canon/core/",
        "canon_status": f"{REPO_URL}/blob/main/STATUS.md",
        "canon_source": "https://raw.githubusercontent.com/mathorn1973/twist-j/main/canon/CANON.md",
        "canon_release": f"{REPO_URL}/releases",
        "agent_index": "https://twistj.com/llms.txt",
        "open_frontier_lab": "https://twistj.com/lab/",
        "lab_agent_instructions": "https://twistj.com/lab/agent.md",
        "lab_agent_manual": "https://twistj.com/lab/agent/",
        "questions": "https://twistj.com/questions/",
        "manifest": "https://twistj.com/manifest/",
        "orcid": "https://orcid.org/0009-0008-5463-278X",
        "code": REPO_URL,
        "canon_registry": f"{REPO_URL}/blob/main/canon/REGISTRY.tsv",
        "canon_frontier": f"{REPO_URL}/blob/main/canon/FRONTIER.md",
        "kernel_verifier": "https://twistj.com/verify/kernel_identities.py",
        "kernel": "https://twistj.com/core/",
        "reading_contact": "https://twistj.com/reading/contact/",
        "logos_working_reading": "https://twistj.com/logos/",
        "papers": "https://twistj.com/papers/",
    },
    "claims": [
        {
            "id": "HYPERCHARGE-LAW",
            "label": "T",
            "claim": "Y_F = (B - L) + 2 T_3^R gives all seven standard model hypercharges exactly in Q",
        },
        {
            "id": "WEINBERG-TREE",
            "label": "T",
            "claim": "the tree value sin^2 theta_W = 3/13 = deg_f/(V + 1) exactly",
        },
        {
            "id": "WEINBERG-FORM",
            "label": "D",
            "claim": "the committed form sin^2 theta_W = 3/13 + 1/(32 pi^2 phi^4); the measured comparison stays fenced",
        },
        {
            "id": "MU-EXCHANGE-IDENTITY",
            "label": "T",
            "claim": "delta mu_tau + 240 delta mu_mu = 0 exactly in Q",
        },
        {
            "id": "ALPHA-FORM",
            "label": "D",
            "claim": "the committed form alpha = 5 S/((8 pi)^2 sqrt(s)) with S = (1 + X/5)^-5 and X = 1/(32 pi^2 phi^4)",
        },
        {
            "id": "ALPHA-VALUE-DIGITS",
            "label": "C",
            "claim": "the value of the committed form enclosed by exact integer interval arithmetic; the sub ppb CODATA window is a fenced measured witness and moves no status",
        },
        {
            "id": "COSMOLOGY-REGISTER",
            "label": "D",
            "claim": "the committed observable-list forms include w = -14/15 and Omega_b = pi^2/200 with measured comparisons fenced, not a density-character selector; the flat-wCDM constant-w empirical reading w_DE(a) = -14/15 is falsified in DE-W-CONSTANT [F], while typed homogeneous density-character selection remains open in DE-CONFORMAL-WEIGHT [O]",
        },
        {
            "id": "DE-W-CONSTANT",
            "label": "F",
            "claim": "the flat-wCDM constant-w empirical reading w_DE(a) = -14/15 (equivalently rho_DE proportional to a^(-1/5)) is falsified at its preregistered 322/125 bar by DESI DR2 + CMB (|z| = 365/108); this fires only that empirical constant-w reading, not COSMOLOGY-REGISTER [D] or the open formal selection obligation DE-CONFORMAL-WEIGHT [O]",
        },
        {
            "id": "DE-TRACE-DENSITY-UNDERDETERMINATION",
            "label": "T",
            "claim": "FRW continuity alone does not select a unique rational dark-energy density character",
        },
        {
            "id": "DE-CONFORMAL-WEIGHT",
            "label": "O",
            "claim": "typed homogeneous selection of the dark-energy density character remains open",
        },
        {
            "id": "NS-TILT",
            "label": "H",
            "claim": "the scalar tilt read as n_s - 1 = -5 alpha",
            "falsifier": "fails against CMB-S4",
        },
        {
            "id": "PHOTON-KAPPA-LEMMA",
            "label": "F",
            "claim": "the frozen universal occupancy proposition is false on the declared L4 carrier; roughening remains undecided, and no Coulomb, continuum, propagator or physical-photon conclusion follows from this result",
        },
        {
            "id": "QUANT-SUBSTRATE",
            "label": "O",
            "claim": "the Larmor gate and the Schwinger physical-realization gate on the archimedean wall stay open",
        },
        {
            "id": "H3-FINITE-REFERENCED-RECORD",
            "label": "C",
            "claim": "On six specified H3 histories the archive is stationary at both stages of ticks 4 through 13. At tick 14 the signed inputs have equal archive accounts 163 and distinct reader outputs 1/6 and -1/2. No permanent record, native trace circuit or physical interpretation is claimed.",
        },
        {
            "id": "PHOTON-CONE-CONVERGENCE",
            "label": "D",
            "claim": "For the registered weighted scalar action and projection, the incidence and temporal characteristic sets agree on the entire selected periodic carrier, including both frequency branches and the common apex.",
        },
        {
            "id": "PHOTON-MASSLESS-PHASE",
            "label": "O",
            "claim": "Establishing a mathematically massless phase from the registered five-vector and a frozen action and theorem chain remains open.",
        },
        {
            "id": "H3-ONE-SEED-MEETING",
            "label": "C",
            "claim": "For one occupied H3 site (16u,0,8v,0) with signed odd u,v on an even torus of height at least six, a collision occurs exactly when |u|=|v|. Both words reach the matched neighbour in tick 1. For equal magnitudes the first active B is B2 there in tick 11.",
        },
        {
            "id": "H3-ONE-SEED-TRANSVERSE",
            "label": "C",
            "claim": "On the 4 by 12 and 12 by 12 preparations with initial bit zero and u=v=9 and u=v=1 respectively, the first balance clears at 12. A different pair with nonzero sum holds at cuts 917 through 925 and clears at 926. The first transverse transfer occurs at 3113. The comparison ends at tick 3131.",
        },
        {
            "id": "H3-ONE-SEED-METRIC-AMBIGUITY",
            "label": "T",
            "claim": "For the same single-site (16u,0,8v,0) with signed odd u,v of equal magnitude and the same initial bit, the 12 by 24 and 16 by 18 tori have graph diameters 18 and 17. One fixed site bijection matches all words, the bit, nonzero transfers and active collisions for all time. Unused adjacencies, dimensions and distance data are excluded.",
        },
        {
            "id": "H3-BALANCED-PAIR-PROJECTION",
            "label": "T",
            "claim": "On general 2 by 2 H3 boards at Q=120, equal initial readings of the bit, global accounts and sitewise r0, CLK, r2+CORR and each word's norm, cost and residue modulo two can give different next r0 and CLK at a fixed address. The sums stay zero.",
        },
    ],
    "claims_note": "every id resolves in canon/REGISTRY.tsv on the active Canon release; no claim here is stronger than its row",
}


def read_canon_data(canon_repo: Path) -> dict:
    status_path = canon_repo / "STATUS.md"
    markdown = status_path.read_text(encoding="utf-8")
    blocks = re.findall(r"^```text\s*\n(.*?)^```\s*$", markdown, re.M | re.S)
    if not blocks:
        raise ValueError("STATUS.md is missing its activation block")
    fields = {}
    for key, value in re.findall(r"^([A-Z][A-Z_0-9]*):[ \t]*(.+)$", blocks[0], re.M):
        if key in fields:
            raise ValueError(f"Duplicate STATUS.md field: {key}")
        fields[key] = value.strip()
    missing = [k for k in REQUIRED_STATUS_FIELDS if k not in fields]
    if missing:
        raise ValueError(f"STATUS.md missing required fields: {', '.join(missing)}")
    if fields["STATE"] != "ACTIVE":
        raise ValueError(f"Expected STATE: ACTIVE in STATUS.md, got {fields['STATE']!r}")
    tag_match = re.fullmatch(r"canon-v([1-9][0-9]*)", fields["TAG"])
    if not tag_match:
        raise ValueError(f"Unexpected Canon TAG: {fields['TAG']!r}")
    version = tag_match.group(1)
    if fields["CANON"] != f"Public Canon v{version}":
        raise ValueError(f"CANON ({fields['CANON']!r}) disagrees with TAG ({fields['TAG']!r})")

    canon_bytes = (canon_repo / "canon/CANON.md").read_bytes().replace(b"\r\n", b"\n")
    expected_bytes = int(fields["CANON_BYTES"])
    expected_sha = fields["CANON_SHA256"]
    actual_sha = hashlib.sha256(canon_bytes).hexdigest()
    if len(canon_bytes) != expected_bytes or actual_sha != expected_sha:
        raise ValueError(
            f"CANON.md fingerprint mismatch: got ({len(canon_bytes)}, {actual_sha}), "
            f"STATUS.md declares ({expected_bytes}, {expected_sha})"
        )

    rows = {}
    counts = Counter()
    with (canon_repo / "canon/REGISTRY.tsv").open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        required_cols = {"claim_id", "status", "scope", "canon_section", "evidence", "falsifier"}
        if not reader.fieldnames or not required_cols.issubset(reader.fieldnames):
            raise ValueError("Unexpected REGISTRY.tsv schema")
        for idx, row in enumerate(reader, start=2):
            cid = row["claim_id"]
            if not cid or cid in rows:
                raise ValueError(f"Invalid or duplicate claim_id at line {idx}: {cid!r}")
            rows[cid] = {**row, "line": idx}
            counts[row["status"]] += 1

    unknown_statuses = set(counts) - set(STATUS_ORDER)
    if unknown_statuses:
        raise ValueError(f"Unexpected registry statuses: {sorted(unknown_statuses)}")

    frontier_text = (canon_repo / "canon/FRONTIER.md").read_text(encoding="utf-8")
    live_match = re.search(r"^Live total: (\d+)\.$", frontier_text, re.M)
    live_total = counts["H"] + counts["O"]
    if not live_match or int(live_match.group(1)) != live_total:
        raise ValueError(
            f"FRONTIER.md live total disagrees with REGISTRY.tsv H+O count ({live_total})"
        )

    repro_dir = canon_repo / "reproduce"
    repro_count = sum(1 for p in repro_dir.iterdir() if p.is_dir() and (p / "verify.py").is_file())

    return {
        "canon_title": fields["CANON"],
        "canon_tag": fields["TAG"],
        "canon_version": version,
        "content_commit": fields["CONTENT_COMMIT"],
        "total_claims": len(rows),
        "counts": {s: counts[s] for s in STATUS_ORDER},
        "live_total": live_total,
        "reproduce_count": repro_count,
        "rows": rows,
    }


def reg_url(data: dict, claim_id: str) -> str:
    row = data["rows"].get(claim_id)
    if not row:
        raise ValueError(f"Unknown claim_id in template/card: {claim_id}")
    return f"{REPO_URL}/blob/{data['canon_tag']}/canon/REGISTRY.tsv?plain=1#L{row['line']}"


def reg_span(data: dict, start_id: str, end_id: str) -> str:
    a = data["rows"].get(start_id)
    b = data["rows"].get(end_id)
    if not a or not b:
        raise ValueError(f"Unknown claim_id in span: {start_id}..{end_id}")
    if a["line"] >= b["line"]:
        raise ValueError(f"Span out of order: {start_id} (L{a['line']}) >= {end_id} (L{b['line']})")
    return f"{REPO_URL}/blob/{data['canon_tag']}/canon/REGISTRY.tsv?plain=1#L{a['line']}-L{b['line']}"


def verify_template_hygiene(template_path: Path, text: str, data: dict) -> None:
    """Reject hardcoded active Canon versions, registry counts, or REGISTRY line anchors."""
    problems = []
    active_tag = data["canon_tag"]
    active_ver = data["canon_version"]

    if re.search(rf"\b{re.escape(active_tag)}\b", text):
        problems.append(f"hardcoded active tag {active_tag!r}")
    if re.search(rf"\bv{re.escape(active_ver)}\b", text):
        problems.append(f"hardcoded active version v{active_ver}")
    if re.search(rf'"version"\s*:\s*"{re.escape(active_ver)}"', text):
        problems.append(f"hardcoded JSON-LD version {active_ver!r}")
    if re.search(r"REGISTRY\.tsv\?plain=1#L\d+", text):
        problems.append("hardcoded REGISTRY.tsv line anchor")
    if re.search(r"\b(?:two|twenty-three|twenty-five)\s+(?:live\s+)?(?:hypotheses|open obligations|claims)\b", text, re.I):
        problems.append("spelled-out registry count")

    count_nums = sorted(
        {
            str(data["total_claims"]),
            str(data["live_total"]),
            str(data["reproduce_count"]),
            *(str(data["counts"][s]) for s in ("T", "D", "C", "O", "F")),
        },
        key=len,
        reverse=True,
    )
    alt = "|".join(re.escape(n) for n in count_nums)
    count_pattern = re.compile(
        rf"\b(?:{alt})\s+(?:claims|live|hypotheses|open obligations|minimal reproductions|theorems|computations|dictionaries|falsified)\b",
        re.I,
    )
    for match in count_pattern.finditer(text):
        problems.append(f"hardcoded count phrase {match.group(0)!r}")

    if problems:
        raise ValueError(f"Template hygiene failed for {template_path.name}: {'; '.join(problems)}")


def build_agent_card(data: dict) -> str:
    card = json.loads(json.dumps(AGENT_CARD_BASE))

    def require_status(cid: str, expected: str) -> str:
        row = data["rows"].get(cid)
        if not row:
            raise ValueError(f"Agent card claim_id missing from REGISTRY.tsv: {cid}")
        if row["status"] != expected:
            raise ValueError(
                f"Agent card status mismatch for {cid}: card says [{expected}], registry says [{row['status']}]"
            )
        return reg_url(data, cid)

    card["canon_release"] = {
        "canon": data["canon_title"],
        "tag": data["canon_tag"],
        "content_commit": data["content_commit"],
        "total_claims": data["total_claims"],
        "status_counts": data["counts"],
        "live_total": data["live_total"],
    }
    card["kernel"]["source"] = require_status(card["kernel"]["claim_id"], card["kernel"]["label"])
    card["decomposition"]["measure_split_source"] = require_status(
        card["decomposition"]["measure_split_id"],
        card["decomposition"]["measure_split_label"],
    )
    card["decomposition"]["cell_reading_source"] = require_status(
        card["decomposition"]["cell_reading_id"],
        card["decomposition"]["cell_reading_label"],
    )
    card["reading"]["dictionary_sources"] = {
        cid: require_status(cid, card["reading"]["label"])
        for cid in card["reading"]["dictionary_ids"]
    }
    for claim in card["claims"]:
        claim["source"] = require_status(claim["id"], claim["label"])
    return json.dumps(card, indent=2, ensure_ascii=False)


def build_status_summary_block(data: dict) -> str:
    c = data["counts"]
    status_url = f"{REPO_URL}/blob/{data['canon_tag']}/STATUS.md"
    j_step = reg_url(data, "J-STEP")
    cosmo = reg_url(data, "COSMOLOGY-REGISTER")
    de_open = reg_url(data, "DE-CONFORMAL-WEIGHT")
    de_false = reg_url(data, "DE-W-CONSTANT")
    h3_rec = reg_url(data, "H3-FINITE-REFERENCED-RECORD")
    for cid, expected in (
        ("J-STEP", "T"),
        ("COSMOLOGY-REGISTER", "D"),
        ("DE-CONFORMAL-WEIGHT", "O"),
        ("DE-W-CONSTANT", "F"),
        ("H3-FINITE-REFERENCED-RECORD", "C"),
    ):
        actual = data["rows"][cid]["status"]
        if actual != expected:
            raise ValueError(f"Summary table status mismatch for {cid}: expected [{expected}], got [{actual}]")

    return "\n".join([
        f'    <p>In <a href="{status_url}">{data["canon_title"]}</a>, the registry records {data["total_claims"]} claims (including {c["C"]} finite computations [C], such as <a href="{h3_rec}">H3-FINITE-REFERENCED-RECORD</a> [C]). Every summary preserves its registered label:</p>',
        '    <table>',
        '      <caption>Registry status totals and one linked example per category</caption>',
        '      <thead>',
        '        <tr>',
        '          <th scope="col">Category</th>',
        '          <th scope="col">Count</th>',
        '          <th scope="col">Example from the registry</th>',
        '        </tr>',
        '      </thead>',
        '      <tbody>',
        f'        <tr><th scope="row">Proved [T]</th><td>{c["T"]}</td><td><a href="{j_step}">J-STEP</a> [T]: multiplication by <i>J</i> acts on &#x2124;<sup>4</sup> by four additions and has an exact integer inverse.</td></tr>',
        f'        <tr><th scope="row">Dictionary [D]</th><td>{c["D"]}</td><td><a href="{cosmo}">COSMOLOGY-REGISTER</a> [D]: commits observable-list forms including <i>w</i> = &#x2212;14/15 and &#x03A9;<sub>b</sub> = &#x03C0;<sup>2</sup>/200 with measured comparisons fenced, without selecting a dark-energy density exponent.</td></tr>',
        f'        <tr><th scope="row">Open [O, H]</th><td>{data["live_total"]} ({c["O"]} [O], {c["H"]} [H])</td><td><a href="{de_open}">DE-CONFORMAL-WEIGHT</a> [O]: asks whether an explicit registered source and typed homogeneous dictionary uniquely select &#x0394;<sub>DE</sub> without assuming <i>w</i> = &#x2212;14/15.</td></tr>',
        f'        <tr><th scope="row">Falsified [F]</th><td>{c["F"]}</td><td><a href="{de_false}">DE-W-CONSTANT</a> [F]: the flat-<i>w</i>CDM constant-<i>w</i> empirical reading <i>w</i><sub>DE</sub>(<i>a</i>) = &#x2212;14/15 failed against DESI DR2 + CMB (|<i>z</i>| = 365/108 &#x2265; 322/125).</td></tr>',
        '      </tbody>',
        '    </table>',
    ])


def render_template(text: str, data: dict) -> str:
    scalars = {
        "CANON_TITLE": data["canon_title"],
        "CANON_TAG": data["canon_tag"],
        "CANON_VERSION": data["canon_version"],
        "CONTENT_COMMIT": data["content_commit"],
        "TOTAL_CLAIMS": str(data["total_claims"]),
        "COUNT_T": str(data["counts"]["T"]),
        "COUNT_D": str(data["counts"]["D"]),
        "COUNT_C": str(data["counts"]["C"]),
        "COUNT_H": str(data["counts"]["H"]),
        "COUNT_O": str(data["counts"]["O"]),
        "COUNT_F": str(data["counts"]["F"]),
        "LIVE_TOTAL": str(data["live_total"]),
        "REPRODUCE_COUNT": str(data["reproduce_count"]),
    }

    def replace(match: re.Match) -> str:
        token = match.group(1)
        if token in scalars:
            return scalars[token]
        if token == "AGENT_CARD_JSON":
            return build_agent_card(data)
        if token == "STATUS_SUMMARY_BLOCK":
            return build_status_summary_block(data)
        if token.startswith("REG_URL:"):
            return reg_url(data, token.split(":", 1)[1])
        if token.startswith("REG_SPAN:"):
            span = token.split(":", 1)[1]
            start_id, end_id = span.split("..", 1)
            return reg_span(data, start_id, end_id)
        raise ValueError(f"Unknown template placeholder: {{{{{token}}}}}")

    rendered = re.sub(r"\{\{([A-Z0-9_.:-]+)\}\}", replace, text)
    if "{{" in rendered or "}}" in rendered:
        raise ValueError("Unresolved template delimiter remains after rendering")
    return rendered


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--canon-repo",
        type=Path,
        default=Path(os.environ["TWISTJ_CANON_REPO"]) if os.environ.get("TWISTJ_CANON_REPO") else None,
        help="Path to mathorn1973/twist-j checkout (or set TWISTJ_CANON_REPO).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify generated pages match templates and twist-j without writing files.",
    )
    args = parser.parse_args()
    if args.canon_repo is None:
        parser.error("Provide --canon-repo or set TWISTJ_CANON_REPO")

    data = read_canon_data(args.canon_repo.resolve())
    mismatches = []
    for tmpl_name, out_rel in TEMPLATE_OUTPUTS:
        tmpl_path = TEMPLATE_DIR / tmpl_name
        tmpl_text = tmpl_path.read_text(encoding="utf-8").replace("\r\n", "\n")
        verify_template_hygiene(tmpl_path, tmpl_text, data)
        rendered = render_template(tmpl_text, data)
        out_path = SITE_ROOT / out_rel
        if args.check:
            if not out_path.exists():
                mismatches.append(f"{out_rel} is missing")
            else:
                actual = out_path.read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
                if actual != rendered:
                    mismatches.append(f"{out_rel} differs from generated output")
        else:
            out_path.write_bytes(rendered.encode("utf-8"))
            print(f"wrote {out_rel} ({len(rendered.encode('utf-8'))} bytes)")

    if mismatches:
        for msg in mismatches:
            print(f"ERROR: {msg}", file=sys.stderr)
        return 1
    if args.check:
        print(
            f"OK: {data['canon_title']} ({data['total_claims']} claims, "
            f"{data['live_total']} live, {data['reproduce_count']} reproductions) "
            f"matches all {len(TEMPLATE_OUTPUTS)} generated pages."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
