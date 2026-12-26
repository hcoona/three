# Engineering responsibility acceptance

## PLATFORM-001

Refines [PLATFORM-001](../03-requirements/engineering-platform.md#platform-001) via [check_commands](../../scripts/policy.py): check the registered script vocabulary, not the language or spelling of an implementation file. The [entry point](../../scripts/__main__.py) separates [review hints](../../scripts/review.py) and fast feedback from suite startup.
Predicate: for one checkout the actual parser choices must be a subset of the retained entry points. Registration order is irrelevant. For a fixed Git comparison, lockfile names contribute to review regardless of the order or presence of manifest edits. For a fresh invocation, changing only an unrelated suite import must not change a guard decision or prevent a scope comparison. This bounds the transition, not the contents of each command.

| Change | Required observation |
| --- | --- |
| Add a second owner query behind the existing Python runner | The [public file check](../../tests/test_scripts.py) names the extra command. A different spelling or alias is still a registration. |
| Put a standalone launcher under a shared pytest root and remove its shell suffix | The [script check](../../scripts/policy.py) still names the extensionless file beginning with `#!`, whether tracked or new. Keep ordinary data and native source outside the suite distinct. |
| Change only the implementation of an existing query | [Review scope](../../scripts/review.py) highlights engineering code and the boundary guide. Independent review compares prior decisions and checks for new interpretations. |
| Update only the hk version in `mise.lock` | The [public command and CI reader](../../tests/test_ci.py) report the lock as automation. Repeat with nested ecosystem locks. Keep the complete inventory, including ordinary files without a hint. |
| Point an automated decision at an acceptance heading whose only route is manual | Reject the test label. A manual review procedure can coexist with an automated route but is not an automated pass. |
| Put a working test between a component and the repository in an unregistered container | Reject the link even when the runner collects it. The [verified scope comparison](../../../scopes/eng/docs/06-acceptance/scopes.md#eng-005) must not authorize it. |
| Reuse a stale tool after a failed build | No verified scope or successful run. Follow the [build selection cases](../../../scopes/eng/docs/06-acceptance/first-version.md#eng-004). |

In a disposable checkout move the CI controller or Node adapter out
of its import path. Keep [both paths visible](../../tests/test_ci.py)
to `review-scope`. A bad base must still fail, naming the command on
stderr with no traceback or answer on stdout. With the adapter missing,
check a [denied edit and a valid title](../../tests/test_scripts.py),
[declaration diagnostics](../../tests/test_trace_evidence.py) and the
[checkout task](../../tests/test_bootstrap.py). Require `test-node` and
`script-policy` to fail on the missing implementation. Remove the input guard instead:
neither the guard nor the package check may report success.

Run the shared file checks and both the repository and `eng` suites.
The first row is the representative check. Follow the remaining links
and inspect the [boundary audit](../../verification/engineering-boundaries.md)
before authorizing a transfer. These cases do not certify the reviewer.

## PLATFORM-002

Refines [PLATFORM-002](../03-requirements/engineering-platform.md#platform-002) via [acquire](../../scripts/bootstrap.py): authorize only a matching executable and publish only a successful complete selection for later calls. Follow the [reuse profile](../05-design/bootstrap.md#reuse-profile) before approving changes to the [project](../../../scopes/eng/src/eng.csproj) or [package lock](../../../scopes/eng/src/packages.lock.json) for reuse.
TLA+: [Acquire](../../specs/Bootstrap.tla) → [ExactLaunch](../../verification/BootstrapOracle.cfg)

Compare [all modeled transitions](../../tests/test_bootstrap.py) with
the selector. Test the [real task](../04-contracts/bootstrap.md) separately.

1. Start in a new worktree with no installation. Compare help, misuse,
   a relative path with spaces and a failed and repaired catalog with
   explicit CLI runs. No extra build for ordinary project or data edits,
   or a second worktree with the same tool inputs.
2. Keep a stale same-version tool on the search path. Change only a rule
   without changing its size or timestamp. Observe the new answer and
   reuse the original build after restoring the rule. Vary shared build
   inputs and locked dependencies independently. Hold a compiler response
   path fixed while changing a symbol, then supplying an invalid option.
   Repeat with a broken runtime template, a changed apphost template,
   redirected and project-specific locks, and a runtime identifier graph
   used to select an apphost. With an isolated user profile, change
   only the package directory in user NuGet settings. Compare with a
   fresh locked build. Include adding and removing configuration files.
   Check identical relative settings in linked worktrees with a populated
   store beside one and an unusable path beside the other. A warm cache
   must never mask a fresh build error. Prime Python bytecode for the
   launcher, change just its build target without changing length or
   timestamp and require the failing target, no launch and no publication.
3. Damage a dependency, interrupt publication, fail after writing output,
   remove an output and prevent launch. Replace a receipt with a FIFO
   on POSIX. Reject it without waiting for a writer. No stale answer may
   appear.
   Run the [job checks](../../tests/test_ci.py) with developer state
   available and require the separate CI selection.
4. Point SDK intermediates at a fixed location inside or outside the
   checkout. Both the launcher and the job must ignore those locations.
   Repeat the preserved-timestamp rule edit and a compile failure. Check
   the actual answers and absence of writes, including the reference
   assembly. An arbitrary caller variable must not become an MSBuild
   property. Verify it is still visible to the launched CLI.

These checks assume a stable checkout. Review the
[profile](../05-design/bootstrap.md) whenever the build changes.

## PLATFORM-003

Refines [PLATFORM-003](../03-requirements/engineering-platform.md#platform-003) via [verify_trace](../../scripts/ci.py): require the selected tool's complete qualified trace to match both prior declaration inventories for this attempt.
TLA+: [Admit](../../specs/TraceEvidence.tla) → [ExactEvidence](../../verification/TraceEvidenceOracle.cfg)

1. Compare full requirement and accepted ADR declarations by owner and
   local ID, including every field. Reordering is immaterial. A dropped
   manual obligation, missing review row, changed mode, duplicate key,
   malformed document or wrong exit blocks qualification.
2. Verify the exact [job selection](../../../scopes/eng/verification/README.md#one-job-build)
   before use. Damage a dependency after selection: never start a
   different tool or repair it in the consumer.
3. Hold the executed tests fixed while pointing an accepted rule at a
   proposed ADR. Preserve file-only feedback without a build. Require the
   [trace check](../../../scopes/eng/docs/06-acceptance/trace.md#eng-008)
   to reject the candidate. Keep the declared bindings and independent
   test outcomes in the report, not a qualified trace or a passing verdict.
4. Leave an accepted `Test` link pointing at a newly manual route.
   Reject qualification but preserve the complete decision inventory.
   Break the requirement inventory independently; the decision inventory
   is still needed. Check the inverse too.
5. Keep declarations, case IDs, outcomes and exit fixed. Substitute
   a different existing root for a test, implementation, rule or guide
   parent, omit a component identity or repeat one literal component ID
   across distinct roots in both observations and guides. Reject the
   submitted trace; a later correct query cannot repair that observation.
6. Drop a verified suite, eligibility, project array or contract map.
   Change the test owner and the file observation together while leaving
   the path in another suite. Refuse the inconsistent evidence. On an
   actual ineligible witness, keep both original declaration inventories
   even when the fast hook also rejects it.

## PLATFORM-004

Refines [PLATFORM-004](../03-requirements/engineering-platform.md#platform-004) via [Reconcile](../../../scopes/eng/src/AttemptPlan.cs): compare the original requests with completed checks within one attempt, never reducing them to the observed subset.
TLA+: [Close](../../specs/PlanHandoff.tla) → [ExactCoverage](../../verification/PlanOracle.cfg)

1. Compare the [modeled handoff](../../verification/PlanOracle.tla) to
   the report consumer. A different candidate with the same tree, stale
   attempt, changed tool, shortened answer or process failure cannot
   yield a usable plan. Compare the admitted trace, direct membership
   and participation links, decision targets and explicit file references.
   Drop a reference while keeping its declaration and the actual test.
   Report a directly registered project as configuration even though a
   neighboring file still identifies the owner. Reject each mismatch
   and preserve the independently admitted trace.
2. Drop one restored .NET target with its sources still compiled by
   another target. Drop a helper. Omit a Python environment, Node runtime,
   member command, selected case or exit independently. Do not accept
   passing neighbors. Deliver results after an exit with no pre-bound
   selection: keep observations and failures but never backfill the
   selection. An extra build, message or member command exit also leaves
   a gap. A workspace without Node inputs must not accept a complete
   unrequested Node expansion. Keep failures despite conflicting exits.
3. Compare an empty change and an unavailable prior owner inventory with
   the full [baseline](ci.md#ci-001). Retain separate process and case
   results, every declaration, manual review and unfiltered discovery.
   A clean plan is not an execution or permission to merge.

## PLATFORM-005

Refines [PLATFORM-005](../03-requirements/engineering-platform.md#platform-005) via [receive](../../scripts/pytest_execution.py): require one matching closure per preselected slot before admitting the session evidence.
TLA+: [AdmitWorkers](../../specs/WorkerHandoff.tla) → [ExactReceipt](../../verification/ReceiptOracle.cfg)

1. Compare a [full and incomplete handoff](../../tests/test_worker_handoff.py).
   Keep the same phase names but drop an exit, replace one worker,
   repeat a prior invocation, or terminate after writing all phases.
   Preserve actual failures on malformed or missing evidence.
   Include a malformed sibling manifest within shared testpaths. Check
   explicit roots, globs, early conftests, an import-time exception and
   a collectible sentinel. Repeat with a locked project explicitly
   selecting a broken sibling. No unresolved module can run in another
   environment or hide an independent failure. Retain valid projects.
   Prepend a malformed worker and check the other slot's result.
   Delete a skipped or failed child after receipt validation and
   before projection. Retain the verified subtest counts and case
   findings alongside the journal gap. Parent completion alone
   cannot supply a pass.
2. Keep the [one-build controls](../../tests/test_ci.py). A damaged
   payload blocks later use even with a prior matching observation.
   No worker can repair a failed build. Continue independent tests.
   Also remove the launch host with intact payloads. Compare with
   losing a launched supervisor's answer: only a definitely unstarted
   process permits a diagnostic run.
3. For shared and isolated environments check all selected phases,
   subtests and native process exits. Vary one configuration report's
   worker without changing its logical suite. Compare the actual CLI,
   assignments, selection, outcomes, elapsed intervals and job records.
   No overlap, pass or speedup follows merely from a successful launch.
4. Compare the [hint histories](../../verification/README.md#worker-handoff)
   with [actual callbacks](../../tests/test_worker_hints.py). Check the
   first write against the journal and digest, then reorder, repeat,
   lose or truncate output. Keep failed phases and children unchanged.
   Compare normal capture with [uncaptured and installed execution](../../../scopes/eng/tests/test_execution.py).
   Even a final hint beside a clean exit must not hide a missing finish.

## PLATFORM-006

Refines [PLATFORM-006](../03-requirements/engineering-platform.md#platform-006) via [close](../../scripts/node_execution.py): compare each selected runtime and member command with the corresponding native and supervisor records before accepting the job.
TLA+: [Close](../../specs/NodeDelivery.tla) → [ExactDelivery](../../verification/NodeDeliveryOracle.cfg)

- [Compare deliveries](../../tests/test_node_delivery.py) on the local
  and full job paths. Drop a receipt or the native exit, submit one
  twice, replace the subject, change the sealed bytes or remove
  selection. Reject an extra, stale or incomplete answer even if all
  reported tests passed. No post-launch retry. Insert failing Vitest
  output before reservation. Contrast refusal with a current failure
  whose reply is lost; keep only the latter case and its diagnostic.
- Preserve the [workspace cases](../../tests/test_node.py): unselected
  files, duplicates, dynamic collection, compiler input and opt-in
  checks, independent steps and versions, and changed clone contents.
  Fail a command and corrupt evidence independently. Identify both
  findings, continue later checks and retain all applicable exits.
  Substitute the project package manager before installation.
  A failed list is not a test exit. Inject a failing file from a
  different clone, replace output after closure and corrupt another
  title: retain only independently attributable case evidence.
  Retain a unique failed case even when two other IDs collide during
  discovery or a sibling name cannot be encoded. Keep unsuccessful
  runtime probes separate from scripts. Damage the response envelope
  without changing a failed receipt; require both the exit and the gap.
  Duplicate an outer field with a conflicting output digest. Preserve
  that exclusion, but never use a repeated execution key as evidence.
  Contrast an actual direct delivery with a file mentioned only after
  a successful command and `||`. Compare exact leaf titles with and
  without a literal nesting separator. Keep a failed local file's
  diagnostic when its case separator would be ambiguous.
- Exercise a real frozen workspace with multiple runtimes and members.
  Compare exact cases and outcomes, compiler inputs and delivery
  witnesses. The template alone needs no Node installation.

## PLATFORM-007

Refines [PLATFORM-007](../03-requirements/engineering-platform.md#platform-007) via [describe](../../scripts/node_diagnostics.py): project only bounded, attributable failure details from Vitest into the job record.
Predicate: for a given failed identity and native message list the [projection](../05-design/node.md#diagnostic-projection) returns a bounded normalized summary or explicit reason for omission, never raw logs. It depends only on these values and the declared path, not process timing. Compare content and bounds after cleanup.

[Exercise](../../tests/test_node_delivery.py) a file-only failure, an
assertion failure, missing messages, private-looking values, terminal
controls, long messages, repeated outcomes and excess detail. Compare
the exact affected file, case and location. A failed file still needs
an explicit detail state when the assertion list is malformed. A sibling runtime passing
the same test must not inherit a diagnostic. Check that names and
failures survive even when the text is unavailable.

## PLATFORM-008

Refines [PLATFORM-008](../03-requirements/engineering-platform.md#platform-008) via [close](../../scripts/dotnet_execution.py): compare restore, each inner target, discovery, supervision and the [projected cases](../../scripts/trx.py) without accepting results from a sibling or retry.
TLA+: [Close](../../specs/DotnetDelivery.tla) → [ExactDelivery](../../verification/DotnetDeliveryOracle.cfg)

- [Replay](../../tests/test_dotnet_delivery.py) two frameworks with
  the same case names plus a build-only helper. Fail a prerequisite,
  test or helper, or lose a response. Preserve earlier findings, do
  not invent a test exit and still attempt later independent work.
- Substitute discovery or execution alone. Change a report after
  closure. Associate a row with the wrong test definition, keep only
  a partial summary or erase a receipt. Passing rows and exits cannot
  repair the gap. Keep any independently attributable failure. Repeat
  with duplicate envelope status: keep a unique failed receipt and
  exclude any TRX that contradicts its digest. Place a matching failed
  TRX before supervisor reservation. Refusal cannot supply that failure;
  a lost reply after a real failure must still preserve it.
- In both supported runners, put a second failed result inside an
  apparently passing one **before** sealing the report. Keep both
  successful process exits, the attributable failure and a coverage
  gap. A nested pass cannot supply a missing case. Contrast an ordinary
  repeated identical row and a valid flat report. Reuse both IDs in a
  nested run with a foreign assembly: do not attribute its failure to
  this target. An unbound child cannot erase a failed direct summary.
  Keep independent targets running.
- Preserve the [CI controls](ci.md#ci-001), including the real
  same-named suites, [metadata failures](../../tests/test_native_locations.py),
  duplicate identities and the compiled-file comparison. Exercise
  the uncommitted working tree with a failing edit and an untracked
  omitted C# source. Compare the public callers, real locked suites
  and the [supervisor](../../../scopes/eng/docs/06-acceptance/dotnet.md#eng-012).

## PLATFORM-009

Refines [PLATFORM-009](../03-requirements/engineering-platform.md#platform-009) via [publish](../../scripts/assessment.py): bind the selected supervisor, adjudicated snapshot and live request to one exclusive delivery, with no alternate success.
TLA+: [Use](../../specs/AssessmentHandoff.tla) → [ExactUse](../../verification/HandoffOracle.cfg)

[Exercise the caller](../../tests/test_assessment_handoff.py) with a
valid verdict, a complete failure, unknown scope and concurrent
failure and incompleteness. Lose or damage the reply, change the
order, snapshot, exit or tool, start a new attempt or change the
candidate or history before use. Check each adverse condition
independently. Drop a check summary from both copies of the answer
without changing the overall findings. Reject the delivery even when
the two copies agree. Do not resend an order or rebuild. Preserve independent
failure findings even without an admissible answer. A failed or
changed publication cannot deliver a pass.

Compare real full jobs and [assessor controls](../../../scopes/eng/docs/06-acceptance/assessment.md#eng-013).
Lose a confirmed commit before dispatch. Drop a selected case and
all its phase outcomes together. Require rejection despite agreement
between the lists left behind. Keep existing routes, manual work,
inputs, process evidence and the original standalone checks.

## PLATFORM-010

Refines [PLATFORM-010](../03-requirements/engineering-platform.md#platform-010) via [assignment](../../tests/ci_pytest.py): take the physical slot from the actual collected test and reviewed enrollment, never from the expected duration or a previous result.
Predicate: for fixed native collection facts and [approval](../05-design/pytest.md#model-enrollment), only an eligible independent family may overlap regular work; a separately approved subset runs alongside ordered models instead. This is a per-item classification, invariant under collection order. The [execution model](../../../scopes/eng/docs/06-acceptance/pytest.md#eng-014) checks temporal behavior separately.

Use [native collection](../../tests/test_model_assignment.py) to
distinguish an exact family from its siblings, unmatched files, ordinary
tests, indirect parameters, replacement temporary-path fixtures and a
transitive CLI consumer. Compare the unfiltered selection with both
physical partitions and the original phase identities. Fail an enrolled
case and retain its failure and repeated configuration links while
the ordered consumer runs. Keep the [handoff controls](#platform-005).
[Move an eligible family](../../tests/test_model_assignment.py) to the
second wave. Check both grants, actual peer tickets, repeated uses and
a failed call even without the supervisor. Compare [both sides of the
join](../../../scopes/eng/docs/06-acceptance/pytest.md#eng-017). A late
start time before **either** first completion invalidates the delivery.
Compare measured worker intervals, the full matrix and artifacts on
the same resources before claiming a saving.

## PLATFORM-011

Refines [PLATFORM-011](../03-requirements/engineering-platform.md#platform-011) via [StopAsync](../../../scopes/eng/src/AgentHook.cs): the [host events](../../../scopes/agent-completion/src/agent-completion/.apm/hooks/feedback.json) supply the session and continuation facts; reserve a bounded reminder for changed or uncertain work, not another CI verdict.
TLA+: [Respond](../../specs/StopFeedback.tla) → [ExactFeedback](../../verification/FeedbackOracle.cfg)

Replay [session histories](../../tests/test_agent_feedback.py) including
pre-existing work, same-path content or executable-bit edits, staging, new commits, duplicate
delivery, missing or foreign anchors and a resume. A green result with
no independent review reference still needs attention. Exercise host
specific responses and suppression on continuation, cancellation and
unsupported inputs. Mix cancellation or subagent indicators with a first stop; request no turn and create no state. Do not send event text or filenames back as prompts.

Follow the [consumer procedure](../../verification/README.md#agent-completion)
on the [frozen deployment](../../../scopes/agent-completion/docs/06-acceptance/deployment.md#stop-001).
Inspect timing, actual follow-up requests and the final response, not
only exit codes. Break launch and retain the fast paths. Check the
[status contrasts](../../../scopes/eng/docs/06-acceptance/completion.md#eng-015)
with current reports from the full matrix. Confirm all earlier checks,
manual obligations and independent review duties survive.

## PLATFORM-012

Refines [PLATFORM-012](../03-requirements/engineering-platform.md#platform-012) via [run_tlc](../../tests/tlc.py): the owner supplies the configuration, never the temporary input directory or a participant. The [finite cases](../../tests/test_ownership.py) distinguish exhaustive checks from expected violations.
Predicate: for a fixed checkout, request and native result, match the launch directory, names, module search path and configuration use. Other calls cannot change this relation. [CI-002](ci.md#ci-002) covers the attempt and [worker closure](../05-design/pytest.md#closure) separately.

Exercise the [real checker](../../tests/test_tlc_inputs.py). A passing
copy of a failing configuration beside an absolute model must not stand
in for the original. Require the original violation with the local name;
a bad configuration, ambiguous wrapper or resolution failure supplies no
use. Confirm that repeated checks retain separate observations.
In `test_trace_before_evaluation_error`, let `PrintT` emit the initial
state before `CHOOSE` fails on an empty set. Require the row and the
evaluation error (exit 75), but no configuration link.

Change only the final observation of a replay. Distinguish the named
invariant witness from an exhausted search, a different violation and
a deadlock. Check a temporal counterexample with four TLC workers.
Keep [participant lookup and output traces](../../tests/test_ownership.py)
and compare the full selection and configuration links on acceptance.

Check the [actual JVM arguments](../../tests/test_tlc_inputs.py) for
ordinary runs, faults, trace output and replay. Require exactly one
positive factor of two before the classpath with one TLC worker,
and no scaling with two through four workers. Keep the heap, compiler
tiers, inputs and timeout unchanged. Compare CPU and elapsed cost
separately from the native verdicts and observed configurations.

A case that requires liveness must check the final scan on its own
result. Supply the expected branch count to [expect_states](../../tests/tlc.py)
or check the corresponding start, total and finish before success
directly. An action property alone does not require such a scan.
Keep the same state count but remove the finish, move it past success
or substitute a partial check; none can qualify.

For each case in `PARALLEL_SEARCHES`, compare one and four
[TLC workers](../05-design/pytest.md#tlc-inputs) on the same inputs.
Require the same number of distinct states and an empty queue.
For the [CI](../../verification/CheckCIProtocol.cfg) and
[command](../../../scopes/eng/verification/CheckProtocol.cfg) protocols,
require a completed temporal check over the full state space, as for
[local queries](../../../scopes/eng/verification/CheckLocal.cfg) and
[input changes](../../verification/CheckInputProtocol.cfg). Remove only
`Completion` in a disposable copy: the counts still match but the case
must fail. In `test_tlc`, keep the deliberate stalls and other faults
single-threaded.

## PLATFORM-013

Refines [PLATFORM-013](../03-requirements/engineering-platform.md#platform-013) via [collect_suites](../../scripts/ci.py): claim the native work once, join the [shared exchange](../../scripts/pytest_execution.py) before isolated work and retain each producer's evidence before binding.
TLA+: [Join](../../specs/NativeWindow.tla) → [ExactWindow](../../verification/WindowOracle.cfg)

Check temporal completion and replay the [stage histories](../../tests/test_native_window.py).
Distinguish failed collection, missing tools, failed child and thread
starts, and a reply lost after execution. Reject a second dispatch,
joining before drain, starting isolation early or dropping pending work.
Exercise both completion orders and transfers larger than a pipe.
Without a root workspace, check synchronous execution with and without
a loose Node test. The scheduler must not decide Node coverage.
After an unavailable shared launch, check both a missing lock and an
actual locked isolated session. Require the latter to finish before
pending native work starts. Neither project receives the callback.

Gate a real shared case on .NET, Node and Ruby through the public CI
command. On Linux, bound the wait for entry into each stage. Hold the
case until that adapter returns without treating the time to build as
a deadlock. Reject closing after Node. Keep the case failure with missing
native coverage and the native failure with missing shared delivery.
Check a failed Ruby example beside a lost shared reply and distinguish
an unavailable gem inventory from an empty one. Compare sealed
observations and the [final assessment](../05-design/assessment.md)
separately.

For the [full job](../05-design/ci.md#native-overlap), compare original
and new case identities, worker assignments, configuration links,
commands, exits and retained artifacts. Measure elapsed time, actual
overlap, CPU and memory on matched resources. Separate new tests from
a schedule-only comparison. Local timing cannot establish the hosted
budget.

## PLATFORM-014

Refines [PLATFORM-014](../03-requirements/engineering-platform.md#platform-014) via [verify](../../scripts/ruby.py): bind the listing before the [RSpec launch](../../../scopes/eng/src/RubyExecution.cs), then reconcile the native files, linked witnesses, attendance, outcomes and exits at [assessment](../../../scopes/eng/src/RubyEvidence.cs).
TLA+: [Seal](../../specs/PlanHandoff.tla) → [ExactCoverage](../../verification/PlanOracle.cfg)

[Exercise the handoff](../../tests/test_ruby.py) with no Ruby work, a
loose spec, an omitted style target, a failed install, a reused slot,
an ignored output left behind, and an installed consumer removed while
a sibling still passes. Require a gap for changed descriptions and
missing, duplicate or late identities. Preserve a failed example
beside a malformed or duplicate summary field. Plant an old marker
and failing report before sending: no handoff. Repeat between the
caller's check and reservation: the supervisor must refuse. Neither
may supply a test result, even if the refusal reply is lost and
the stale marker remains. A different
Ruby or malformed listing must not start the suite. Reject a stale
ticket and a changed witness name even in the individual bindings.
Compare [actual execution and dry-run](../../../scopes/eng/docs/06-acceptance/ruby.md#eng-016).
When adopting a gem, check a real bundle, a filtered subset that still
covers every file, and the built and installed package against that
owner's independent acceptance routes.
