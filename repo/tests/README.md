# Repository tests

Run `mise exec -- uv run --locked pytest repo/tests/` from the repository root.
Omit `repo/tests/` to include the component suites listed in
[pyproject.toml](../../pyproject.toml).

| What to check | Tests |
| --- | --- |
| [Checkout bootstrap](../docs/04-contracts/bootstrap.md) | [Selection oracle and real task](test_bootstrap.py) |
| Repository commands and CI reporting | [Hook commands](test_scripts.py) and [CI evidence](test_ci.py) |
| Agent completion | [Host events](test_agent_feedback.py), [frozen bindings](test_apm.py) and [correlation](../../scopes/eng/tests/test_completion.py) |
| Original input protection | [Hook decisions](test_protect_inputs.py) and [APM installation](test_apm.py) |
| Live file to options subscriber | [Joint models and two-package client](test_reload.py) for [RELOAD-001](../docs/06-acceptance/reload.md#reload-001) |
| Project registration and test isolation | [Catalog schema](test_catalog.py) and [component layout](test_component_layout.py) |
| Finite models and expected counterexamples | [TLC runner](tlc.py) and [cases](test_ownership.py) for both [repository](../verification/README.md) and [eng](../../scopes/eng/verification/README.md) configurations |

Pytest loads [worktrees.py](worktrees.py) for isolated Git and APM fixtures
across suites. The [CI command](../scripts/ci.py) also loads
[ci_pytest.py](ci_pytest.py) to record test discovery and execution.
In the shared suites both CLI consumers verify and use the
[same direct build](../docs/05-design/ci.md#case-evidence). The
[additional model workers](../docs/05-design/pytest.md) have no such fixture.
Exercise the [worker handoff](test_worker_handoff.py) separately from
the [native execution](../../scopes/eng/tests/test_execution.py).
Test [overlap and fallback](test_native_window.py) through the full
caller as well; standalone checks do not exercise that schedule.
An ordinary pytest session builds its own tool on demand. Neither
mode falls back to an installation on the search path.

## Checking a guarantee

The [workspace route test](test_acceptance.py) compares the declared
owners and witness paths with [verified scope evidence](../../scopes/eng/docs/04-contracts/scopes.md)
from the same checkout. The hook checks declared paths without launching
the CLI. A successful precheck is not a whole-checkout ownership verdict.

Run `mise exec -- uv run --locked -m repo.scripts check-acceptance --json`
for declarations. Run `mise run --quiet --raw eng -- verify trace` in a
trusted checkout for the qualified graph. The [handoff tests](test_trace_evidence.py)
exercise consumer failures and compare the returned owner fields with
actual local queries. [Planning tests](test_selection.py) exercise
the [attempt handoff](../docs/05-design/planning.md), including omitted
targets and cases. These concerns do not turn a file query into an
affected-only test selector.
The [route tests](test_acceptance.py) cover incomplete mappings, owners,
naming and model selection. For a merge, inspect `requirements` in the
[attempt report](../docs/05-design/ci.md#case-evidence). Look up each
`checks` and `modelChecks` entry in `selected`, `outcomes` and `exits`.
For C# check the [native locations](test_native_locations.py) against
the declared file in addition to the target's compile inputs. A delivery
script has a process exit rather than case IDs. A manual
obligation has a reason and still needs separate review.

## Adding a pytest suite

For a suite sharing the root environment, add the owner's test root
to `tool.pytest.testpaths` in
[pyproject.toml](../../pyproject.toml). Include the sources in the environment
and update the lint and type-check selections. Registration alone doesn't
run tests. Compare the expected IDs with
`mise exec -- uv run --locked pytest --collect-only -q` from the root.

Under any `tests/` directory, reserve `test_*.py` and `*_test.py` for
modules that contribute at least one collected case. CI reports each missing
module, including tracked files and non-ignored additions. Put support
code in differently named files and store fixture templates as data.
Manual suites and helpers do not need placeholder tests.

## Isolated Python projects

If a product needs a different Python version or dependency set, keep
its native tests in an independently locked project at
`<owner>/tests/pyproject.toml`. Declare `[project]`, its interpreter and
test dependencies, and `[tool.pytest]` with the test paths. Register this
manifest under the owner. Commit an adjacent `uv.lock`. Keep it out of
the shared uv workspace and out of the root pytest selection. Use Python
3.11 or later for `tomllib` and lock a compatible pytest 9 with its
pluggy dependency: the plugin observes `pytest.SubtestReport` and whole
hook calls. Recheck those interfaces on upgrades. The project
is for native tests, not a second environment for repository automation.

Run `mise exec -- uv run --locked -m repo.scripts test-python` at the repository
root for all environments, or use
`mise exec -- uv run --locked --project <owner>/tests -m pytest <owner>/tests`
for one. Check the component's documented prerequisites. CI discovers
cases **before** execution in a fresh environment for each isolated project
and checks modules against Git independently of pytest configuration.
A missing lock, an empty suite or collection in the wrong environment
leaves a gap. The root suite still requires both regular and TLC cases.

Select OS-specific cases for their actual platform. Document the platform
and limits alongside the tests. A missing prerequisite on a supported host
is not an OS boundary. Never count a skipped case as covered.

## Component models

LiteAgensh and Latexmath use [the same SANY API driver](TlaSanyCheck.java)
through [pytest support](sany.py). The SANY main in the locked jar can
return zero on a semantic error. Copy the owner's modules to one fresh
directory, reject duplicate names and check the API result. Keep each
suite's inventory and TLC expectations with its owner. The
[LiteAgensh input checks](../../scopes/lite-agensh/tests/test_inputs.py)
also run when this shared test support changes.

To overlap a reviewed parameterized TLC family with regular or ordered tests,
follow [model enrollment](../docs/05-design/pytest.md#model-enrollment).
Check the original inputs and assertions and keep all configurations.
Do not enroll a test that builds or uses a shared tool, writes shared
files or depends on another test's state. Compare the logical results
and physical tickets, not just the shorter serial worker time.

Keep a component's cases in its own pytest suite and mark model runs
`@pytest.mark.tlc`. Call [run_tlc](tlc.py) with the owner's root, a fresh
`tmp_path`, module name and configuration name without extensions. Place
the specification in `specs/` and the configuration in `verification/`.
The [Python runner](../scripts/ci.py) compares Git's `verification/*.cfg`
inventory with the paths actually supplied to TLC through this helper.
Keep local inventory tests too: they give faster feedback. A temporary
oracle cannot cover a committed configuration. Use `expect_states`
for complete runs. For negative cases assert both the exit and the exact
violation, not just a nonzero exit. Use `expect_invariant` to distinguish
initial-state violations from later ones. A generated oracle can use a
temporary owner and supply `timeout` and `fingerprint` explicitly. For
`PrintT` output, pass `trace=tmp_path / "expected.txt"` and compare the
observed rows as well as the model verdict. Never reuse a previous run's file.

For a [shared protocol](../docs/06-acceptance/groups.md#group-002), keep
the configuration at its owner and pass only the participating roots
to `run_tlc(..., participants=(orders, billing))`. This adds each
participant's `specs/` to TLC's search, not its verification wrappers
or all group members. With this option module filenames must be unique
across those directories and the owner's `specs/` and `verification/`.
No catalog or test selection follows from a model import.

## Node.js workspaces

When adopting Node, pin Node and pnpm in the repository's mise configuration
and lock. Select packages in the root `pnpm-workspace.yaml` and commit
`pnpm-lock.yaml`. Keep generated output out of Git. A private workspace
manifest for shared development tooling is not a component. Register the
actual packages, including example consumers, in the owner catalog.

From a **clean, trusted checkout** use
`mise exec -- uv run --locked -m repo.scripts test-node`. This checks committed
HEAD, not uncommitted edits. For each project-selected Node version
listed by `mise ls --project --json node`, use a fresh clone, verify
`node --version`, and keep independent results. Declare multiple Node
lines with a mise array and lock and install each before running checks.
Each checkout runs a frozen install and
each pnpm member's declared `lint`, `typecheck`, `test`, `build` and
`test:delivery` scripts, in that order. Keep delivery checks local; they
may consume a packed archive but must not publish it.

To cite `test:delivery` as a file witness, use a single direct script
such as `node tests/verify.mjs` (an initial `./` on the path is also
accepted). Use an ordinary file under the selected member's `tests/`,
with path segments made of ASCII letters, digits, dots, hyphens and
underscores; no traversal. A command with options, redirection, shell
operators, comments or other arguments still runs as a member step,
but mentioning a file does not verify it.

Members with tests must type-check them. End the `typecheck` script with
the TypeScript compiler, forwarding `--listFiles --pretty false`. Keep
conventional test files in that compilation. For JS tests use `allowJs`
and start the file with `// @ts-check` so the opt-in travels with the file.
The runner checks both compiler inputs and runtime discovery. Review
compiler settings and any suppressed diagnostics separately.
Installation and builds may execute native package hooks. Use the package's
own commands for edits before committing. Keep lifecycle code in the
package's `build/` and checks in `tests/`; repository commands remain
on the [shared entry point](../scripts/__main__.py).

Use `"test": "vitest run"` and Vitest 5 with tests under the member's
`tests/`. CI collects dynamic cases, matches their relative files and
nested names to the JSON report. Reserve `::` as the separator after
the test file path. CI requires each conventional
`*.test.*` or `*.spec.*` JavaScript or TypeScript file to contribute.
A missing workspace, an excluded file, a duplicate case identifier or
a skipped case cannot pass. Use non-test suffixes for fixture data.
A workspace member without tests need not declare a dummy test command.
Verify examples outside the root workspace separately.

Both callers use the selected [eng worker](../../scopes/eng/docs/04-contracts/node.md).
For a local record add `--report /fresh/external/path.json` to
`test-node`. See [what to inspect](../docs/05-design/node.md) and
[handoff controls](test_node_delivery.py). A local run does not
establish a full merge verdict. The [process doubles](../../scopes/eng/tests/test_node_execution.py)
need no installed Node. Only adopting a workspace requires those tools.

## Ruby gems

When adopting a gem, select and lock Ruby with mise. Use a single
[primary gemspec](../../scopes/eng/docs/04-contracts/project-inspection.md#ruby-gems)
in the component root with `Gemfile`, `Gemfile.lock` and Bundler 4,
RSpec 3 and StandardRB. Put examples under `tests/` in `*_spec.rb` files.
For example, use `--default-path tests` and `--require spec_helper` in
`.rspec`. Keep all examples enabled and put outputs in temporary storage,
not even ignored checkout paths. Do not rely on a global bundle or user
options. Provide any external tools needed by the actual delivery tests.

In a disposable, trusted checkout use the project's frozen bundle and
`bundle exec standardrb` and `bundle exec rspec` from the component.
The [full job](../docs/05-design/ruby.md) additionally checks actual
file and example coverage, with native [RSpec hooks](ci_rspec.rb).
Use a unique leaf description for each indexed witness in its file.
Require package build, content and isolated consumer observations
separately when applicable; a loaded source module cannot establish
that a gem was delivered.

## Whole-attempt coverage

[Assessment](../docs/05-design/assessment.md) joins the original
selections and actual observations, not just two sets of final labels.
Inspect [plan reconciliation](test_selection.py), [judgment](../../scopes/eng/tests/test_assessment.py)
and [delivery](test_assessment_handoff.py) separately. A standalone
test command supplies evidence only for its own work.

## Native .NET suites

Run `mise exec -- uv run --locked -m repo.scripts test-dotnet` at the root
of a trusted checkout. This is the same native check as in CI. It builds
each tracked or non-ignored `*.csproj` below a `tests/` directory in
Release with locked restore, including helpers. Use templates such as
[Project.csproj.in](fixtures/Project.csproj.in) for fixture data.

For local evidence append `--report PATH` with a fresh external path.
The [driver](../docs/05-design/dotnet.md) checks your working tree,
including uncommitted changes. It uses one matching CLI build for
[every test target](../../scopes/eng/docs/04-contracts/dotnet.md).
This is not whole-attempt verification.

The runner compares Git's C# sources under `tests/` with the union of
the test and helper builds' MSBuild `Compile` inputs across frameworks.
A loose test beside its project is a gap even when all discovered cases
pass. Keep non-compiling fixture templates as `.cs.in`. Compilation
does not prove a test was discovered or asserted the right result.

For each target framework, MSBuild identifies test projects through
`IsTestProject`,
`IsTestingPlatformApplication` or `UsingMSTestSdk`. Helpers without
any positive flag are built but not run. The [eng suite](../../scopes/eng/tests/README.md)
is required even if other tests pass. Review the project list and test IDs
when moving or adding a suite; removing a declaration can change the selection.

Install the runtimes for **all** selected frameworks. Each target needs
its own executable and TRX report. The default is Microsoft.Testing.Platform
with JSON discovery. For xUnit projects referencing `xunit.runner.visualstudio`,
use VSTest and require a distinct fully qualified display name per case,
including the argument suffix for each theory row. Match it to its TRX name.
A [method can span batches](../docs/05-design/ci.md#work-within-one-attempt);
it is not a case identity. Duplicate case selections, unsupported
runner formats and missing reports leave a gap.

For example, passing exception objects to a theory can defer enumeration
until execution. Long values can also collapse to the same displayed name.
Use short, distinct, serializable keys and construct the original fixture
inside the test. Compare the old and new scenarios, not just their counts.
Don't use the reported TRX rows to define which rows were expected. The command executes build logic and tests;
[eng catalog verification](../../scopes/eng/docs/README.md) does neither.

NuGet can generate a lockfile without a final newline. If the file check
flags one, normalize only that generated file with
`mise exec -- hk util end-of-file-fixer --fix path/to/packages.lock.json`.
Review the change and rerun the locked build. Don't regenerate the dependency
graph to fix a text-format diagnostic.
