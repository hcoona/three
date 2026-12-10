# CI Design

## Scope and Consumers

CI caller and executor authors use this scope for finite work planning, native execution and candidate-bound result collection. Selection and shared package qualification have their own scopes.

Start with the [component overview](../middle-level-design.md#components-and-native-responsibilities). The [requirements](../requirements.md) govern this design; the [handoff](../agent-handoff.md#authorization-and-closed-campaigns) retains operation limits. The owner maintains this scope with its affected callers.

## CI Journey

This UML sequence shows responsibilities inside the CI use case. The later
[job-level view](#workflow-realization) zooms into actual hosted transfers.

```mermaid
sequenceDiagram
    participant Caller as CI caller
    participant Facts as Native repository readers
    participant Plan as Impact selection and check resolution
    participant Execute as Native executors
    participant Collect as Required result collection
    Caller->>Facts: Comparison basis and tested candidate
    Facts-->>Caller: Paired facts, coverage and errors
    Caller->>Plan: Native facts, changed paths and explicit mode
    alt Required scope or checks unresolved
        Plan-->>Caller: Planning failure, no full-run fallback
    else Complete finite plan
        Plan-->>Caller: Candidate-bound work, reasons and prerequisites
        Caller->>Execute: Selected checks and native targets
        Execute-->>Collect: Bound outcomes and missing or failed work
        Caller->>Collect: Original plan and expected required checks
        Collect-->>Caller: Required result and visible advisory outcomes
    end
```

The [selection scope](repository-and-selection.md) owns the paired graph and
quality-resolution rules. Native build tools retain compilation ordering;
the caller does not schedule compiler nodes.

## CI Work and Result Contract

CI produces a finite work list before execution. Each selected item identifies:

- the concrete project, native aggregate or artifact target;
- operation and dimensions, suitable runner/toolchain, required external tools
  and required inputs;
- required/advisory status and its resolved preset/native-retained origin;
- real prerequisites and the reasons it was selected.

The workflow has static planning, execution and collection phases. Planning can
supply runner matrices and selected lists; it does not create an arbitrary runtime
graph or queue. Native fact collection may use separate runners where ecosystem
evaluation requires them. These are real transfers, not proof-only phases.

### Documentation-only execution

Preflight resolves the native event to the exact basis and tested candidate
before the Windows scope job. For a selective event it materializes the
selector from the exact basis and executes it in isolated Python. A first
rollout or a change to the selector or CI workflow uses ordinary planning.
A documentation route requires a content-only
change to existing regular, non-executable Markdown records. Each changed path
must be named in a trusted classification whose normalized tree matches the
basis, tested candidate and origin. The digest includes every directory and
file name and mode, and preserves the object ID of each entry other than the
admitted blob IDs and directory trees represented by their entries.

An ordinary successful push on protected `main` may publish the intersection of
its native scope, Python and Ruby classifications. Each admitted record has
complete consumer evidence for ordinary CI. Its contents must be passive
outside source and record conformance. The preflight checks the successful
push run on this repository's CI workflow, its exact attempt's immutable
artifact and archive digest, and the origin commit's ancestry of the current
basis. Changed input manifests, consumers, workflow revisions, or other
unadmitted tree entries invalidate the classification. The current run retains
its basis, tested candidate, route, changed paths and originating artifact in
`ci-scope`.

Explicit full validation, missing or stale optional evidence, path additions or
removals, mode changes and mixed changes use ordinary paired planning. An
invalid event or unavailable required Git endpoint fails preflight. Consecutive
docs edits can reuse a still-valid ordinary artifact within its retention period.

`Validate` accepts documentation-only execution only after successful preflight
and current documentation conformance, with explicit skips for all ordinary
jobs. It downloads the current run's `ci-scope` by the preflight's immutable
artifact ID and verifies that its route, basis and candidate match the current
comparison. A partial rerun can reuse preflight only while that artifact is
readable. A rerun that repeats preflight can create a fresh artifact. Documentation conformance verifies the APM lock, runs the regular HK
file selection and repository-wide controls, and applies the existing Python
type-check selector. It starts without the native scope bootstrap. Ordinary
execution retains its baseline scope producer, all ecosystem and retained-job
joins, and both outcomes of the adopted-verification selection. A missing,
failed, canceled or inconsistent required result cannot pass either route.

### Adopted verification execution

The design for WD-CI-013 consumes the
[registered units](repository-and-selection.md#adopted-verification-inputs).
Each executor receives the original candidate plan and its assigned keys.
Actions provisions the declared runner, locked tools and language runtime
only for selected work. A closed execution partition keeps each prerequisite
with its dependents. Within a partition the runner may share setup, a build
or an oracle generation step. The work list still names each mandatory result.

| Operation             | What the registered entry point executes                                                                                                                                      | Evidence required for a pass                                                                                                                                                                                                                                 |
| --------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `ModelCheck`          | Use the locked Java runtime and TLC or Alloy launcher on the selected Linux runner. Run the registered module and configuration or the Alloy module's commands.               | A positive TLC check completes successfully. A negative control produces its specified violation category and named property. Each required Alloy command gives its declared SAT or UNSAT expectation. A timeout, missing case or tool error fails the unit. |
| `OracleConformance`   | Generate expected outcomes from the candidate model under locked TLC. Pass them to the registered C#, Python or JS/TS test subset on its native runner.                       | The real implementation produces matching outcomes for the required cases. Check the row identities and the executed native subset so an empty export, missing test or skipped comparison cannot pass.                                                       |
| `NativeTestSubset`    | Run the declared native test project and subset on its selected runner.                                                                                                       | A complete passing TRX contains exactly the declared number of tests; skipped, missing, extra or failed tests fail the check.                                                                                                                                |
| `BoundaryTraceReplay` | Invoke the registered project driver with locked TLC and its declared native runtime. Capture external observations, then replay them against the project's unmodified model. | Positive traces reach the final observation. Named controls must produce their designated rejection or incomplete classification. Required observer calibration must succeed. An incomplete positive trace or failed tool blocks qualification.              |

The Linux `Z3Proof` operation uses the locked Python and uv versions to
run the shared proof launcher with the isolated root Z3 dependency group.
The plan includes the exact `z3-solver` distribution from the committed
uv lock. The executor checks the installed solver version, successful
process completion and a passing result for each original case ID. It
retains command diagnostics and the case report with the partition.
Missing, duplicate or unexpected cases, mismatched outcomes, timeouts and
solver errors fail the suite. The existing required receipt join qualifies
the selected suites on the candidate.

The NuGet preparation checks use `NativeTestSubset` in the Windows
`nuget-native-preparation-windows` producer. Its 30-day diagnostic artifact
is collected alongside the adopted partition receipts; the original plan, join
and Validate determine qualification.

Each TLC model check can register a worker count from one through four. The
default is one. The original plan binds the worker count for result collection.

The project owns the capture boundary, ordering, finite bounds, negative
controls and observer calibration. A project adopting replay declares the
trace and diagnostic files its driver must produce. Retain them for the
candidate, including available diagnostics after failures. The replay partition's
producer key names its diagnostic artifact, with an attempt suffix on reruns.
LiteAgensh uses `lite-agensh-workspace-traces`. A required missing
output cannot furnish evidence of success. The Linux native scenario suite
remains an ordinary .NET test variant with its own key. TLAPS and PAL-CS/Pulse
remain project-owned proof jobs.

The executor reports the original plan, partition and candidate-bound
outcomes. The collector owns the verdict under the
[existing join](#result-collection). A complete, empty selection allows
tool setup and execution to be omitted. For selected work it requires one
receipt set from each planned producer and one passing result for each
mandatory key in its assigned partition. The plan comparison includes the
resolved execution contract, so a changed tool or entry point invalidates
the result even when the keys and groups match. A planned producer hosting
only advisory checks must still deliver its result set. Advisory outcomes in
a delivered set remain visible and do not govern qualification. `Validate` must depend on the collection result and enforce it even
if a producer skipped execution. [#2097](https://github.com/hcoona/three/issues/2097)
owns hosted wiring and real candidate evidence.

Each native caller exports the adopted part of its original plan, including
the bound results of any already-executed native prerequisites. A producer
runs adopted prerequisites before their dependents. The `verification-plan`
job requires an explicit empty selection or an immutable artifact ID from
every native caller. A verified empty plan skips both `verification-tests`
and `verification-results`. Otherwise the matrix uses the union of each
partition's planned tools and runner. The result job downloads the original
plan and each receipt by immutable artifact ID, using the original plan ID
and workflow attempt to discover only that execution's receipts. The required
`Validate` job checks the plan, matrix and collection conclusions together.
A rerun that needs verification receipts must execute all their producers in
the same attempt.

TLC projects export oracle rows with `PrintT("PREFIX|CASE|OBSERVATION")`.
The executor checks the registered `oraclePrefix` when supplied and requires
every declared case to appear once. It writes the rows as `CASE|OBSERVATION`
under `WORKFLOW_DELIVERY_TLC_ORACLES`, in a file named after the configuration
with the `.txt` extension. A .NET oracle registration names the test project
and native test filter. The executor requires a complete passing TRX report
for the declared minimum subset.
The locked TLC version identifies an invariant by name. For a temporal
negative control, TLC reports a category without the name, so the executor
requires its configuration to select the named property alone.

A Python or Node oracle registration names the entry point for its native
comparison. Replay registrations name a project driver compatible with the
declared runtime. The executor passes the subset, model and configuration
through `WORKFLOW_DELIVERY_VERIFICATION_SUBSET`,
`WORKFLOW_DELIVERY_VERIFICATION_MODULE` and
`WORKFLOW_DELIVERY_VERIFICATION_CONFIGURATION`. A shell replay driver also
receives the evidence directory as its sole positional argument. The driver
writes `verification-cases.json` and its declared output files into
`WORKFLOW_DELIVERY_VERIFICATION_DIRECTORY`. The report is an array of
`{"id":"case-id","status":"passed"}` objects. A passing case records that
the project driver confirmed the expected observation, including expected
rejections and incomplete classifications. The executor requires exactly
the declared case identities, the minimum count, a successful native process
and every declared output file.

### Workflow Realization

The following UML sequence view is at the level of GitHub Actions jobs in the
root [`ci.yml`](../../../../../../.github/workflows/ci.yml) and the artifacts they
transfer by same-run immutable artifact ID. It omits steps inside each job and
the retained jobs that do not exchange Workflow Delivery artifacts. Validate's
declared `needs` also include preflight, documentation conformance, and the
omitted `mise-lock`, `conformance`, `scholarly-tests` and `renovate-compat` jobs.
The diagram follows the ordinary route after preflight. Every other job in the workflow is
a direct or transitive Validate prerequisite, and
[`test_general_ci_workflow.py`](../../../../../../tests/eng/test_general_ci_workflow.py)
fails when one is not. The participant mapping uses YAML job IDs, not displayed
check names. The ruleset requires only Validate. Displayed job names come
from the linked workflow's `name` fields and matrix expansion and may change
without a ruleset edit. Validate consumes the aggregate `node-tests` result,
so every planned compatibility variant gates merge. The `node-tests` matrix
comes from the Node group's
[planned runtime matrix](../integration/node.md#planned-runtime-matrix), so its
displayed names vary with the plan. Every other job, including `ruby-group`
and `node-group`, gates merge through Validate, directly or transitively.

The diagram uses the aliases below. `Artifacts` is the Actions artifact store,
not a job. The parallel branches show permitted independence after `scope`,
not a guarantee of simultaneous scheduling. Node tests still wait for Node's
retained-selection and planned-matrix outputs; Validate joins only its declared
prerequisites. The .NET rows show the
[tool-grouped execution](../integration/dotnet.md#external-tool-dimension).

| Alias        | YAML job ID                         | Runner         |
| ------------ | ----------------------------------- | -------------- |
| Scope        | `scope`                             | Windows        |
| .NET         | `dotnet-tests`                      | Planned matrix |
| .NET results | `dotnet-results`                    | Linux          |
| Verify plan  | `verification-plan`                 | Linux          |
| Verify       | `verification-tests`                | Planned matrix |
| Verify join  | `verification-results`              | Linux          |
| Ruby         | `ruby-group`                        | Linux          |
| Node         | `node-group`                        | Linux          |
| Node tests   | `node-tests`                        | Linux matrix   |
| Python       | `python-tests`                      | Linux          |
| Prep         | `native-preparation-tests`          | Linux          |
| GitHub       | `github-release-native-preparation` | Windows        |
| Validate     | `validation`                        | Linux          |

`ci-scope` carries selection and reasons. `ci-dotnet-plan` carries the complete
control output, including `python-control.zip` and the Ruby facts helper, and
the original .NET plan.

```mermaid
%%{init: {"sequence": {"width": 70, "actorMargin": 20, "mirrorActors": false}}}%%
sequenceDiagram
    participant Scope
    participant Store as Artifacts
    participant DotNet as .NET
    participant DotNetJoin as .NET results
    participant VerificationPlan as Verify plan
    participant Verification as Verify
    participant VerificationJoin as Verify join
    participant Ruby
    participant Node
    participant NodeTests as Node tests
    participant Python
    participant Prep
    participant Github as GitHub
    participant Validate
    Scope->>Scope: Build candidate control<br/>Read paired native facts<br/>Select work
    Scope->>Store: ci-scope
    Scope->>Store: ci-dotnet-plan
    Scope-->>Github: github_release_native_preparation<br/>Applicability
    Scope-->>DotNet: dotnet_groups<br/>Planned tool groups
    par .NET
        Store->>DotNet: ci-dotnet-plan
        DotNet->>Store: dotnet-group-receipt-*.json
        DotNet-->>Validate: matrix job result
        Store->>DotNetJoin: ci-dotnet-plan,<br/>dotnet-group-receipt-*.json
        DotNetJoin-->>Validate: job result
    and Ruby
        Store->>Ruby: ci-scope,<br/>ci-dotnet-plan
        Ruby->>Store: ruby-group-results
        Ruby-->>Validate: job result
    and Node
        Store->>Node: ci-scope,<br/>ci-dotnet-plan
        Node->>Store: node-group-results
        Node-->>NodeTests: Retained-selection and<br/>planned-matrix outputs
        Store->>NodeTests: ci-dotnet-plan
        NodeTests->>Store: retained-node-*
        NodeTests-->>Validate: matrix job result
    and Python
        Store->>Python: ci-scope,<br/>ci-dotnet-plan
        Python->>Store: python-group-results
        Python-->>Validate: job result
    and Native preparation
        Store->>Prep: ci-scope,<br/>ci-dotnet-plan
        Prep->>Store: native-preparation-<br/>results
        Prep-->>Validate: job result
    and GitHub preparation
        Github->>Store: github-release-native-<br/>preparation-windows
        Github-->>Validate: job result
    end
    DotNetJoin->>Store: .NET verification selection
    Ruby->>Store: Ruby verification selection
    Node->>Store: Node verification selection
    Python->>Store: Python verification selection
    alt Adopted work selected
        Store->>VerificationPlan: Selected original native plans
        VerificationPlan->>Store: Original verification plan
        Store->>Verification: Original verification plan
        Verification->>Store: Partition receipts and diagnostics
        Store->>VerificationJoin: Original plan and receipts
        VerificationJoin-->>Validate: Joined verdict
        Verification-->>Validate: Matrix conclusion
    else Complete empty selection
        VerificationPlan-->>Validate: Empty plan and skipped execution
    end
```

### Native Execution

Native tool setup and queries consume each endpoint's committed locks without
refreshing tracked inputs. Select a tool version compatible with both basis and
candidate before loading its environment, and use native locked mode for setup
and inherited queries. A changed tracked lock is a planning failure, not a
cleanup condition.

Group compatible work around a native execution target. Build and check its
outputs in the same job when there is no runner, permission or independent-lifetime
reason to split them. A Python build can produce wheel and sdist together; one
native invocation can produce multiple declared outputs or establish several
checks if its contract actually covers them. Output count does not determine job
count. Cache sharing is not a semantic prerequisite.

Keep distinct selected checks visible even when they reuse a build. A successful
command cannot stand in for a check it never ran. Native build tools own their
project prerequisite ordering; the CLI must not schedule individual compilation
nodes to reproduce it.

### Result Collection

The required CI result joins the expected work with candidate-bound results.
Every required result must be present and satisfied. Failure, conflicting results,
cancellation, timeout, skipping or missing required work prevents success.
Advisory results remain visible without changing the required result. Collection
must account for failed dependencies; platform cancellation may still prevent a
final report and must not be interpreted as success. For partitioned execution,
each planned producer must deliver exactly one result set. It carries the
original plan used by that producer, including comparison and candidate. The
engine checks it against the planning output, rejects results outside their
partition and requires exactly one pass per mandatory key. Other green results
cannot establish the expected work.

HK retains source/configuration conformance. The control application's tests have
one ordinary CI owner, selected by actual inputs/dependencies. CI never imports
Release authority or exposes publication capability. General C# execution follows
the repository's Windows default unless a declared variant selects another runner.

### Caller Composition

Finite `CI/Callers` composition in the existing C# application assembles the
existing .NET, Node, Python and Ruby requests and collects their original
results, including retained-job scope and record-catalog responsibility. Actions
owns SDK and locked tool setup, the initial native control build and immutable
artifact transport: native Actions/shell bootstrap builds and transfers the
complete control distribution once and prepares the declared native tools. The
scope caller selects retained jobs and changed-coordinate responsibility in the
same process as the .NET plan; it does not reproduce native planners.

Control-resource prepare/query remain separate around endpoint SDK setup; the
scope caller consumes the separate query response, which retains its default
Debug context. The Linux-only Python and Ruby managed preparation scenarios
run directly through .NET, independently of pytest. Their selected source/build/
version/quality triggers, original reports and packages remain required. The
test runner's filter, per-module `--minimum-expected-tests` (which excludes
skipped rows) and exit code qualify them; missing, skipped or failed rows fail.

## Validation Scenarios

| Contract    | Required cases                                                                                               | Primary validation boundary               |
| ----------- | ------------------------------------------------------------------------------------------------------------ | ----------------------------------------- |
| Execution   | Complete selected variants/checks; shared prerequisites; runner mismatch; failed/missing execution           | Work planning and real workflow transfers |
| Tool groups | Declared tools and versions; provisioned version mismatch; undeclared tool removal; exact join across groups | Planning, executor and hosted group runs  |

Concrete CI groups remain in
[.NET](../integration/dotnet.md#native-net-ci-group),
[Node](../integration/node.md#native-node-ci-group),
[Python](../integration/python.md#native-python-ci-group) and
[Ruby](../integration/ruby.md#native-ruby-ci-group).
[Execution boundaries](execution-boundaries.md#workflow-caller-boundaries)
own the common caller inventory and artifact/permission transfers.
