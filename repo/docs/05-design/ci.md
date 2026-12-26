# Checking a pull request on GitHub

The [workflow](../../../.github/workflows/ci.yml) implements the proposed
[CI protocol](../02-architecture/ci.md) with one Linux job for this
repository. The job runs all checks in one attempt. Retrying a single
failed message costs another full run, but
there is no need to select among reports from several jobs or attempts.
The [per-check contract](../04-contracts/ci.md#request) still permits
independent retries if the checks are split later.

## Request and checkout

Use [`pull_request`](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request)
on open, reopen, synchronization and edits. An edit can change the target
branch. This also reruns checks for title edits. Use a fresh GitHub-hosted
runner, read-only contents access, no repository secrets and no shared
build cache. Pin actions by [full commit ID](https://docs.github.com/en/actions/reference/security/secure-use).

Use [checkout](https://github.com/actions/checkout) with full history
and without persisted credentials. Keep the event's merge commit as
the candidate. Use [mise](https://github.com/jdx/mise-action) to install
the locked tools and run the [CI command](../../scripts/ci.py).
The [transitional driver](../02-architecture/engineering-platform.md#cutover)
coordinates the run; [eng assess](assessment.md) decides the
full automated verdict. Pass the following values as data.

| Value | Source | Use |
| --- | --- | --- |
| Candidate | `github.sha` | Check the full ID against the clean checkout before and after verification. |
| Target and source | `github.event.pull_request.base.sha` and `head.sha` | Match both parents of the merge object in order. A mismatch leaves the requested comparison unresolved. |
| Attempt | [Repository, run ID and run attempt](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#github-context) | Identify the run log for every observation. |

## Work within one attempt

Start with empty temporary storage outside the checkout. Keep the
selection separate from the results for [CI-001](../03-requirements/ci.md#ci-001).
The revision identifies the checked-in inputs. Record the resolved
tools, selected .NET SDK, installed runtimes and [actual CLI build](../../../scopes/eng/docs/04-contracts/execution.md#building-on-demand)
in the same attempt. Identify runtime-specific dependencies by their
relative paths, since a portable and a platform-specific assembly can
share a filename.

| Check | Selection and observation |
| --- | --- |
| Files | Run the candidate's `hk check --all` once. |
| Messages | Enumerate `git rev-list head ^base` over complete history. For each ID, read the bytes after the first blank line of the commit object and run the candidate's `hk run commit-msg` on a temporary file. Keep going after a bad message. |
| Repository and models | Collect pytest node IDs before execution. In the shared environment, partition by the `tlc` marker and run both selections. A separately locked test project has its own unfiltered selection. The [pytest plugin](../../tests/ci_pytest.py) records [reports](https://docs.pytest.org/en/stable/reference/reference.html#pytest.hookspec.pytest_runtest_logreport) for setup, call and teardown separately, preserving parameter IDs and skipped cases. |
| Native: Node.js | For a root pnpm workspace or conventional Node test files, [check the exact committed tree](../../scripts/node.py) in a fresh clone. Include the locked install, selected member commands and any discovered Vitest cases. |
| Native: Ruby | After the Node check, verify each [gem and its RSpec session](ruby.md) in an independent clone. |
| Native: .NET | [Build the test projects](../../tests/README.md#native-net-suites) in separate temporary directories. Get target frameworks at locked restore. For each framework build the inner project, inspect its MSBuild test flags and run the selected `TargetPath` with a separate report. |

Keep the Node version in each result. Select and verify the project's
runtimes before the member commands, not just the first one on PATH.
One missing runtime must not suppress checking the rest.

The two native ecosystems contribute to the same native check in
[the model](../../specs/CIEvidence.tla). In a pnpm workspace use
`pnpm -r list --depth -1 --json` for membership, not the subset that
produced results. For Vitest 5 run `list --no-static-parse` to include
tests registered through helpers. Compare paths under the member's
`tests/` and the full name joined with ` > `. Independently check for
[missing files](../../tests/test_node.py) against Git. A build or test
failure in one package does not cancel independent steps. The
[Node command handoff](node.md) uses the same selected CLI as the
pytest operations. A clean tree
afterward cannot establish that a package hook never wrote to a file.

For .NET, [bind each inner target](dotnet.md) and select the runner before discovery. For Microsoft.Testing.Platform,
match the IDs from `--list-tests json` against `testId` in the
[TRX report](https://learn.microsoft.com/en-us/dotnet/core/testing/microsoft-testing-platform-extensions-test-reports#visual-studio-test-reports-trx).
The xUnit v3 runner can report a UID different from the TRX GUID. For
projects with the xUnit VSTest adapter, use the SDK's `dotnet vstest`
for both phases. Before running tests, match the method set from
`--ListFullyQualifiedTests` to the owners of the pinned SDK's English
`--ListTests` rows. Retain each unique full display name, including
arguments, to match TRX `testName`. An unknown format, ambiguous row
names or differing method sets leave a gap.

The [SDK lists each method once per discovery event](https://github.com/microsoft/vstest/blob/v18.12.0/src/vstest.console/Processors/ListFullyQualifiedTestsArgumentProcessor.cs),
not once per assembly. Request diagnostics on the method call even
without a source witness. If a method repeats, require the complete
discovery messages below for that assembly, including the final batch.
Each display row must occur exactly once across the batches and match
the separate listing. Each method's frequency in the file must equal
the number of batches containing it. Order is immaterial. Keep the
original file digest. A source path is needed only for binding, not
for this comparison. In a discovery row, treat a repeated `CodeFilePath`
as absent, never as the first or last value. Reject other duplicate
fields in the batch proof. Recheck these mappings on upgrades.
Don't switch comparison keys to make an incomplete run pass.

For an indexed C# witness the assembly and its compile inputs alone
are not sufficient. Bind only selected IDs with matching native method
and file evidence. MTP schema 1 supplies optional `type.methodName`
and `location.file`. Never parse an MTP display label or the spelling
of a UID as a method. Even two rows of one method may have unrelated
labels, no label or the same label. Keep the label for diagnostics.
Inspect the original discovery document before
normalization. Reject ambiguous selection fields. If only metadata is
ambiguous or unusable (for example, a file or method containing an
unpaired surrogate), run the identified cases and keep their outcomes and exit;
leave the source reference unavailable for [CI-002](../03-requirements/ci.md#ci-002).
For the xUnit VSTest adapter, capture the selected
SDK's [discovery messages](https://github.com/microsoft/vstest/blob/main/docs/RFCs/0007-Editors-API-Specification.md)
from the diagnostic stream of the method listing. Match the batches
and completion against the separate row selection and assembly path.
Use `FullyQualifiedName`, `DisplayName` and `CodeFilePath`, not a Python
approximation of C# syntax. The diagnostic envelope is SDK-specific:
recheck it on upgrades. Missing location evidence blocks binding,
not execution of the native suite. Keep only the normalized
`nativeLocations` in the report, not raw diagnostic logs.
This checks reported source association, not semantic coverage.

Finish independent checks even after a failure. For example, shallow
history leaves message coverage open while file checks and tests can run.
When the visible roots of the base history are true parentless commits,
check the visible incoming messages even if the head history is truncated.
Otherwise a missing base ancestor could already contain those commits.

[Plan](../../scripts/ci.py) pytest environments from the Git snapshot.
For a project with pytest settings directly under an owner's `tests/`,
require a separate lock and run collection and execution with the same
temporary uv environment. Keep the shared test runner and scripts on
the repository Python version. Match module paths to the nearest test
project, and use the shared environment for the remaining modules.
A failed collection doesn't cancel other environments. Keep modules
under an unreadable or malformed test manifest in a separate unresolved
partition. Exclude those directories before pytest imports their tests,
even when configured as shared roots. Name the manifest in the gap,
skip its dispatch and continue
known environments. An unsuccessful prerequisite such as reading the
commit object is a failure, not an exit for an unstarted message hook.

The [execution adapter](pytest.md) supervises these phases. Check
`pytestExecutions` for the sealed assignments, command and native
session records, including each [optional model process](pytest.md#model-enrollment).
The `models` exit belongs to the ordered model worker alone. Check each
additional exit separately. The case and configuration bindings remain in
the original logical suites.

Pytest emits a `SubtestReport` with the same node ID and phase as its
parent. When projecting the journals, [pytest_coverage](../../scripts/ci.py) maps the
reports to the phase outcomes used by [Summary](../../specs/CIProtocol.tla).
A lone parent pass establishes completion. Replace that pass with any
non-passing child outcomes. Keep conflicting parent outcomes and report
missing parents even when every child passed. This projection depends
on the sets of outcomes, not their order. It cannot detect an omitted
iteration inside a completed test; use collected parameters or check
the expected scenario set in that test.

A configured pytest `testpaths` pattern with no collected tests leaves
a gap even if another root supplies both suites. Also compare the
[conventional test files](../../tests/README.md#adding-a-pytest-suite)
in Git with collected paths. This catches an omitted root or ignored module,
not individual missing functions inside a collected module. Keep known missing
cases from a failed discovery but do not use it as a complete selection.
A failed native build leaves a failure and a gap for the unrun suite.
Compare each required case and the process exit separately. Report the
[failures and gaps](../03-requirements/ci.md#ci-003) in the log and exit
successfully only for a complete pass. A job interrupted before assessment
supplies no passing verdict.

Exercise the [local cases](../../tests/test_ci.py) with
`mise exec -- uv run --locked pytest repo/tests/test_ci.py`.

## Local merge replay

To replay a merge, check out the requested merge commit with full history
as a non-root Linux user on a filesystem supporting POSIX permissions.
Permission tests skipped under root cannot establish a complete pass.

Keep the checkout and temporary outputs under private parents (`0700`).
In a dedicated subshell, set `umask 0022` **before cloning** and keep it
for verification. The [DDNS](../../../scopes/cf-ddns-updater/docs/06-acceptance/update.md#ddns-003)
and [Notifier](../../../scopes/coding-agent-notifier/docs/06-acceptance/distribution.md#package-001)
tests check modes in the portable archives before extraction. A clean
Git checkout made with `0077` can supply `0600` documents where the
archives require `0644`. Changing the mask at test time cannot fix
existing files. Use a fresh checkout rather than changing permissions
in a shared worktree.

Review and trust the [local configuration](../../../README.md#local-checks),
install all tools with `mise install --locked` and run
`mise exec -- uv run --locked -m repo.scripts ci --base BASE --head HEAD --candidate MERGE --attempt LOCAL`.
Substitute full object IDs and a distinct local run label. Keep the log.
This exercises the command independently of [host acceptance](../06-acceptance/ci.md#github-integration).

## Native overlap

[PLATFORM-013](../03-requirements/engineering-platform.md#platform-013)
changes the full caller's wait, not the [plan](./planning.md), native
commands or standalone checks. [NativeWindow](../../specs/NativeWindow.tla)
starts with native work pending and no shared request sent.

Use the presence of a root `pnpm-workspace.yaml` file as a timing
hint (`MayOverlap`). A mixed matrix can have a long native stage.
Avoid adding contention by default for .NET alone. The hint proves
nothing about a workspace. Always use [node.required](../../scripts/node.py)
at the native stage, even with no valid plan or no workspace file.

- `Start` distinguishes a created pytest supervisor from a missing
  launch. `Submit` initiates one exchange. On the serial path the
  caller uses `communicate` directly. For overlap, submit that call to
  one private I/O thread. If thread startup fails, close the pipes,
  reap the child and retain the gap and observed exit. Do not rerun
  the tests to obtain a receipt.
- The foreground [caller](../../scripts/ci.py) claims the work before
  invoking any adapter. `Dotnet`, `Node` and `Ruby` record separate
  checkpoints in order. A failed Node step cannot cancel gem discovery.
  Close the native sequence even if a check finds no work. The same
  caller owns all mutable observations. The transport has only the
  process and serialized order. `Drain` ends that exchange, possibly
  before any checkpoint. A transport error cannot count as a reply.
- `Join` ends shared collection. Wait for the transport and child,
  record the exit, check any answer and project the [worker evidence](./pytest.md#closure).
  Retain the existing diagnostic path only for definite pre-dispatch
  failures. `Isolate` represents all later Python projects in sequence,
  possibly none. On the serial path or if the shared exchange could
  not start, run the pending native stages after Python. `Bind` links
  the closed stages before [assessment](./assessment.md). Internal
  adapter steps do not advance these stage boundaries.

Use a stable, trusted checkout and one immutable job tool. Keep .NET
build outputs private and Node and Ruby installs in their own
clones. Keep each gem's home and temporary directory private too.
Review shared pytest consumers for conflicting writes and dependencies
on native side effects. Human log lines can interleave; check each
structured result by identity. Progress assumes eventual scheduling,
finite commands and pipe closure, not a resource or time guarantee.

## Case evidence

For a local replay append `--report /fresh/external/path.json` in an existing
directory. The command refuses an existing path or a path in the checkout.
Without it, keep the new temporary file named by `Evidence:`. An interrupted
run without a complete report is not a pass. Keep the run log too; it
identifies the built executables and other diagnostics.

Check the [assessment and its admission](assessment.md#reading-evidence)
separately from individual adapter results. Use the report's `requirements` to locate a guarantee by owner and ID.
The candidate's acceptance index defines representative checks before the
run. Link them to actual selected cases or delivery exits and, for a TLA+
route, an observed configuration. A missing binding leaves a gap even if
another test in that module passed. A manual route has no automatic
verdict. Follow the linked outcomes and process exits; selection alone is
not success. Scope, attribution, model fit and refinement still need review.

The [job handoff](../../../scopes/eng/verification/README.md#one-job-build)
is the same in `test-python` and `ci`. `prepare_eng` prepares one locked
[direct build](../../scripts/bootstrap.py) in fresh private storage before
either worker starts. It shares the local task's builder, not its cache. Strip
pytest report destinations from its environment. Build without evaluating
the catalog. Publish the launch path and relative payload digests only
after success. A partial output is not a selection. Record the observed
process exit before validating the payload. A zero exit with missing
files is a gap, not an unknown process outcome. Never manufacture an
exit when launch itself failed.

In full CI, [verify_trace](../../scripts/ci.py) rechecks that selection
before running [`eng verify trace`](../../../scopes/eng/docs/04-contracts/trace.md).
Require the matching process exit and [both sets of declarations](../../verification/README.md#trace-evidence).
Inventory requirements and decisions separately. Even when an automatic
harness points at a manual-only case, retain the structural declarations
for review. Collect structurally readable test links even when the
file-only hook rejects their suite placement. A missing collection
cannot supply an empty comparison.

The [file check](../../scripts/acceptance.py), the CI inventory and
the [trace adapter](../../scripts/trace_input.py) each build a fresh
`document_index` from their own inputs. Sort the paths once per index.
For each name, visit the name itself and its logical parents. This
gives each documentation root the same ordered subsequence as filtering
by `Path.is_relative_to`, including misplaced and non-Markdown files.
Keep the full file set for links and witnesses. The adapter receives
its inventory on stdin and runs neither Git nor Pkl. Only import
`subprocess` when needed for discovery or error handling.

Compare the actual admitted guide, parent and evidence-owner fields
with the snapshot's verified scopes and local file observations. The
[report consumer](../../scripts/trace_report.py) checks the wire fields.
For an automatic witness match the observed owner's direct suite to both
the declaring scope's eligible suites and the test path, by whole path
segments. Compare supplied facts only. Do not infer ownership in the
driver or qualify this response using a different trace. Reject duplicates
or field changes independently of order. Record the
process exit in `exits.trace`, accepted declarations in
`decisionDeclarations` and a qualified `trace` only on success. Keep
`requirements` with observed bindings when available even on trace
failure; then they are unqualified declarations, not proof of a valid
graph. Continue independent suites. The narrower `test-python` driver
does not issue the full-attempt trace or plan request.

In a full attempt [verify_plan](../../scripts/ci.py) binds the
[discovery plan](planning.md) to that request before dispatch.
Read `impact` for review hints and `plan` alongside the qualified
`trace` for the full obligations. A rejected response leaves a gap,
not a partial plan. See `exits.plan` for an observed process exit.
`expansion` holds incoming commits, pytest environments and module
inputs, restored frameworks, inner build roles, Node versions, members
and declared commands. Check those against `selected`, `outcomes`
and `exits`, not only totals. These records are local to the attempt;
no prior snapshot is needed to request all current checks.

The [session fixture](../../tests/worktrees.py) in each shared worker
matches its observation against that selection before returning the path.
A missing or changed build blocks use, not unrelated tests. The driver
also compares both records with its original in-memory selection. In
`inputs`, compare `eng build`, `eng build repository` and `eng build models`.
All three need the same file digests, as do the execution operations
and `eng build trace` and `eng build plan` in a full attempt. Check each launch path in the log.
A missing assembly digest leaves a gap. The two observations need not
arrive together. They are not an automatic match for another checkout
or a new attempt.

The workflow requests one JSON file and uploads it even after a failed
verdict, under a name containing the run ID and attempt (14 days).
Compare `request` with the live parents, candidate and attempt. Check
`tools`, the `inputs` inventories, `selected` IDs, `outcomes`, `exits`,
`failures` and `gaps`. The project and target or Node runtime are in the
suite key. Python case IDs include the phase. Do not count phases or
runtime subtests as additional selected cases. `subtests` records counts
of child reports by suite, parent phase and outcome, not parameter values.
For a gem inspect [rubyExecutions](ruby.md), the RSpec IDs and the
style, discovery, installation, supervisor and native exits.
For .NET inspect [dotnetSetup and dotnetExecutions](dotnet.md#transfer-and-closure).
For a Node workspace inspect [nodeSetup, nodeExecutions and
nodeDiagnostics](node.md#reading-a-report). Both the native command
and its supervisor need an exit. The reporter projection is not
a copy of Vitest's scratch file.
Raw logs, work directories and unrelated environment
variables are not part of the artifact. Keep private data out of test IDs.
A missing upload requires investigation; a candidate-produced artifact
cannot certify the integrity of its own checker.

For a local change, run `mise exec -- uv run --locked -m repo.scripts review-scope --base BASE`.
The [Git reader](../../scripts/review.py) runs without importing the
suite drivers, so it can report a deleted adapter. It compares the
working tree (including non-ignored additions) with the
prior commit, showing deletions, criteria and automation changes.
A change to `mise.lock` alone can replace hk. For npm tools installed
by mise, also inspect the dependency graph in `aube-lock.yaml`: the
same tool version can resolve different packages. Include both names,
`uv.lock`, `pnpm-lock.yaml`, `apm.lock.yaml` and NuGet's
`packages.lock.json` and `packages.<project>.lock.json` at any depth.
Flag the workspace and resolution inputs `pnpm-workspace.yaml`,
`nuget.config` and `dotnet-tools.json` too. Include Ruby gemspecs, Gemfile
and lock, Rakefile, `.bundle/config`, `.standard.yml`, `.rspec` and
`.rspec-local`. Match names without running
a resolver; review custom paths in the full diff. Also inspect [pending paths](../../../scopes/eng/docs/04-contracts/planning.md#reading-the-answer)
for staged edits that cancel out in the working tree. For
C# projects, build inputs and catalog changes, follow the MSBuild
reminder to check the actual scope of inherited overrides. Reader and
automation changes also point to the [authority boundary](../02-architecture/engineering-platform.md#where-to-add-behavior).
CI records these hints for the exact base and candidate instead. Renames
expose both paths. This is not a dependency graph, a substitute for the
full diff or grounds to omit tests. Use the [independent review procedure](../../../scopes/review-verification/src/review-verification/SKILL.md).

## Using a run

Keep the result attached to its request. A [rerun](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs)
retains the original event revision. Once a new attempt starts, wait
for that attempt. Never read results from an earlier workspace.

At review time compare the requested base, head, merge and selected
attempt with the run. If the target advanced, rerunning the old job
cannot check a new merge. Obtain a new PR event for the current merge.
If no matching run exists, including when a merge conflict prevents
execution, verification remains open. See [CI-002](../06-acceptance/ci.md#ci-002).

This first integration covers PR events. Direct pushes, merge queues,
automatic refresh on a base push and enforcement at merge time are
outside its scope. The [independent reviewer](../01-governance/repository-checks.md#reviewing-changes-to-checks)
still examines changes to the workflow and checks themselves.
