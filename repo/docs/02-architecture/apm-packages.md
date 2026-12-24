# APM packages

## Source and consumer

Each APM component takes its [Component ID](../01-governance/component-classification.md#component-identity)
from its authored package's `apm.yml`. A consuming workspace selects
dependencies and deployment targets in its own `apm.yml`. The root manifest configures this workspace.
Its required name and version describe the consumer.

Each standalone skill is an independently installable
[HYBRID bundle](https://microsoft.github.io/apm/reference/package-types/#skill-bundle-skillmd-at-root).
Put `SKILL.md` beside `apm.yml` in `src/<skill-name>/`. The directory
name must match the [skill name](https://agentskills.io/specification#name-field).
APM deploys the whole bundle, including its manifest. Keep tests outside
the bundle so edits to tests leave the consumer's locked snapshot intact.

| Skill | Task | Acceptance cases |
| --- | --- | --- |
| [develop-behavior](../../../scopes/develop-behavior/src/develop-behavior/SKILL.md) | Author a guarantee and check its refinement | [Authoring and delivery](../../../scopes/develop-behavior/docs/06-acceptance/workflow.md) |
| [review-docs](../../../scopes/review-docs/src/review-docs/SKILL.md) | Current guidance, duplicated rules, attribution and evidence | [Documentation review](../../../scopes/review-docs/docs/06-acceptance/review.md) |
| [review-verification](../../../scopes/review-verification/src/review-verification/SKILL.md) | Missing consumer failures, coverage loss and stale evidence | [Verification review](../../../scopes/review-verification/docs/06-acceptance/review.md) |
| [review-adr](../../../scopes/review-adr/src/review-adr/SKILL.md) | Decision scope, alternatives, consequences and supersession | [ADR review](../../../scopes/review-adr/docs/06-acceptance/review.md) |

The private [protect-inputs package](../../../scopes/protect-inputs/src/protect-inputs/apm.yml)
provides one [hook declaration](../../../scopes/protect-inputs/src/protect-inputs/.apm/hooks/originals.json)
for this workspace. Its command uses a [mise task](../../../mise.toml)
to run the existing Python entry point at the checkout root, including
when the session starts below it. The package needs this checkout's
scripts and tool configuration.

The separate [agent-completion package](../../../scopes/agent-completion/docs/README.md)
supplies the [session and stop events](../04-contracts/agent-feedback.md).
Its commands can build and run the checked-out CLI and, on a supported
host, request a further model turn. Review that code and the 30-second
timeout before trusting it. The package does not run verification jobs
or replace the original-input guard.

Distinct package directory names avoid a [local dependency collision](https://github.com/microsoft/apm/issues/6544).
APM 1.0.0 rejects two local dependencies that would install to the
same directory. If both paths must end in the same name, set an
`alias` on one and verify both skills after a frozen install.

| Input | Owner | What to change |
| --- | --- | --- |
| [mise.toml](../../../mise.toml) and [mise.lock](../../../mise.lock) | Toolchain | APM CLI version |
| [apm.yml](../../../apm.yml) and [apm.lock.yaml](../../../apm.lock.yaml) | Workspace | Package selection, targets and locked contents |
| Package `apm.yml`, `SKILL.md` or `.apm/hooks/` | Authoring component | Package metadata, skill behavior or hook registration |

## Packaged skill commands

A marketplace plugin can ship Python commands invoked by the skill's
users. Place these files directly in
`<owner>/src/<bundle>/skills/<skill>/scripts/`, beside the skill's
`SKILL.md`. Keep `plugin.json` and `apm.yml` at the bundle root. Use
ordinary files and directories and include the scripts in the package.
Inspect the full deployed file list when updating the lock: marketplace
plugins can deploy additional files in the skill directory even when not
named separately in `includes`. Keep test-only helpers outside the bundle.
Do not put repository checks there or use these directories under tests,
verification or other automation roots.

The [script hook](../../scripts/policy.py) recognizes that layout and
rejects competing sources for the same command. It does not verify the
manifest contents. The [installation test](../../tests/test_apm.py) requires
each command to match its ignored deployment under
`.agents/skills/<skill>/scripts/` after a frozen install. Review that the
command serves the skill's consumers, not repository automation. Shell
scripts and plugin-level script directories have no such exception.

## Install and update

After [installing the tools](../../../README.md#local-checks), run
`mise exec -- apm install --frozen` from the repository root. The
[targets](https://microsoft.github.io/apm/reference/targets-matrix/)
share `.agents/skills/<name>/`. Keep generated deployments out of Git.

### Agent setup

Review the hook command, mise task
and [write checks](../01-governance/repository-checks.md#agent-write-checks)
before trusting the checkout.

**Before enabling lifecycle hooks**, follow the [same-profile
preflight](../04-contracts/agent-feedback.md#preflight). A frozen APM
installation does not prepare the CLI. In particular a cold NuGet
restore can outlast both event timeouts even with the packages cached.

| CLI | How to check local setup |
| --- | --- |
| [Copilot CLI](https://docs.github.com/en/copilot/reference/hooks-reference) | Start at the trusted repository root. Check `/env` for `.github/hooks/protect-inputs-originals.json` and `.github/hooks/agent-completion-feedback.json`. Trusting just a subdirectory can skip repository hooks. |
| [Codex CLI](https://developers.openai.com/codex/hooks/) | Open `/hooks` in a trusted project to review and trust the entries from `.codex/hooks.json`. Repeat when the definition changes. |
| [Antigravity CLI](https://antigravity.google/docs/hooks/) | Inspect the `apm` group in `.agents/hooks.json` for `edit_file`, `write_file`, `run_command` and the separate `SessionStart` and `Stop` commands. |
| [Pi CLI](https://docs.pi.dev/latest/skills) | Use the shared skills, repository instructions and manual [agent status](../../../scopes/eng/docs/04-contracts/completion.md). These packages supply no Pi [tool extension](https://docs.pi.dev/latest/extensions). |

### Changing a package

If APM reports “no trustworthy local deployment baseline”, compare the
affected deployment with its source. Move that deployment directory
aside, retry the frozen install and reconcile any local edits before
discarding the backup.

Edit the source package. Refresh the shared lock in a disposable checkout
with those edits. Set `CI=1` just for `apm install --no-frozen`
(on Linux, `mise exec -- env CI=1 apm install --no-frozen`). This keeps
[APM 1.0.0](https://github.com/microsoft/apm/blob/0bed940a8fc4319254c7b32b29ef09de7eed03cc/src/apm_cli/install/harness_overlay.py#L564-L590)
from automatically adding personal targets. Otherwise it can write extra
ignored files or change the recorded target for a shared skill even when
its bytes are unchanged.

Review the lockfile diff, including destinations and owners, and run
`mise exec -- apm audit --ci`. Commit the source and lockfile together.
When changing a package or upgrading APM, run
`mise exec -- uv run --locked pytest -m apm`. This checks the
[workspace deployments](../../tests/test_apm.py) against their
sources and exercises a [second consumer](../../../scopes/review-adr/tests/test_install.py).

## Second workspace

Check out the desired producer revision alongside the consumer. Use a
[local dependency](https://microsoft.github.io/apm/producer/test-packages/)
such as `../producer/scopes/review-adr/src/review-adr` in the consumer. APM
locks the package contents. Replaying that lock still needs the checkout
at the declared path.

Use `path` for a producer with SHA-256 Git object IDs. APM 1.0.0
explicitly rejects a Git subdirectory dependency from such a repository,
for either a branch or a full commit ID. The [local mirror probe](https://github.com/microsoft/apm/issues/6503)
passed with SHA-1. Repeat it before relying on direct Git installation
after an upgrade.

## Sources

- **Derived from** [Tool choices, Wave 3](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_02_initial-tools-choices.md#2026-12-14-wave-3) on authored skills and their consumers, and [ADR-0009](adr/0009-distinguish-groups-components-and-projects.md) on registration.
- **Agent summary of the 2026-12-15 layout review.** The maintainer approved HYBRID bundles for the two review skills, with their existing package identities and separate test directories.
- **Agent summary of the 2026-12-16 tooling review.** The maintainer prioritizes Copilot CLI and Codex CLI, with secondary support for agy and Pi.
- **Informed by** [APM's Copilot matcher support](https://github.com/microsoft/apm/pull/6534). The declaration uses plain tool names so filters survive deployment.
- **Informed by** the APM [manifest schema](https://microsoft.github.io/apm/reference/manifest-schema/) and [install behavior](https://microsoft.github.io/apm/reference/cli/install/).
