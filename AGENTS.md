# Instructions for Current Repository

This polyglot monorepo manages active projects under `src/` (`public/`,
`private/`, `sample/`, with `lab/` reserved for experiments when present) and
`tests/`:

1. **C#:** `global.json`, `dirs.proj`, Central Package Management, `dotnet build`,
   and `dotnet format` (versioned via Nerdbank.GitVersioning; general C# CI runs
   on Windows unless a release variant targets another OS).
2. **Python:** `uv` workspaces (`pyproject.toml`), `nbgv-python` Hatchling
   plugin, `ruff` lint/format, and `pyrefly` type checking.
3. **JavaScript/TypeScript:** `pnpm` workspaces, `biome` lint/format, and `tsgo`
   type checking.

Toolchain versions are managed with [MISE](https://mise.jdx.dev/) (`mise.toml`),
and Git hooks plus CI source conformance use [HK](https://hk.jdx.dev/)
(`hk.pkl`). Disable CLI pagers (`--no-pager`), and use **English** for all code,
comments, commit messages, and repository documentation.

Read any directory-local `AGENTS.md` when working in that subtree, including
[Workflow Delivery](src/private/app/workflow-delivery/AGENTS.md). For
[sheet music recognition (OMR)](src/private/app/sheet-music-omr/AGENTS.md),
follow the project instructions even when planning or resuming an experiment
outside the checkout. Read root or local `AGENTS.local.md` after tracked
instructions when present (private, gitignored, never committed). Do not
hand-edit generated `.agents/skills/` or `.github/agents/` outputs.

## Repository Governance

Start with [work authorization](docs/governance/record-system.md#work-authorization-and-concurrency)
as accepted on `main`. Check [Wave entries](docs/delivery-wave.md) applicable
to the workstream before relying on standing authority. Find owning records via
[`docs/README.md`](docs/README.md) and respect their
[namespaces](docs/governance/record-system.md#project-namespaces).

Invoke [engineering guidance](.github/skills/engineering-guidance/SKILL.md)
when starting or resuming a [behavior change](docs/engineering/engineering-principles.md#default-workflow-for-behavior-changes).
Revisit the property check before asking the owner to choose a solution or
starting implementation. Also use the guidance for architecture, abstraction,
dependency, security/recovery or test/evidence strategy decisions.

For governance, grant, contract or evidence changes, use
[review applicability](docs/governance/record-system.md#independent-review-applicability)
to route independent [record-system](.github/skills/record-system-review/SKILL.md)
and [research-evidence](.github/skills/research-evidence-review/SKILL.md) reviews.
Apply [`GOV-011`](docs/governance/governance-system.md#gov-011-separate-findings-from-disposition)
to material findings. [Amendments](docs/governance/governance-system.md#changing-rules)
cannot waive their own accepted review obligations.

For multi-worktree delegated execution, follow
[`docs/engineering/agent-execution.md`](docs/engineering/agent-execution.md).
