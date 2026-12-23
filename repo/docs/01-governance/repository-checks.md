# Repository checks

## Ecosystem defaults

See [the ecosystem defaults](../02-architecture/adr/0006-select-the-initial-ecosystem-toolchains.md#decision)
when adding a project.

For tools declared in [mise.toml](../../../mise.toml), use the major
version for a stable SemVer release and the major and minor for a 0.x
release. Keep resolved versions and available checksums in [mise.lock](../../../mise.lock).
Use `mise lock --bump` to refresh the lock within the declared ranges.
Keep Three's [three-day minimum release age](https://github.com/hcoona/three/blob/c774fbd3a271549699f430e167425b2f26213ca2/docs/engineering/workspaces.md#minimum-release-age).
The mise setting filters range resolution, not exact pins. Check release
times separately for those pins and for NuGet updates.

To upgrade the .NET SDK, change `sdk.version` in [global.json](../../../global.json)
and run `mise lock`. Review both files together.

## Where a rule belongs

Keep the rule in its [owning document](document-governance.md#maintaining-decisions-and-current-rules).
First check whether a type, dependency boundary or directory layout can
prevent the mistake. Implement each repeatable check once and use it
from local hooks and CI. A rule can also require judgment.

| Question | Where to handle it | Example |
| --- | --- | --- |
| What should an agent know in this scope? | A short pointer in `AGENTS.md`. Add nested instructions only for local differences. | Point to the rules for preserving original inputs. |
| How should a particular task be done? | A skill, loaded for that task. | [Review documentation](../../../scopes/review-docs/src/review-docs/SKILL.md) by tracing a disputed claim to its speaker. |
| Can a tool decide the result from the inputs? | A schema, analyzer, command or test. | The [ADR index check](../../scripts/adr_index.py) compares the index with the records. |
| When would feedback help an agent? | An agent hook at the point of action. | Block a detectable attempt to edit an [original input](../03-requirements/original-inputs.md#input-001). |
| What should every contributor check locally? | A Git hook for fast feedback. | [hk](#before-a-commit) runs the index check before a commit. |
| Which results should the host enforce before merge? | Required CI checks and protected merge rules. | Require a passing build for the candidate revision. |
| Who can perform an operation? | Permissions on the resource or execution environment. | Limit who can change a protected rule. |
| What might a passing check miss? | An independent AI or human reviewer compares the change with intent and evidence. | Removing an invariant can leave a passing model with weaker guarantees. |
| Who accepts changes to intent or risk? | The human maintainer. | Decide whether the weaker guarantee is acceptable. |

Review every PR independently using the full diff. Include
[original input review](../03-requirements/original-inputs.md#input-003)
when the diff touches source material. The same independent AI reviewer
can cover both. A passing check gives no evidence of review. Configuring
the host to require approval is a separate enforcement choice.

The [Git hooks](#before-a-commit) run at commit time. The
[write guard](#agent-write-checks) runs before supported tool calls.
[Lifecycle events](../04-contracts/agent-feedback.md) provide separate
best-effort feedback at session start and turn end.

## Feedback during development

Follow the [same steps](../02-architecture/repository-layout.md#developing-a-component)
for every change. At the start and after a handoff use `eng context` for
registered scopes and repository assets. Check the root and ancestor
instructions and read the owner's documentation index;
clients need not load nested instructions automatically. If the owner or
impact is unclear, resolve it or widen the checks. Use [impact and plan](../../../scopes/eng/docs/04-contracts/planning.md)
to inspect potential consumers and full discovery work. Do not silently
narrow the suite.

- **While editing:** use the existing write hook for immediate protection
  of original inputs. Use compiler and test diagnostics for ordinary edits.
  Do not make a host event or a model's judgment a prerequisite for basic
  correctness, or run a package matrix on every write.
- **Before committing:** the same fast file checks run through hk locally
  and in CI. For quick feedback use
  `mise exec -- uv run --locked -m repo.scripts check-acceptance`.
- **Before claiming completion:** rerun the affected consumer and negative
  cases on the final inputs. Inspect [agent status](../../../scopes/eng/docs/04-contracts/completion.md)
  against the agreed base. Give the revision, checks, observations and
  unavailable work, including manual review. A local subset cannot attest
  to a merge candidate. Do not repeat a submitted job or change the
  user's files just to silence a reminder.
- **At review:** use [review-verification](../../../scopes/review-verification/src/review-verification/SKILL.md)
  on the full diff and the current attempt, especially when the author
  also changed the checks. Independent review must use the previous
  criteria or other trusted requirements, not only the proposed rubric.
  Neither a hook nor a passing workflow grants permission to merge.

## Agent write checks

Follow [agent setup](../02-architecture/apm-packages.md#agent-setup)
to install the [hook](../../../scopes/protect-inputs/src/protect-inputs/.apm/hooks/originals.json).
The [Python check](../../scripts/protect_inputs.py) implements
[INPUT-001](../03-requirements/original-inputs.md#input-001) on a
best-effort basis. It checks the named and resolved paths of direct
file edits, creations and patch operations. One protected target
blocks the whole patch. Put suggested wording in a derived document.
For a [pure move](../03-requirements/original-inputs.md#input-005),
use `git mv -- old-path new-path` with an unoccupied protected destination.

For shell calls, the hook passes the command to [shfmt](https://github.com/mvdan/sh/blob/v3.15.0/README.md#shfmt)
as data and reads its Bash syntax tree. It checks literal redirection
targets and common write operands such as those of `tee`, `sed -i` and
`rm`. For example, `tee <<< '|' file` writes to `file`. The quoted pipe
is input. If the parser fails, use a direct tool with explicit paths.
Run `mise install --locked` if the parser is missing.

The hook cannot reliably predict expansions, control flow, arbitrary
programs, PowerShell, hard links or temporary writes inside another tool.
The [read-only rule](document-governance.md#original-input) also applies
to dynamic paths and when no hook runs. Reviewers assess the submitted
change. They do not investigate which tool wrote a file.

## Reviewing changes to checks

[ADR-0012](../02-architecture/adr/0012-review-verification-changes-independently.md) settles this
boundary even if the author changes the criteria and checker together.
Change a rule, its implementation and its tests together. Run the checks
from the candidate revision. Review changes to the checks themselves
even when their results show no issues.

For each affected guarantee, ask what could pass after this change that
would have failed before. Use a concrete example to check the answer.

| Change in the diff | What to examine |
| --- | --- |
| Requirement or acceptance criterion | Trace changed wording and exceptions to the source and the maintainer's decisions. |
| Behavioral change | Check [the chain](traceability.md#what-is-required) from the request, not only from IDs the author recorded. Would a missing interleaving or wrong operation still pass? |
| Checker, model or test | Look for omitted paths, weaker assertions, narrower inputs, removed invariants and skipped cases. |
| Hooks, CI or review instructions | Check which actions the hooks can see, what still runs and which changes a reviewer might miss. |

Apply this review even if only the evaluation criteria changed. Report
any lost coverage, its effect and the evidence for accepting the change.
The maintainer decides whether to accept a reduction. Missing diff
content or an unresolved disagreement leaves the review open.

## Repository scripts

Run `mise exec -- uv run --locked -m repo.scripts --help` from the root.
From `repo/`, `mise exec -- uv run --locked -m scripts --help` runs
the same package. There is no second runner or checkout-wide import path.
Maintain the [existing argparse entry point](../../scripts/__main__.py)
and its typed modules for the [retained operations](../../verification/engineering-boundaries.md#callers-to-inspect).
The [eng task](../04-contracts/bootstrap.md) uses the same entry with
a leading `--` for opaque argument forwarding, not a Python subcommand.
The `script-policy` step checks top-level command names, including aliases.
Do not grow a parallel engineering CLI. First apply the
[responsibility boundary](../02-architecture/engineering-platform.md#where-to-add-behavior).
Use argument lists for subprocesses and return a nonzero status with a
useful diagnostic on failure. Put test scenarios and fixtures in pytest.

Keep one script environment. [mise](../../../mise.toml) selects Python 3.15
and uv. The root [pyproject.toml](../../../pyproject.toml) and [uv.lock](../../../uv.lock)
describe a shared development environment with no distributable product.
Run `mise exec -- uv lock` after dependency changes. Keep the command
modules in `repo/scripts/` on the standard library so hk can run them with
`--no-dev`. Formatting, type checking and tests use the dev group.

Do not introduce another script language, entry point, CLI framework or
per-script dependencies. Use hk and mise to invoke commands, keeping
program logic out of inline shell snippets. Pkl owns configuration,
schemas and generation. Native application code, test projects and
executable specifications retain their ecosystem tooling.

## Before a commit

[hk.pkl](../../../hk.pkl) shares checks between `pre-commit` and
`hk check --all`. The steps report conflict markers, trailing whitespace
and missing or extra final newlines in text files. Authors make any
corrections, including changes to
[original inputs](document-governance.md#original-input).

Preserve unified diffs in `patches/*.patch` exactly. The
[Git attributes](../../../.gitattributes) disable only the space-before-tab
diagnostic for those files because the leading space marks context and
the tab belongs to the original source. [The regression check](../../tests/test_component_layout.py)
also verifies that trailing whitespace and ordinary code remain checked.

The pre-commit hook uses Git stashing. Even without fixes, it can
[temporarily replace unstaged files](../../verification/README.md#temporary-writes)
outside the commit. If this could affect an original, agents must use
[a separate copy of the selection](../02-architecture/input-protection.md#submission).

The [script check](../../scripts/policy.py) rejects shell scripts, common
alternative script formats in automation directories, additional Python
entry points and third-party imports in `repo/scripts/`. Shared
`repo/build/` settings are not a second script area. Under the shared
pytest `testpaths`, the check also rejects an extensionless regular
file starting with `#!`. Removing a suffix does not turn a test
launcher into a fixture. Review inline commands, native delivery
inputs and the purpose of new modules manually.

A Python file shipped to consumers under an
[APM plugin skill](../02-architecture/apm-packages.md#packaged-skill-commands)
is product code. The hook recognizes only the source layout. The frozen
installation test must confirm delivery. Repository validation and build
commands still belong in the shared entry point or pytest, not in a plugin.

Changes to Python files, stubs, Ruff configuration, Python manifests or
the root uv lock trigger Ruff lint and format checks and Pyrefly. The
hook trigger does not determine which files these tools analyze. See [pyproject.toml](../../../pyproject.toml)
for the paths covered. Run the [command tests](../../tests/test_scripts.py)
with `mise exec -- uv run --locked pytest repo/tests/test_scripts.py`.

The [index check](../../scripts/adr_index.py) compares the
[repository index](../02-architecture/adr/README.md#index) and each
registered owner's local ADR index, where present, with the number,
filename, title and status of each record. It skips the template.
For [accepted decisions](../03-requirements/development.md#dev-002)
it requires a confirmation and checks the current rule and acceptance
links. A `Test:` claim must point to an automated route. This does not
prove that a test is sufficient or a review occurred.

The `acceptance` step uses the same typed catalog export to check the
[documentation layout and delivery links](../02-architecture/documentation-layout.md#acceptance-index).
It checks owner-local ID coverage and links from the requirement basis
through the model or predicate to a named implementation and check.
It does not run tests or establish that the linked check is adequate.
These file-only checks never build or invoke the CLI. Use
[`eng verify trace`](../../../scopes/eng/docs/04-contracts/trace.md) to
qualify the links against actual ownership and decision status.
The private declaration adapter takes only the CLI's snapshot. It
cannot supply the inputs for either hook or CI's expected inventory.

The `catalog-schema` step renders the [typed export](../../verification/catalog/Export.pkl).
It imports [repoCatalog.pkl](../../repoCatalog.pkl) as a
[Catalog](../../verification/catalog/Catalog.pkl) so custom output cannot
hide declarations. Keep catalog inputs in checkout-local Pkl modules.
The [evaluation settings](../../verification/catalog/README.md#typed-export)
exclude external resources and Pkl project settings.

The schema checks relative paths and contract values, rejects repeated
paths within an owner, keeps primary projects outside `tests/` and
restricts group-owned projects to the group's `tests/`.

A component's `additionalProjects` can include files both inside and
outside `tests/`. The schema cannot tell which ones run tests or flag a
misplaced suite by its purpose. Review [test placement](component-classification.md#tests)
against the suite and its owner.

## Catalog verification

The pre-commit hook checks the staged catalog against the schema
without building or installing `eng`. Run [`eng verify catalog`](../02-architecture/repository-layout.md#checking-the-catalog)
to check ownership and discover unregistered projects in the working tree.
Run [`eng verify layout`](../../../scopes/eng/docs/04-contracts/layout.md)
to include all child slots and Git paths. CI exercises the latter
through the [checkout test](../../tests/test_layout.py).
The [repository tests](../../verification/catalog/README.md#checking-the-current-repository)
run this command with a build from the checkout.

Use a fresh checkout of the [candidate revision](../../../scopes/eng/docs/04-contracts/execution.md#building-on-demand)
for a merge check. An ignored local file can satisfy a registration even
when Git reports a clean tree and the commit lacks the file.

## Commit messages

Write [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/).
Apply [APA title case](https://apastyle.apa.org/style-grammar-guidelines/capitalization/title-case)
to the English description after the prefix. For example,
`docs(adr): Link Decisions From the Index` capitalizes `From` and keeps
`the` lowercase. Preserve the spelling of identifiers and tool names.

`commit-msg` uses hk's default commit types and exemptions for Git-generated
subjects and autosquash. The [title check](../../scripts/commit_title.py)
checks the first word, common short function words and words of four or
more letters. Put literal code and unrecognized tool names in backticks.
Reviewers resolve parts of speech, proper names and compounds. Run this
hook separately for each message under review. The full file check has
no commit message to inspect.

## Sources

- **Agent summary of the 2026-12-17 review.** The maintainer asked for proportionate mechanisms that prevent repeat mistakes across development. The feedback stages above apply the earlier division of responsibilities; they do not assume that a client implements every lifecycle event.

- **Agent summary of the 2026-12-16 review.** The maintainer agreed to run checks with the changes they evaluate and use independent review of the full diff to assess changes in verification strength. The maintainer expects review on every PR.
- **Agent summary of the 2026-12-15 review.** The maintainer asked to distinguish the roles of hooks, skills and review. In the [workflow export](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_tla-to-csharp-workflow.json), user message `04177807-d15f-4750-838d-92e44720bd23` asks how to distribute constraints. Final assistant response `9a09e9e8-9c75-5ff8-b220-8851a753db17`, sections 1–2, 7–10 and 13, proposes the division used here.
- **Derived from** [Tool choices, Wave 1](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_02_initial-tools-choices.md#2026-12-14-wave-1) on shared hooks and commit messages and [Wave 2](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_02_initial-tools-choices.md#2026-12-14-wave-2) on Pkl and file attributes.
- **Derived from** [Dependency version management](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_03_dependency-version-management.md) on declaring stable version ranges and locking exact versions.
- **Agent summary of the 2026-12-15 scripting review.** The maintainer requested Python 3.15, uv, one scripting convention and a guard against alternatives. The standard library CLI and the checks here implement that direction with the [Python toolchain](../02-architecture/adr/0006-select-the-initial-ecosystem-toolchains.md#decision).
- **Informed by** the [editor settings](../../../.editorconfig) and [ADR maintenance rules](../02-architecture/adr/README.md#revisiting-a-choice) when selecting the first checks.
