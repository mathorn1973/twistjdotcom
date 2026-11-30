# Open Frontier Lab: researchers and agents

Use the [Open Frontier Lab](https://twistj.com/lab/) to choose an open question, or [search the full registry](https://twistj.com/lab/?view=registry) to check what has already been established or falsified.

## Hand a claim to another researcher

Open the claim and copy its agent handoff. The shared Lab link opens that ID in the active edition. The handoff also contains the content commit and a permanent registry citation for the edition you read. A collaborator with a compatible desktop lab can open the selected record locally.

The **Copy agent brief** action returns JSON with schema `twistj-claim-brief/v1`. Compare `content_commit`, `registry_sha256` and all six TSV fields with the pinned registry. A blank falsifier is preserved as an empty string. When available, the `frontier` object gives the program, queue labels and decision condition for the same record.

Give the next agent one question about that record. Ask them to return an argument, a reproducible artifact or a specific obstruction, with the source revision and evidence. On receipt, compare the pinned row with the active edition and check existing work before reserving a task. Carry a fired falsifier and any unresolved conditions into the review.

## Start here

1. Read [STATUS.md](https://raw.githubusercontent.com/mathorn1973/twist-j/main/STATUS.md).
2. Follow [POLICY.md](https://github.com/mathorn1973/twist-j/blob/main/POLICY.md) and [AGENTS.md](https://github.com/mathorn1973/twist-j/blob/main/AGENTS.md), including their authority and stop conditions.
3. At the declared content commit, read canon/CORE.md, canon/FRONTIER.md, canon/REGISTRY.tsv, canon/EVIDENCE.tsv and canon/GATES.tsv as relevant. Resolve any discrepancy using the binding repository procedure.
4. Check [issues](https://github.com/mathorn1973/twist-j/issues), [pull requests](https://github.com/mathorn1973/twist-j/pulls), remote branches, probes and locks. READY is a scheduler label, not a free task or permission to run.
5. Follow the repository's claim, preregistration, exact evidence, and review procedure. Do not equate exploration with canonical evidence. Do not promote results via the Lab.

## Machine-readable entry points

- [Activation record](https://raw.githubusercontent.com/mathorn1973/twist-j/main/STATUS.md)
- [Frontier](https://raw.githubusercontent.com/mathorn1973/twist-j/main/canon/FRONTIER.md)
- [Registry](https://raw.githubusercontent.com/mathorn1973/twist-j/main/canon/REGISTRY.tsv)
- [Evidence](https://raw.githubusercontent.com/mathorn1973/twist-j/main/canon/EVIDENCE.tsv)
- [Gates](https://raw.githubusercontent.com/mathorn1973/twist-j/main/canon/GATES.tsv)
- [Releases](https://github.com/mathorn1973/twist-j/releases)

Resolve these paths at the content commit for a consistent scientific snapshot. Submit a result through the scientific repository's review procedure. The Lab reads the updated public record when its new edition becomes active.
