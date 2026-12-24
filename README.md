# Three

This worktree migrates Three's projects to the
[component catalog](repo/repoCatalog.pkl) and checks from
[template_default](https://github.com/hcoona/template_default/tree/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2).
The [first source snapshot](https://github.com/hcoona/three/tree/f6c0c76bfba5959ada275fc7b359405ee0a29e2e)
owns the pre-migration code, licenses and history. The two histories are
intentionally independent. See the [license notice](LICENSE) and each
component's own terms. Nothing here publishes a package or replaces a release.

The template's original notes and discussion remain upstream. Citations in
the inherited guidance point to that revision, not to new Three requirements.

## Projects

- [APT Repository Publisher](scopes/apt-repository-publisher/README.md) — private .NET application.
- [Asciidoctor Latexmath](scopes/asciidoctor-latexmath/README.md) — public Ruby library for rendering trusted math sources.
- [Cloudflare DDNS Updater](scopes/cf-ddns-updater/README.md) — public, single-run NativeAOT command.
- [Cloudflare Worker Deployer](scopes/cloudflare-worker-deployer/README.md) and [R2 OIDC Broker](scopes/r2-oidc-broker/README.md) — two private Workers with a [joint contract](scopes/worker-federation/docs/README.md).
- [Coding Agent Notifier](scopes/coding-agent-notifier/README.md) — public Copilot extension installer and Telegram delivery worker.
- [Steam Account History to CSV](scopes/steam-account-history-to-csv/README.md) — browser extension.
- [Hexo AsciiDoc renderer](scopes/hexo-renderer-asciidoc/README.md) — public Node.js library and local sample site.
- [Qidian Novel Downloader](scopes/qidian-novel-downloader/README.md) — private .NET application.
- [Document Translator CLI](scopes/document-translator-cli/README.md) — private .NET application.
- [LiteAgensh](scopes/lite-agensh/README.md) — private .NET coordinator for local coding peers.
- [Scholarly Publication](scopes/scholarly-publication/README.md) — private PDF and print workflow plugin.
- [Enterprise Translation Team](scopes/enterprise-translation-team/README.md) — private Copilot CLI plugin.
- [Options change deduplication](scopes/MicrosoftExtensions.Options.DedupChangeExtensions/README.md) — public .NET library.
- [nbgv-python](scopes/nbgv-python/README.md) — Python library, CLI and Hatch sample.
- [PNGCS](scopes/Hjg.Pngcs/README.md) — public .NET PNG library.
- [WebHDFS file provider](scopes/WebHdfs.Extensions.FileProviders/README.md) — public .NET library.
- [xUnit logging](scopes/XunitLogging/README.md) — companion .NET packages for xUnit v2 and v3.
- [Hcoona.Nanopass](scopes/Nanopass/README.md) — public .NET compiler framework.
- [Memoization.Net](scopes/Memoization/README.md) — public .NET library.
- [MSTest logging](scopes/MicrosoftExtensions.Logging.MSTest/README.md) — public .NET library.
- [PhiFailureDetector](scopes/PhiFailureDetector/README.md) — public .NET library.
- [CircularList](scopes/CircularList/README.md) — public .NET library.
- [HTML for SuperMemo](scopes/html-sm-processor/README.md) — private Python application.
- [SuperMemo MCP](scopes/supermemo-mcp/README.md) — private Python helpers and a [Windows menu diagnostic](scopes/supermemo-mcp/diagnostics/README.md), not a server.

## Overview

Start from human requirements and constraints. Refine them into contracts,
behavioral models such as TLA+ specifications, and implementation designs.
Trace each guarantee through testing, acceptance and maintenance.

## Key Ideas

For any rule, a reviewer should be able to find [who proposed it](repo/docs/01-governance/traceability.md#a-mixed-conversation),
[why it was adopted](repo/docs/02-architecture/adr/README.md) and
[which revision was verified](repo/docs/01-governance/traceability.md#following-a-change).

## Repository design

A [component](repo/docs/01-governance/component-classification.md) owns its
requirements and support commitments. It can use several projects to
build and test them. A group can own tests shared by several components.
[Register each project](repo/docs/02-architecture/repository-layout.md#registration)
with its owner in [repo/repoCatalog.pkl](repo/repoCatalog.pkl).
Keep repository assets under `repo/` and independent children
in their parent's [scopes/ slot](repo/docs/02-architecture/repository-layout.md#physical-layout).
Use the [documentation guide](repo/docs/README.md) to find the original inputs,
current rules and decisions behind the design.

## Local checks

Before cloning for Linux package checks, see [checkout permissions](repo/docs/05-design/ci.md#local-merge-replay).
From the repository root, review the configuration and run these commands
with [mise](https://mise.jdx.dev/) installed.

For a fresh installation, use a shared .NET root for both installs (set
`MISE_DOTNET_ISOLATED=false` before setup). Do not point `DOTNET_ROOT`
into a version-specific mise installation. The [framework profile](repo/verification/dotnet-frameworks/mise.toml)
supplies .NET 10 for the xUnit minimum-dependency suite.
[global.json](global.json) still selects the .NET 11 compiler.

```sh
mise trust mise.toml
mise install --locked apm dotnet hk node pkl pnpm python ruby shfmt uv
mise -C repo/verification/dotnet-frameworks trust mise.toml
mise -C repo/verification/dotnet-frameworks install --locked dotnet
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
[repository checks](repo/docs/01-governance/repository-checks.md) for coverage
and the parts that still need review.

To use the [checkout's engineering CLI](repo/docs/04-contracts/bootstrap.md)
without installing a package, run
`mise run --quiet --raw eng -- context scopes/eng/src/Program.cs` or
`mise run --quiet --raw eng -- verify layout`. Use a trusted checkout:
the task can build its CLI even when the catalog is invalid.

Use `mise exec -- uv run --locked -m repo.scripts --help` for
[repository commands](repo/docs/01-governance/repository-checks.md#repository-scripts).
Run `mise exec -- uv run --locked pytest -m "not tlc"` for the script,
[catalog and CLI](repo/verification/catalog/README.md#checking-the-current-repository),
[component layout](repo/verification/component-layout.md) and APM tests.
Install the [TLC tools](repo/verification/README.md) to include the model checks
with `mise exec -- uv run --locked pytest`. For CI's complete Python
selection, including [isolated suites](repo/tests/README.md#isolated-python-projects),
use `mise exec -- uv run --locked -m repo.scripts test-python` with a
[local Chromium browser](scopes/scholarly-publication/tests/README.md) available. Run the
[native .NET suites](repo/tests/README.md#native-net-suites) separately with
`mise exec -- uv run --locked -m repo.scripts test-dotnet`. The [PR workflow](.github/workflows/ci.yml) runs the
[combined checks](repo/docs/05-design/ci.md) on a Linux merge checkout.

The [DDNS package checks](scopes/cf-ddns-updater/tests/README.md) require
Linux x64, a C compiler, NativeAOT prerequisites, binutils and dpkg-deb.
They extract packages in temporary directories; they do not install them.
The [Notifier tests](scopes/coding-agent-notifier/tests/README.md) also
use Linux x64 NativeAOT and Node.js. Use a disposable profile without
credentials; the tests use a simulated session and in-memory HTTP.
The [APT publisher suite](scopes/apt-repository-publisher/tests/README.md)
also needs APT, dpkg and GnuPG. Run as an ordinary Linux user. It installs
only synthetic marker packages into a temporary, isolated dpkg root.

For Worker development on Linux x64 first [prepare the separate test profile](scopes/cloudflare-worker-deployer/tests/README.md#preparation).
Keep `WORKER_TEST_INSTALLS` set for both Node and full CI. Use a disposable,
credential-free environment. The [isolated HTTP tests](scopes/worker-federation/tests/README.md)
also require the frozen pnpm inputs to be in the local store.
No deployment or real account is needed.

For the [Node checks](repo/tests/README.md#nodejs-workspaces) use
`mise exec -- uv run --locked -m repo.scripts test-node` on a clean revision.
This installs the frozen workspace in temporary clones for all three
Node lines. Run `mise exec -- pnpm install --frozen-lockfile` in your
working directory only for direct package development.

The [Ruby suite](scopes/asciidoctor-latexmath/tests/README.md) uses
Bundler 4, StandardRB and RSpec. The full job builds and installs the
gem in temporary state. It needs native build tools, the .NET tool
manifest for NBGV, and real `pdflatex` and `dvisvgm` with PDF support.
See [runner packages](.github/workflows/ci.yml). The installed consumer
uses synthetic trusted formulas, not a user's document or global bundle.

## Agent setup

After [local setup](#local-checks), run `mise exec -- apm install --frozen`
from the repository root. [Review and enable the hooks](repo/docs/02-architecture/apm-packages.md#agent-setup)
for your CLI before relying on [original input protection](repo/docs/01-governance/repository-checks.md#agent-write-checks).
Start a behavior change with [`$develop-behavior`](scopes/develop-behavior/docs/README.md).
Follow the [example from ENG-001 to the C# command](scopes/eng/verification/README.md#guidance-oracle).
For a trusted checkout use the [trace commands](scopes/eng/docs/04-contracts/trace.md)
to follow an obligation. A declared or verified link is not a passed test.

Before claiming completion, run
`mise run --quiet --raw eng -- agent status --base REV` with the agreed
base commit. [Status](scopes/eng/docs/04-contracts/completion.md) shows
outstanding evidence and manual work. The optional [session and stop
events](repo/docs/04-contracts/agent-feedback.md) can build the checkout
CLI and request a follow-up turn. Neither the command nor the hook
approves a change.

Use `$review-docs` to check whether readers can follow the current guidance
and `$review-adr` to examine an architectural decision and its tradeoffs.
Use [`$review-verification`](scopes/review-verification/docs/README.md) for
independent review of a change's guarantees and coverage. Start with
[local review and completion checks](repo/docs/01-governance/repository-checks.md#feedback-during-development).

## Engineering CLI

Use [eng](scopes/eng/docs/README.md) to look up a path's owner and guidance or
[verify the catalog](repo/docs/02-architecture/repository-layout.md#checking-the-catalog).
Use `eng verify layout` to check placement as well as registration.
To find enclosing guides, accepted decisions and obligations referring
to a file, or to check all owners, use:

```sh
mise run --quiet --raw eng -- trace repo/tests/test_apm.py
mise run --quiet --raw eng -- verify trace
```

To review changes from a commit in a trusted checkout:

```sh
mise run --quiet --raw eng -- impact --base HEAD
mise run --quiet --raw eng -- plan --base HEAD
```

[Impact](scopes/eng/docs/04-contracts/planning.md) explains potential
relationships, not proof of consumption. The plan requests **full**
verification even on an empty change. It does not run tests. Without
a compatible base snapshot old ownership remains unknown.

Trace and planning operations run the checkout's Python declaration reader and
require a valid workspace. Use `context` for local repair.
See [building and installation](scopes/eng/docs/04-contracts/execution.md)
and [tests](scopes/eng/tests/README.md).
