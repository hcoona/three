# CI evidence acceptance

Use a PR with two commits A and B. The proposed head is B and the
candidate under test is a temporary merge M. Start each case with
passing results for the [full baseline](../03-requirements/ci.md#ci-001).
Record which results the reviewer can use and which are missing.
The [model checks](../../verification/README.md#ci-evidence) assume
that the reported observations are accurate.

## CI-001

Refines [CI-001](../03-requirements/ci.md#ci-001) via [pytest_plan](../../scripts/ci.py): Git inputs establish required modules before pytest reports are available.

TLA+: [Required](../../specs/CIEvidence.tla) → [FullScope](../../verification/CheckCIEvidence.cfg)

| Variation | Expected observation |
| --- | --- |
| Select or change an ecosystem toolchain | Compare the [defaults](../01-governance/repository-checks.md#ecosystem-defaults) with the actual selection. The reviewer checks that a shared fault is caught in each role and that a role-specific fault is caught only where intended. Identify deviations and untested cases. |
| Add a failing C# file beside a test project but outside its compile inputs | Name the omitted file. Include it in a test target and observe the failure. A linked file compiled for only one intended framework is not an omission. |
| Add a configuration in another owner's verification directory, with the same basename as one already checked | Report the unused path. A generated oracle or another owner's run cannot satisfy it. |
| Change a declared entry point while leaving source-level unit tests green | The owner's consumer check fails on the actual built or installed product. Repeat with the entry restored. |
| Remove the acceptance index or break a contract's criterion link in a nested member | The shared file check reports the owner and the missing mapping. A parent index cannot replace it. |
| A has a malformed subject, B has a valid one and the files pass | Identify A's failed message check. Repeat with a valid prefix and an incorrect APA title. |
| Fail the commit read before the message hook or the Git inventory before planning | Retain the prerequisite failure and check gap. Do not record an exit for a process that never started. |
| Check only B and the temporary merge message | A still lacks a result. The merge message cannot take its place. |
| Reorder or repeat the same reports | Preserve the verdict and the identity of each missing check. Count only distinct items actually reported, not missing ones. |
| Establish that no commits need message checks, then make the history unavailable | Only the known empty set can satisfy message coverage without reports. The file and test checks still apply in both cases. |
| Truncate just the head history with the full base available, then truncate the base too | Both leave message coverage open. Only the first can establish that visible head-only commits are new. Keep any failures from those messages. |
| Build [two test projects](../../tests/test_ci.py) with identical assembly names and case IDs, and a helper | Run both suites independently. Fail just one and identify that project and case. Building the helper supplies no additional test results. |
| Give a suite multiple target frameworks and no test flag in the outer build | Run each inner test target. A pass on one framework cannot supply the other's cases or exit. |
| In one .NET assembly compile two source files but declare the right method in the wrong one | Keep all execution results. [Bind the method](../../tests/test_native_locations.py) to its reported source only. A missing, ambiguous or inconsistent native location cannot supply a C# witness. |
| Repeat a file or method field in an MTP discovery response, ending with the claimed source or method | Keep results and exit for the unambiguous UID, but no binding from ambiguous metadata. A repeated UID field cannot identify a case. |
| Give one MSTest method several [custom data row names](../../tests/test_ci.py) and a different method the expected title | Bind every selected and observed UID at the exact compiled file and reported method, including a failure. A missing or misleading title cannot drop or redirect a UID. |
| Keep a selected VSTest row but change its reported fully qualified method | Reject that discovery association. The row-name rule belongs to VSTest, not MTP. |
| Report a Boolean count for a single VSTest case | Require an integer count and protocol version, even with matching names and locations. |
| Split one xUnit theory across two [discovery batches](../../tests/test_native_locations.py), with and without a source witness | Select every distinct argument row even though its method appears twice. Keep the same method file but place all rows in one batch, lose a row or omit completion: no qualifying selection. A missing or repeated `CodeFilePath` in a row blocks binding, not execution. Keep a failing row alongside the source gap. A duplicate selection or envelope field cannot justify a repeated method. |
| Give two xUnit inputs the same truncated display name | Report an ambiguous selection and identify the affected method. A method that expands only during execution leaves a gap even if every reported row passed. |
| List one xUnit theory with two argument rows, then omit the second result | Identify the missing row, not just its method. Treat an [ambiguous or partial listing](../../tests/test_ci.py) as incomplete. |
| Give a TRX result the right name but a different ID, then reverse the mismatch | Use only the [identity for the selected runner](../../tests/test_ci.py); the other field cannot fill a gap. |
| Configure two Node versions and leave an input modified by a package hook on the first | Flag that attempt, and run the second from an independent copy of the requested revision. Do not modify the caller's files. |
| Register two Vitest cases through a helper | [Collect dynamically](../../tests/README.md#nodejs-workspaces) and compare each file and case with its report. Remove one test file from the configuration or lose a pnpm member; the missing path must remain visible. |
| Fail a type check and pass a partial Vitest run | Keep the [failure and the selection gap](../../tests/test_node.py). Running the first case twice cannot cover the second. |
| Omit the native suite while the packaged CLI tests pass | Report the missing suite even if all reported tests passed. |
| Run just the ordinary CI model with passing results | The other required TLC cases remain uncovered. Verify against the candidate's full selection. |
| Select zero tests for a required suite and supply a successful exit | Report the coverage gap. Repeat with a known empty commit range and a full suite to check the distinction. |
| Split a suite into two parts. Run the first part twice and lose the second | Report the omitted cases even if the total count matches. With both parts present the order and repeated report have no effect. |
| Remove an expected counterexample and change both its criterion and checker in the same PR | Run the candidate's suite. [Independent review](../02-architecture/adr/0012-review-verification-changes-independently.md) names the old guarantee, the failure now missed and any equivalent replacement. A green result cannot close that review. Do not require a checker of the checker. |

## CI-002

Refines [CI-002](../03-requirements/ci.md#ci-002) via [save](../../scripts/ci.py): record the fixed request with a fresh report; consumers must still compare the live attempt.

TLA+: [Subject](../../specs/CIEvidence.tla) → [CurrentEvidence](../../verification/CheckCIEvidence.cfg)

| Variation | Expected observation |
| --- | --- |
| Run a passing and a failing candidate with fresh report paths | After scratch cleanup each file must identify its own request, selected IDs, reported statuses and exits. Reusing either path must fail without changing the prior bytes. |
| Separate the regular and model suites | Prepare the [direct CLI](../../../scopes/eng/docs/04-contracts/execution.md#building-on-demand) once. Both workers must name the same absolute entry in the log and retain the same relative payload digests as the selection. |
| Start with a usable developer cache | Observe a fresh direct build for this job, not an existing executable copied into a new directory. |
| Delete a runtime dependency after a successful build | Keep exit zero for `eng build` alongside a selection gap and no worker authorization. Independent checks still run. Compare the [build observations](../../../scopes/eng/verification/README.md#one-job-build). |
| Make the build vary by the model trace setting | The ordinary and model workers must not get different rules. Compare the outcome on a shared input; a pass on a separately built tool is insufficient. |
| Fail selection or change bytes after selection | Report a gap even if every independent test passes. Do not install, rebuild or substitute another CLI to fill it. |
| Change only the CLI assembly, then remove the temporary build directory | Keep each worker's relative payload digests in the report. A missing entry assembly digest leaves a gap. A matching package version is not equivalent to matching bytes. |
| Move a test out of the suite and change a check | The review hints include the deleted path and the changed automation, not a decision that the change is acceptable. |
| Supply passing tests for B while M is requested, even with equal file trees | The results for B cannot establish a pass for M. |
| Advance the target, creating a different merge candidate | Run the checks for the new candidate. A [matching tool](../../../scopes/eng/docs/03-requirements/first-version.md#eng-004) can still be used. |
| Change the effective model checker at the same revision, keeping other inputs fixed | Repeat the model checks. The independent message results still apply. |
| Lose the identity of a tool input or the reference to a result | Report the affected gap even if the remaining metadata agrees. |
| Start a retry of a failing suite. Deliver the earlier failure after the retry passes | The retry determines the outcome. Reverse the two outcomes and require failure. While the retry is pending neither old result suffices. |
| Two runs each label the model suite as attempt 1. Only the old run covered the last part | The new run still lacks that part. Keep the independent file check if it was never retried and its inputs still match. |
| Start a retry, change the candidate or add a newly identified commit after assessment and just before [use](../02-architecture/ci.md#from-observations-to-a-verdict) | Reassess against the live request. Expect a gap for the retried suite, all checks on the new revision or the additional message respectively, until matching evidence arrives. |

## CI-003

Refines [CI-003](../03-requirements/ci.md#ci-003) via [coverage](../../scripts/ci.py): the set of outcomes for each selected item determines failures and gaps independently; the process exit is checked separately.

TLA+: [Summary](../../specs/CIProtocol.tla) → [ExactResult](../../verification/CheckCIProtocol.cfg)

| Variation | Expected observation |
| --- | --- |
| Every required result passes, including the expected counterexamples | Automated verification passes. Review and any additional Windows checks retain their own status. |
| [One subtest passes and another fails](../../tests/test_ci.py), then repeat with a skipped sibling or a missing parent | The complete mixed run fails without a gap. Each incomplete variation preserves the failure and adds a gap. Passing children cannot supply the parent phase. |
| A required test is skipped, cancelled or inconclusive | Report its gap in each case. A successful surrounding process cannot fill it. |
| Give an owner a locked pytest project under `tests/` and remove the lock | Mark the isolated selection incomplete. A [duplicate collection by the root](../../tests/test_ci.py) cannot supply the missing scoped results. |
| Break an isolated manifest beside a failed shared test and another locked project | Identify the unresolved manifest, retain the shared failure and finish the other project. |
| Add a member test and a group test without updating pytest configuration | [Identify both missing modules](../../tests/test_ci.py) even if all configured roots pass. Include both suites and check that both gaps close. |
| Misspell one configured test root while another supplies passing repository and model tests | Report the missing root. Neither suite can compensate. |
| Filter out every test during discovery | Record the failed selection and preserve the known omitted IDs. |
| Skip a module during pytest collection or filter out a case during full discovery | Identify the [missing module or case](../../tests/test_ci.py) even when both remaining suites pass. Splitting the discovered cases by marker for execution leaves no gap. |
| Report all expected cases and exits plus one additional case for the same attempt | Flag a selection gap. If the extra case failed, retain the failure too. A duplicate pass for a selected case adds no gap. |
| Split a suite across two processes and report every passing case and only the first exit | Report the missing second exit. Supply it with a failure and expect a failure without a gap. Repeat with two successful exits. |
| Deliver every passing case before the runner exits | Wait for completion. A missing exit leaves a gap when collection ends. A failed exit establishes a failure. |
| A suite fails and another never reports | Show both the failure and the missing result. |
| One case fails while its sibling passes, then remove the sibling's result | The complete run has a failure only. The partial run has both a failure and a gap. |
| The same attempt reports both success and failure | Preserve the failure and flag the conflict. Delivery order cannot resolve it. |
| Keep the pass but lose the reference to the conflicting failure | Report a gap. The failure can no longer be verified. |
| A faulty model passes or violates a different invariant | The counterexample test fails. A successful ordinary model check cannot compensate. |

## GitHub integration

Use the [single-job design](../05-design/ci.md) on a disposable PR.
These cases require observations on the host in addition to local tests.

1. Start with A and B. Confirm the log identifies both commits, the
   event's merge revision and the run attempt. Make A invalid. Check
   that B and all independent suites still run and the job fails.
2. Rerun the job. Confirm the run ID stays fixed, the attempt changes
   and all checks start again. Cancel during a suite. Check that the
   previous attempt cannot establish a current pass.
3. Advance the base without updating B. Compare the old run and a rerun
   with the current merge. Trigger a new PR event and verify the new
   run uses the current parents and merge. A missing run leaves a gap.
4. Download the attempt-specific artifact on a passing run and on a
   completed failure. Check the IDs and outcomes against the run log.
   A cancelled job must not be accepted on the strength of a partial file.
5. Repeat with an unprivileged fork. Verify the job uses the merge
   revision, read-only permissions and no retained checkout credential.
