# Working in this repository

Use the [documentation guide](repo/docs/README.md) to find the owning rules.
Before choosing an approach or asking for a decision, follow the
[existing rule and its checks](repo/docs/01-governance/document-governance.md#before-asking-for-a-decision).
Changes to criteria and checkers stop at [independent review](repo/docs/02-architecture/adr/0012-review-verification-changes-independently.md).
Missing execution or review is not an open policy question.
For [component changes](repo/docs/02-architecture/repository-layout.md#developing-a-component),
use [`eng context`](repo/docs/04-contracts/bootstrap.md) and read the owner's `docs/README.md`. For repository
assets start at `repo/docs/README.md`. For a new owner or a move check
[placement](repo/docs/02-architecture/repository-layout.md#physical-layout)
with `eng verify layout`. See [script guidance](repo/scripts/AGENTS.md).
Use [develop-behavior](scopes/develop-behavior/src/develop-behavior/SKILL.md)
for behavioral work. Before coding, trace the request to a stable ID and
[model and refine its behavior](repo/docs/01-governance/traceability.md#what-is-required).
Check a distinguishing failure. Report gaps rather than treating a
passing test suite as proof of the mapping.
When adding, moving or removing a project or changing a registered owner,
update its [registration](repo/docs/02-architecture/repository-layout.md#registration)
in the same change. Include helpers and test projects.
Keep [original input](repo/docs/01-governance/document-governance.md#original-input) content read-only.
Follow the [move rules](repo/docs/03-requirements/original-inputs.md#input-005) when relocating originals.
Write interpretations in derived documents and preserve authorship. When changing behavior,
trace the requirement to its [acceptance checks](repo/docs/01-governance/traceability.md#from-intent-to-acceptance).
Compare with the agreed base using
`mise exec -- uv run --locked -m repo.scripts review-scope --base <commit>`.
Review the full diff, report any coverage loss and rerun affected checks
on the final inputs. Use [agent status](scopes/eng/docs/04-contracts/completion.md)
against the agreed base before claiming completion. Separate observed
results from unverified claims; a quiet hook is not a pass.

Choose the [review skill](repo/docs/02-architecture/apm-packages.md#source-and-consumer)
for the task. Use `review-docs` for current guidance and `review-adr` for
architecture decisions and `review-verification` for coverage and evidence.
Before adding instructions, check
[where the rule belongs](repo/docs/01-governance/repository-checks.md#where-a-rule-belongs).

## Repository automation

Follow the [script rules](repo/docs/01-governance/repository-checks.md#repository-scripts).
Check [who owns the operation](repo/docs/02-architecture/engineering-platform.md#where-to-add-behavior)
before extending automation. Keep existing repository scripts on the single
Python 3.15 `argparse` entry point, `mise exec -- uv run --locked -m repo.scripts`.
Use pytest for checks with fixtures. Do not add a second script runner,
another CLI framework, inline shell programs or standalone Pkl checks.
Keep Pkl for configuration, schemas and generation. Project source and
native tests follow their own ecosystem.
