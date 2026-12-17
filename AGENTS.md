# Working in this repository

Use the [documentation guide](docs/README.md) to find the owning rules.
When adding, moving or removing a project or changing its component or group owner,
update its [registration](docs/02-architecture/repository-layout.md#registration)
in the same change. Include helpers and test projects.
Keep [original input](docs/01-governance/document-governance.md#original-input) content read-only.
Follow the [move rules](docs/03-requirements/original-inputs.md#input-005) when relocating originals.
Write interpretations in derived documents and preserve authorship. When changing behavior,
trace the requirement to its [acceptance checks](docs/01-governance/traceability.md#from-intent-to-acceptance).
Report any reduction in coverage and rerun checks affected by the change.

Choose the [review skill](docs/02-architecture/apm-packages.md#source-and-consumer)
for the task. Use `review-docs` for current guidance and `review-adr` for
architecture decisions. Before adding instructions, check
[where the rule belongs](docs/01-governance/repository-checks.md#where-a-rule-belongs).

## Repository automation

Follow the [script rules](docs/01-governance/repository-checks.md#repository-scripts).
Add repository commands to the existing Python 3.15 `argparse` entry point
in `scripts/`. Run them with `mise exec -- uv run --locked -m scripts`.
Use pytest for checks with fixtures. Do not add a second script runner,
another CLI framework, inline shell programs or standalone Pkl checks.
Keep Pkl for configuration, schemas and generation. Project source and
native tests follow their own ecosystem.
