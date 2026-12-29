# TWIST-J site workflow

This guide governs maintenance of `mathorn1973/twistjdotcom` and its static
website at `https://twistj.com/`. Read [AGENTS.md](../AGENTS.md) first.
Scientific edits also use [Science workflow](SCIENCE_WORKFLOW.md).

## Start with the actual checkout

Inspect the remote, branch, status and diff. Read the affected files and any
instructions applying to them. Fetch the relevant upstream state when the
task depends on currency; do not pull, reset or switch a shared dirty tree
to make it match. Use an isolated branch or worktree for the assignment.

The working copy may contain concurrent changes, local experiments and
untracked material. Preserve them. Stage explicit paths only and inspect
the staged diff before any commit. Do not rewrite published history.

There is no assumed repository-wide package manager or build command.
Check the affected directory for its actual scripts and documented tests.
Do not introduce a framework or dependency just to edit static content.

## Site structure and presentation

- The root `index.html` is the home page; `llms.txt` is its machine-oriented
  companion. Keep their scientific summaries consistent when either changes.
- `canon/` is a reading surface for the public Canon. The authoritative
  version, state and evidence live in the scientific repository.
- `core/` and `manifest/` explain the program and its method.
- Demonstrations and applications live in their own directories. Inspect
  each application's actual implementation and checks before changing it.
- `CNAME`, `.nojekyll`, canonical URLs, navigation, asset paths and deployment settings
  must remain consistent with the requested site change. Update `sitemap.xml`,
  `robots.txt`, page metadata and `llms.txt` when the change affects them.
- Every page opens with the menu of the home page, in the same order. One local
  link may follow it, then the theme button if the page loads `reading.js`. Its
  style lives in `site-nav.css`. Change it on all pages, in `404.html` and in
  `tools/logos/pipeline.py` together.

Preserve the affected page's design and language unless a redesign or
translation is requested. For visual changes check the result at desktop
and narrow viewport widths, including keyboard access and the page's
supported themes. Treat demonstrations as illustrations unless a specific
registered claim establishes an evidential role.

## Validation matched to the change

For instructions or prose-only documentation, check the diff, whitespace,
relative links, factual scope and public suitability. Do not add tests that
merely restate the instructions.

For HTML, CSS or interaction changes, preview the affected page and exercise
the changed behavior. Check navigation, resource loading and browser errors
where relevant. Use a local HTTP server if the page needs fetches or modules.

For a changed standalone JavaScript file, use `node --check <file>` when
applicable and exercise the behavior as well; syntax success is not a
functional test. For changes to the exact identities covered by the site's
kernel verifier, run `python -B verify/kernel_identities.py` from the root.
Do not run unrelated preregistered candidates under `claude/` as routine
website tests.

For executable changes, run the existing relevant checks and any necessary
focused regression checks. A change to a mathematical assertion also
requires the scientific checks appropriate to that assertion. Floating-point
rendering output cannot validate an exact arithmetic claim.

Use `git diff --check` for tracked changes; inspect new files as well.
Report unavailable tools or checks as limitations, not successful tests.
Keep screenshots, temporary logs and local evidence out of the public tree
unless they are an intentional, reviewed deliverable of the assignment.

## Scientific content and publication

For a scientific summary, identify the current source claim, its status,
scope and evidence before editing. Preserve falsifiers and limitations that
change its meaning. Do not hardcode a moving Canon version in general site
navigation or these instructions; link to the authoritative status instead.
A historical release citation may keep its exact tag and scope.

If source claims disagree, inspect their pinned evidence and governing
protocol. Do not invent a resolution or change a registered status through
website prose. Escalate the specific unresolved scientific question while
continuing unrelated maintenance.

Before a public commit, inspect every included file for credentials,
private infrastructure, transcripts, personal local paths and unintended
source material. Keep public commit messages equally suitable for publication.
Commit as `A. M. Thorn <thorn@twistj.com>` using repository or command scope.

A push or merge can trigger deployment. Perform publication only within the
user's authorization and the repository's actual deployment process.
Report whether the result is local, committed, submitted for review or live.
