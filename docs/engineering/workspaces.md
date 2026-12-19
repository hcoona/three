# Workspace and Toolchain Setup

The repository owner maintains shared setup guidance; contributors use it before
running project checks. Workspace/build manifests and tool configuration own
membership and executable settings. This guide routes to those authorities
rather than maintaining a second project database.

## Agent Tooling

[The APM manifest](../../apm.yml) selects the repository's agent targets. From
the repository root, run `mise exec --locked github:microsoft/apm -- apm install
--frozen --no-policy` to reproduce the locked deployment. Use
`mise run mcp-sync` to refresh APM-managed MCP registrations only.

Pi and Antigravity CLI (`agy`, APM target `antigravity`) share skills under
`.agents/skills/`. APM writes project MCP registrations to `.pi/mcp.json` and
`.agents/mcp_config.json`, respectively. Review the project files before trusting
the workspace in either client. These targets do not deploy the repository's
custom agents or provide the Copilot LSP registration.

## JavaScript and TypeScript

[The pnpm workspace](../../pnpm-workspace.yaml) defines members, their shared
lockfile/linking and peer-dependency settings (`autoInstallPeers` and
`strictPeerDependencies`), and the
default `catalog` for shared workspace development tooling. [Root scripts](../../package.json) define the build,
typecheck, test, lint and format fan-out. Use [mise](../../mise.toml) for tool version intent
and the lockfile for resolved tool versions.

From the repository root, `pnpm install` prepares the workspace. `pnpm run build`
runs package builds; the typecheck, test, lint and format scripts use `--if-present` for
packages without those scripts. Review needed install scripts with
`pnpm approve-builds`; do not globally disable the package-manager checks.

The [Renovate CLI](../../eng/renovate/package.json) uses an independent npm
lock, outside the pnpm workspace. Its `.npmrc` sets a three-day release age
for dependency resolution, including transitive dependencies; `npm ci` installs
the committed tree without resolving new versions. The shared
[Actions setup](../../.github/actions/setup-renovate/action.yml) selects the
CLI's Node runtime from the lock and verifies it against the installed package.
Repository tools continue to use the Node version from `mise.lock`. The
`renovate-compat` CI job checks installation, startup and configuration. It
restores the local .NET tools, verifies NBGV version metadata for Python
workspace packages with the candidate SDK, and checks the committed uv lock
without upgrading dependencies. This check gates Renovate SDK pull requests
through `Validate`. The scheduled Renovate workflow restores the same local
tools before running the Python lock upgrade in dry-run mode.

[Renovate](../../renovate.json) batches routine updates on Tuesdays in UTC to
reduce PR volume. One update is enough for an ordinary batch. Group by the
native restore or lockfile, not by package name or manager alone:

- NuGet project packages, including the NuGet client, reach `dotnet restore`
  together. Local .NET tools and the compiler SDK have separate update paths.
- Renovate matches `matchFileNames` against detected lockfiles as well as
  manifests. The root pnpm workspace, the Hexo example and the Renovate CLI
  have separate locks and batches. Both pnpm pins stay with the root
  workspace; the shared refresh task still regenerates both pnpm locks.
- Each Bundler and ordinary mise lock has its own batch. Workflow and dev
  container references share a batch without those locks.
- The `Mise CLI` batch updates the explicit `jdx/mise-action` `version`
  inputs together, separately from the action's commit SHA. Each revision
  pins the same CLI release for Renovate and CI.
- uv and the Python workspace share `uv.lock`. Standalone PEP 723 scripts
  form a separate batch. The Python runtime updates with its generated files.

