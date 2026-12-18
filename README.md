# Three

This worktree migrates Three's projects to the
[component catalog](repoCatalog.pkl) and checks from
[template_default](https://github.com/hcoona/template_default/tree/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2).
The [first source snapshot](https://github.com/hcoona/three/tree/f6c0c76bfba5959ada275fc7b359405ee0a29e2e)
owns the pre-migration code, licenses and history. The two histories are
intentionally independent. See the [license notice](LICENSE) and each
component's own terms. Nothing here publishes a package or replaces a release.

The template's original notes and discussion remain upstream. Citations in
the inherited guidance point to that revision, not to new Three requirements.

## Projects

- [Steam Account History to CSV](steam-account-history-to-csv/README.md) — browser extension.
- [Hexo AsciiDoc renderer](hexo-renderer-asciidoc/README.md) — public Node.js library and local sample site.
- [Qidian Novel Downloader](apps/qidian-novel-downloader/README.md) — private .NET application.
- [Document Translator CLI](apps/document-translator-cli/README.md) — private .NET application.
- [Scholarly Publication](scholarly-publication/README.md) — private PDF and print workflow plugin.
- [Enterprise Translation Team](enterprise-translation-team/README.md) — private Copilot CLI plugin.
- [Options change deduplication](libraries/MicrosoftExtensions.Options.DedupChangeExtensions/README.md) — public .NET library.
- [nbgv-python](nbgv-python/README.md) — Python library, CLI and Hatch sample.
- [PNGCS](libraries/Hjg.Pngcs/README.md) — public .NET PNG library.
- [WebHDFS file provider](libraries/WebHdfs.Extensions.FileProviders/README.md) — public .NET library.
- [xUnit logging](libraries/XunitLogging/README.md) — companion .NET packages for xUnit v2 and v3.
- [Hcoona.Nanopass](libraries/Nanopass/README.md) — public .NET compiler framework.
- [Memoization.Net](libraries/Memoization/README.md) — public .NET library.
- [MSTest logging](libraries/MicrosoftExtensions.Logging.MSTest/README.md) — public .NET library.
- [PhiFailureDetector](libraries/PhiFailureDetector/README.md) — public .NET library.
- [CircularList](libraries/CircularList/README.md) — public .NET library.
- [HTML for SuperMemo](html-sm-processor/README.md) — private Python application.

## Overview

Start from human requirements and constraints. Refine them into contracts,
behavioral models such as TLA+ specifications, and implementation designs.
Trace each guarantee through testing, acceptance and maintenance.

## Key Ideas

For any rule, a reviewer should be able to find [who proposed it](docs/01-governance/traceability.md#a-mixed-conversation),
[why it was adopted](docs/02-architecture/adr/README.md) and
[which revision was verified](docs/01-governance/traceability.md#following-a-change).

## Repository design

A [component](docs/01-governance/component-classification.md) owns its
requirements and support commitments. It can use several projects to
build and test them. A group can own tests shared by several components.
[Register each project](docs/02-architecture/repository-layout.md#registration)
with its owner in [repoCatalog.pkl](repoCatalog.pkl).
Use the [documentation guide](docs/README.md) to find the original inputs,
current rules and decisions behind the design.

## Local checks

From the repository root, review the configuration and run these commands
with [mise](https://mise.jdx.dev/) installed.

For a fresh installation, use a shared .NET root for both installs (set
`MISE_DOTNET_ISOLATED=false` before setup). Do not point `DOTNET_ROOT`
into a version-specific mise installation. The [framework profile](verification/dotnet-frameworks/mise.toml)
supplies .NET 10 for the xUnit minimum-dependency suite.
[global.json](global.json) still selects the .NET 11 compiler.

```sh
mise trust mise.toml
mise install --locked apm dotnet hk node pkl pnpm python shfmt uv
mise -C verification/dotnet-frameworks trust mise.toml
mise -C verification/dotnet-frameworks install --locked dotnet
mise exec -- dotnet --list-runtimes
mise exec -- uv sync --locked
mise exec -- hk check --all
```

Check for both .NET 10 and 11 in the runtime list.
In a dedicated clone, install the commit hooks with `mise exec -- hk install --mise`.
Linked worktrees normally share a hooks directory. Inspect
`git rev-parse --git-path hooks` and any `core.hooksPath` setting first.
Don't replace another checkout's hooks. To run the checks without installing
them, use `mise exec -- hk run pre-commit` on a fully staged selection and
`mise exec -- hk run commit-msg <file>` on the proposed message. See
[repository checks](docs/01-governance/repository-checks.md) for coverage
and the parts that still need review.

Use `mise exec -- uv run --locked -m scripts --help` for
[repository commands](docs/01-governance/repository-checks.md#repository-scripts).
Run `mise exec -- uv run --locked pytest -m "not tlc"` for the script,
[catalog and CLI](verification/catalog/README.md#checking-the-current-repository),
[component layout](verification/component-layout.md) and APM tests.
Install the [TLC tools](verification/README.md) to include the model checks
with `mise exec -- uv run --locked pytest`. For CI's complete Python
selection, including [isolated suites](tests/README.md#isolated-python-projects),
use `mise exec -- uv run --locked -m scripts test-python` with a
[local Chromium browser](scholarly-publication/tests/README.md) available. Run the
[native .NET suites](tests/README.md#native-net-suites) separately with
`mise exec -- uv run --locked -m scripts test-dotnet`. The [PR workflow](.github/workflows/ci.yml) runs the
[combined checks](docs/05-design/ci.md) on a Linux merge checkout.

For the [Node checks](tests/README.md#nodejs-workspaces) use
`mise exec -- uv run --locked -m scripts test-node` on a clean revision.
This installs the frozen workspace in temporary clones for all three
Node lines. Run `mise exec -- pnpm install --frozen-lockfile` in your
working directory only for direct package development.

## Agent setup

After [local setup](#local-checks), run `mise exec -- apm install --frozen`
from the repository root. [Review and enable the hooks](docs/02-architecture/apm-packages.md#agent-setup)
for your CLI before relying on [original input protection](docs/01-governance/repository-checks.md#agent-write-checks).
Start a behavior change with [`$develop-behavior`](develop-behavior/docs/README.md).
Follow the [example from ENG-001 to the C# command](eng/verification/README.md#guidance-oracle).
Use `mise exec -- uv run --locked -m scripts check-acceptance --json`
to inspect what is mapped, not what actually passed.

Use `$review-docs` to check whether readers can follow the current guidance
and `$review-adr` to examine an architectural decision and its tradeoffs.
Use [`$review-verification`](review-verification/docs/README.md) for
independent review of a change's guarantees and coverage. Start with
[local review and completion checks](docs/01-governance/repository-checks.md#feedback-during-development).

## Engineering CLI

Use [eng](eng/docs/README.md) to look up a path's owner and guidance or
[verify the catalog](docs/02-architecture/repository-layout.md#checking-the-catalog).
Both commands run locally. See [building and installation](eng/docs/04-contracts/execution.md)
and [tests](eng/tests/README.md).