Only updates targeting the same release count toward opening a routine
branch for the [Roslyn pair](dotnet-compatibility.md#roslyn-compiler-host-compatibility)
or the three NBGV pins (NuGet package, local tool and pnpm catalog).
NuGet still validates the graph and the [supply-chain check](../../eng/scripts/check_supply_chain_policy.py)
verifies the resolved NBGV versions. Keep HK with its Pkl schema and APM
refs with their deployment.

Routine groups reuse a version-free title and can reopen after closure. If a
batch remains blocked after rebasing, replay the failing restore or lock step.
Use that result to isolate the failing set or bring missing peers together;
do not infer compatibility from package names or the number of updates.

Lockfile maintenance has its own Tuesday PR. Major migrations retain their
review rules, and vulnerability fixes can open separately on any day. GitHub
automerges eligible PRs after the required checks pass.

To inspect a proposed `renovate.json`, run **Preview Renovate configuration**
from the default branch and enter the number of an open PR targeting that
branch. The workflow reads the JSON blob at the PR head and applies it to
tracked manifests from the controller commit. It uses the locked CLI and the
default branch's operator configuration with local lookup, disabled execution
hooks and an empty credential environment. On the hosted runner, the lookup
process and its descendants may reach the configured DNS resolvers and public
IPv4 TCP ports 80 and 443. These rules stay active until the runner is
discarded. The run summary records both SHAs.
The `renovate-lookup` JSON artifact contains discovered dependencies, proposed
versions, branch names and lookup warnings. Private or rate-limited sources
can lack results. Candidate manifests, global configuration, scripts and
publication effects are outside this preview.

## Python

[pyproject.toml](../../pyproject.toml) owns uv workspace membership. Projects live
under `src/`, with internal delivery fixtures under `tests/`; there is no separate
top-level `OnePython/` workspace. Project
manifests own their dependencies, supported versions and package contracts.

For packages without a source distribution, `tool.uv.required-environments`
makes uv reject versions without a Linux x86_64 wheel during resolution.
This does not restrict the workspace to Linux or guarantee source builds.

The root `.python-version` and setup-uv configuration `.config/uv/uv.toml`
are generated from `mise.lock`, checked against
`mise.toml`. After a Python or UV lock update, run
`mise run sync:python-version`; HK checks projection drift. Synchronize an
existing environment before using `--no-sync`. For example:

```powershell
uv sync --frozen
```

`mise run test:python` runs the
[native Python group](../../src/private/app/workflow-delivery/README.md#native-python-ci-caller)
in explicit full mode against committed HEAD on Linux, including configured
pytest targets and adopted distribution checks. Commit tracked changes before
using this command; Windows contributors need a Linux environment for it.
For the internal application's managed tests, prepare the pinned SDK/tools and
run `dotnet test --project tests/private/app/workflow-delivery/WorkflowDelivery.Tests.csproj`
from the repository root. That project check does not replace the complete native
Python group. Ordinary commits run HK source checks;
affected CI owns project tests. The
[execution contract](hk-execution.md#ci-execution-contract) explains selection,
required results and timing evidence. Scholarly-publication's standalone
script runtime remains governed by its own package contract.

The root pytest configuration releases successful `tmp_path` fixtures and the
implicit temporary session directory after a successful run. Failed test-call
fixtures remain available for diagnosis within pytest's default three-session
retention window; its existing cleanup locks protect active runs. This applies
to all tests using the root configuration in explicit local commands and CI.
Native callers own their separate scratch and cache directories. Root pytest
retention does not establish cleanup of native subprocess files outside
pytest-owned state.

Use an executable temporary filesystem with enough free bytes and inodes for
native integration fixtures. On Linux, check both `df -h` and `df -i` for that
filesystem. A fresh, task-owned `TMPDIR` (or `TEMP` on Windows) outside the
workspace ancestry can isolate a run; preserve its logs outside that directory.
Avoid reusing `--basetemp`: pytest clears that explicit path before a run, and
successful-session cleanup does not apply to it.

Cleanup is best effort. Forced termination can leave files and cleanup locks;
pytest considers an abandoned lock eligible after three days, so interrupted
runs do not have an immediate retention bound. For earlier recovery, preserve
needed diagnostics and confirm the owning run and its child processes have
exited before removing only that run's identified temporary directory. Never
clear shared temporary roots or other runs' data. Native tool caches outside
pytest's session directory follow their own lifecycle.

### Workspace Type Checking

Linux Source conformance runs Pyrefly from the root uv lock as part of the
required Validate check. [The selector](../../eng/scripts/check_python_types.py)
uses the committed comparison from CI, including deletions and both sides of
renames. Explicit full mode selects the check. On affected runs it selects the
check for changes to a member's Python files, stubs, notebooks, type metadata,
package or Pyrefly configuration, applicable NBGV version inputs, or shared
workspace configuration and locks. It derives member roots from both endpoint
locks. Changes outside these inputs skip the type-check environment setup.

Keep the root `[tool.pyrefly].project-includes` equal to the locked uv member
roots. Pyrefly checks those directories recursively. The scholarly publication
plugin is outside the workspace and retains its separate lint task.

The type check uses a disposable environment in the ordinary Linux checkout.
Source conformance provisions the locked Python and uv toolchain and restores
the repository's pinned NBGV tool before installing the full locked uv
workspace. This lets Pyrefly resolve real imports and generated version modules.

## .NET

[dirs.proj](../../dirs.proj) is the active C# traversal for `src/` and `tests/`.
Shared SDK and package selection use
[global.json](../../global.json) and
[Directory.Packages.props](../../Directory.Packages.props).
The [compatibility rationale](dotnet-compatibility.md) explains retained local
exceptions; the referenced build files own their values.

The repository's [framework profile](../../eng/dotnet-frameworks/mise.toml)
and lock install the existing controller and consumer frameworks alongside the
native SDK, in the same `DOTNET_ROOT`. The provider SDK is installation-only:
root `global.json` still selects the compiler and native MSBuild. Repository
setup requires shared .NET installs.

Before selecting shared mode or installing, ensure `DOTNET_ROOT` does not point
inside a version-specific isolated SDK installation. Unset it to use mise's
default shared root, or set `dotnet.dotnet_root` to a separate shared directory.
Otherwise mise can remove the SDK directory while creating its tracking link. If
a global mise configuration enables isolated installs, select shared mode for
the repository setup session by setting `MISE_DOTNET_ISOLATED=false`. Mise does
not move existing SDKs when the isolation setting changes; after selecting a safe
shared root, reinstall the selected versions if they remain isolated:

```bash
mise install --monorepo --locked --force --jobs 1 dotnet
```

Prepare the frameworks before local .NET checks or tool restoration:

```bash
mise run bootstrap:dotnet-frameworks
```

CI provisions this capability before the transferred controller starts.
Existing .NET execution groups use the official setup action, reading the
profile's committed lock; Scope and Node retain their locked mise preparation.
This does not add a compiler variant, change target frameworks or widen feeds.

## Product version inputs

Each product under `src/public/app` or `src/public/lib` owns its version line
from the move to public, including before its first release. Its components and
source generators share that line. Keep its native version convention, including
fixed package versions. Private projects using NBGV share the repository root's
internal build label. Its height advances when the root `version.json` changes.
The informational version records the Git commit for each private build.

For an NBGV product, list tracked inputs that it ships or reads to generate its
artifacts in its `version.json` `pathFilters`. Include linked sources, generator
projects, scripts, licenses, packaged documentation and applicable shared build
files. Tests, validation models and development records advance the height only
when an artifact producer consumes them. If packaging starts reading a new
file outside these paths, update its filters with the producer change.

For centrally managed NuGet versions, use each contributing project's committed
`packages.lock.json`. It captures requested ranges, resolved versions and hashes
per target framework. Native CI still consumes the applicable CPM files for
restore and build. For other shared files a product actually reads, such as an
MSBuild props file or a pnpm lockfile, NBGV tracks the whole file. Keep the
[public library dependency floors](#public-library-minimum-dependency-floors)
when changing which files advance a version.

## TLA+

[`mise.toml`](../../mise.toml) and `mise.lock` provision Temurin Java (`java`)
and the official immutable `tlaplus/tlaplus` `tla2tools.jar` release asset for
`linux-x64` and `windows-x64`. Pin only immutable stable `vX.Y.Z` release tags;
do not bind mutable rolling or overwritten pre-release assets.

HK (`tla-sany`) runs fast `SANY` syntax, semantic, and level checks on `*.tla`
files via [`eng/scripts/tla.py`](../../eng/scripts/tla.py) and
[`eng/linter/TlaSanyCheck.java`](../../eng/linter/TlaSanyCheck.java), resolving
sibling `EXTENDS` and `INSTANCE` modules from each checked module's directory.
Finite-state model checking (`tlc2.TLC`) and `PlusCal` (`pcal.trans`) remain
outside HK ([execution contract](hk-execution.md#ci-execution-contract)); invoke
`TLC` explicitly with an isolated temporary `-metadir`:

```powershell
mise run tla:tlc -- -config path/to/Spec.cfg path/to/Spec.tla
```

Pass an explicit `-metadir <dir>` only when state-directory artifacts need to be
retained outside the repository tree for local debugging.

## Alloy

The root `mise.lock` pins the same official Alloy 6 Analyzer JAR by SHA-256 on
`linux-x64` and `windows-x64`. It uses the repository Java runtime. HK's
`alloy-parse` step invokes the upstream `commands` parser and type checker for
each `.als` source; it does not solve the model. To run **all** commands in a
model with bundled SAT4J:

```powershell
mise run alloy:exec -- path/to/Model.als
```

Declare `expect 0` (UNSAT) or `expect 1` (SAT) on each command whose outcome
matters: a deliberately false `check` expects **1**, a counterexample. An
expectation mismatch fails the command. The [launcher](../../eng/scripts/alloy.py)
discards temporary output by default; add `--output <empty-directory>` to
retain the receipt and XML instances outside the worktree.

## Z3 proof suites

Place a Python module at `src/<project>/proofs/z3/suite.py` to adopt a
required proof suite. The project path can have several components. Use stable
case IDs and return the expected and observed outcome of each obligation. For
example, this suite asks Z3 for a counterexample to a bit-vector identity.

```python
"""Check add-zero for 32-bit words."""

from z3 import BitVec, Solver

PROOF_CASES = ("add-zero",)


def run_proofs() -> list[tuple[str, str, str]]:
    """Look for a counterexample to the add-zero identity."""
    word = BitVec("word", 32)
    solver = Solver()
    solver.add(word + 0 != word)
    return [("add-zero", "unsat", str(solver.check()))]
```

`mise run z3:list` lists suites. `mise run z3:run` runs all of them.
Pass a repository-relative module to run one suite, for example
`mise run z3:run -- src/public/lib/Nanopass/proofs/z3/suite.py`.
The runner checks the exact declared case set. Each result must match a
recognized positive outcome, including `sat` for a required witness and
`unsat` for the absence of a counterexample. Suites that combine several
solver calls can report `proved`, `validated` or `decoded` after checking
their constituent results. Preserve the originating solver diagnostic on failure.

Discovery reads literal declarations without importing proof code. The
suite directory owns its supporting files. For a model that reads shared
files elsewhere, declare an optional literal `PROOF_INPUTS` tuple of
repository-relative files or directories. Directory inputs cover their
tracked contents in CI. Local discovery includes new files in the working
tree. A committed module opts into candidate CI through the Python caller,
regardless of the implementation language of its parent project.

The root `z3` dependency group in `pyproject.toml` and its resolved
distribution in `uv.lock` own the solver dependency. Mise supplies Python and
uv. The shared command runs proofs in an isolated locked environment. HK
continues to check static Python conformance. See the [candidate execution
contract](../../src/private/app/workflow-delivery/docs/design/ci.md#adopted-verification-execution)
for required results and tool binding.

## Repository toolchain

For ordinary GitHub Actions jobs, prefer setup actions maintained by GitHub or
the tool's maintainers. Pass them the versions selected by committed repository
configuration. Use runner-provided tools directly for steps that can work with
the runner image's version, such as the Python script that reads committed tool
versions before setup. When a setup action provides a tool, use that installation
for the rest of the job.

Use mise for tools without a suitable setup action and for workflows that need
its environment selection or grouped provisioning, such as preparing the base and
candidate checkouts or running a planned verification group. Existing release
jobs use mise to install the exact tool versions passed from preparation.

Install the tool versions recorded in `mise.lock` from the repository root:

```bash
mise install --locked
```

The repository validates Linux x64 and Windows x64 lock entries. When tool
versions change, refresh the affected configuration roots instead of running an
unlocked platform-specific install:

```bash
mise lock --platform linux-x64,windows-x64
mise -C src/public/lib/hexo-renderer-asciidoc lock --platform linux-x64,windows-x64
mise -C eng/dotnet-frameworks lock --platform linux-x64,windows-x64 dotnet
```

Run these refresh commands on Linux; WSL is sufficient. On Windows, mise
currently writes no Ruby platform entries
([jdx/mise#14517](https://github.com/jdx/mise/issues/14517)), so a Windows
refresh drops Ruby from the lockfile. Locked installs and lockfile validation
work on both platforms.

`min_version` in `mise.toml` requires mise 2026.10.11 or later. This is a
compatibility floor, not the CI pin. `mise.lock` records managed tools, not
the CLI itself. On Linux, PR CI runs the refresh commands above in Renovate's
safe mode for all three roots when the CLI pin changes. Otherwise it refreshes
only roots with a changed `mise.lock`. This checks that the candidate CLI
reproduces the committed locks, including checksums and provenance, even if
an earlier Renovate run wrote them before a CLI upgrade.

`global.json` is the .NET SDK authority: MISE reads its
`sdk.version` as an idiomatic version file with its built-in `core:dotnet`
backend, and `mise.lock` records that selection. Upgrade the SDK by editing
`global.json` (keep `rollForward` as `disable`) and then run
`mise lock dotnet`. Do not install `version-fox/vfox-dotnet` manually. If that legacy
plugin is already installed, remove it before installing the repository tools:

```bash
mise plugins uninstall dotnet
mise install --locked
```

HK is the sole Git hook and lint runner; the former prek-generated pre-commit
configuration is no longer maintained.

Install the repository-managed Git hooks after installing the toolchain:

```bash
mise exec -- hk install --mise
```

## Git LFS

Commit regular files with an effective `filter=lfs` attribute as canonical Git
LFS pointers. Git LFS represents an empty file with an empty blob. HK checks
every matching path using the Git index for both attributes and content during
pre-commit and hosted source conformance. The check uses Git and the
repository's Python runtime. To repair a raw blob, configure Git LFS and
stage the path again.

## Minimum Release Age

Repository dependency and toolchain resolvers enforce a uniform three-day
minimum release-age cooldown before newly published upstream releases can enter
lockfiles or automated update pull requests, using each ecosystem's native
configuration:

- [`renovate.json`](../../renovate.json): `"minimumReleaseAge": "3 days"`.
  For PEP 621 PyPI updates, Renovate waits four days so files uploaded
  within a day of the first release file can clear uv's three-day cutoff.
  Only three upstream datasources that omit release timestamps carry narrowly
  scoped `packageRules` exemptions: `github-actions` digest/pin updates
  (`minimumReleaseAge: null`), `custom.regex` `nodejs/Release` `git-refs`
  schedule updates (`minimumReleaseAge: null`), and `devcontainer` `docker`
  digest updates (`minimumReleaseAgeBehaviour: "timestamp-optional"`). Both
  `nodejs/Release` and `devcontainer` enable `automerge: true`; major Node and
  .NET test-platform migrations remain manually reviewed.
- [`eng/renovate/.npmrc`](../../eng/renovate/.npmrc): `min-release-age=3` for
  the standalone Renovate CLI npm lockfile.
- [`pnpm-workspace.yaml`](../../pnpm-workspace.yaml) and standalone repository
  pnpm workspaces outside `tests/`: `minimumReleaseAge: 4320` (minutes).
- [`pyproject.toml`](../../pyproject.toml): `tool.uv.exclude-newer = "3 days"`,
  recorded in `uv.lock` as `options.exclude-newer-span = "P3D"`, while keeping
  `.config/uv/uv.toml` exclusively for `setup-uv`'s `required-version`.
  If a wheel arrives late, refresh the lock after it clears the cutoff
  rather than retrying CI with the incomplete lock.
- [`mise.toml`](../../mise.toml): `settings.minimum_release_age = "3d"`.
- Active Ruby bundle roots (`src/public/lib/asciidoctor-latexmath` and
  `tests/private/app/workflow-delivery/Native/Ruby`): `.bundle/config` sets
  `BUNDLE_COOLDOWN: "3"` with `Gemfile.lock` locked on Bundler `4.0.20` or
  later (nested `tests/private/app/workflow-delivery/Native/Ruby/contexts/**`
  fixtures preserve historical pre-4.0 lockfiles strictly for paired endpoint
  compatibility tests).
- NuGet (`dotnet restore`) provides no native CLI release-age setting; NuGet
  updates rely on Renovate's three-day `minimumReleaseAge` gate together with
  committed `packages.lock.json` verification (`RestoreLockedMode=true`).

Any reduction below three days or addition to the timestamp-less Renovate
exemption allowlist requires repository-owner approval.

## GitHub Actions Dependency Pins

Remote `uses` references in workflow files directly under `.github/workflows`
and in composite action steps declared by `action.yml` or `action.yaml` under
`.github/actions` must pin upstream Git actions and reusable workflows to a
full 40-character commit SHA. Remote `docker://` image references must pin a
`sha256` image digest. Include an inline comment identifying the upstream
version for each pin. When a pin points to an untagged commit or an image
without a version, use the inline comment to record its provenance.

## Public Library Minimum Dependency Floors

Published libraries under `src/public/lib/**` declare the lowest compatible
runtime, optional, peer, and language/engine versions they genuinely require
rather than tracking latest upstream releases:

- **NuGet (`src/public/lib/Directory.Packages.props`)**: every
  non-`PrivateAssets="all"` `<PackageReference>` of a packable
  `src/public/lib/**/*.csproj` must be isolated unconditionally in
  `src/public/lib/Directory.Packages.props` (via `Include` or `Update`) using
  an open-ended minimum-floor interval `[x.y.z,)` so public packages never
  inherit floating latest versions from root `Directory.Packages.props`.
- **PyPI (`src/public/lib/**/pyproject.toml`)**: `project.requires-python`,
  `project.dependencies`, and `project.optional-dependencies` declare `>=`
  minimum floors without exact pins or pessimistic caps.
- **npmjs (`src/public/lib/**/package.json`)**: published packages declare
  minimum floors (`^` or `>=`) across `dependencies`, `optionalDependencies`,
  `peerDependencies`, and `engines`. `@asciidoctor/core` in
  `src/public/lib/hexo-renderer-asciidoc/package.json` is the single documented
  exact-version contract exception because Asciidoctor.js minor releases shift
  generated HTML/runtime contracts coupled to the renderer.
- **RubyGems (`src/public/lib/**/*.gemspec`)**: `required_ruby_version` and
  runtime dependencies declare `>=` minimum floors (allowing only major-boundary
  `< N.0` upper guards where SemVer major breaks apply, never exact `=` or
  minor-locking `~>` constraints).

[`renovate.json`](../../renovate.json) disables routine dependency-floor updates
(`enabled: false`) across all four `src/public/lib/**` floor surfaces while
keeping development/test dependency updates, `lockFileMaintenance`, and
vulnerability alerts active. Raising a published library's minimum dependency
or language/engine floor narrows downstream compatibility and requires either
security vulnerability remediation or an explicit owner-authorized compatibility
change in [`docs/delivery-wave.md`](../delivery-wave.md). HK's
`supply-chain-policy` check enforces cross-ecosystem release-age alignment,
GitHub Actions dependency pins, and public-library floor invariants mechanically.
