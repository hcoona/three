# Repository verification

This directory maps requirements to model configurations, counterexamples
and reproducible checks. See [repository tests](../tests/README.md) for
the pytest suites and shared fixtures.

## Run from the repository root

```sh
mise install --locked python uv java github:tlaplus/tlaplus
mise exec -- uv run --locked pytest -m tlc
```

The [shared TLC tests](../tests/test_ownership.py), [joint reload suite](../tests/test_reload.py)
and [owner-local guidance oracle](../../scopes/eng/verification/README.md#guidance-oracle)
record the expected state count or violation for each configuration.
Ordinary runs must exhaust the state space. Faulty variants must violate the specified invariant, action
property or temporal property. The [command protocol](../../scopes/eng/verification/README.md#command-protocol)
checks both the result and eventual completion.

`test_model_inventory` in the non-TLC suite checks that the two verification
directories have one inventory entry per `.cfg` and a normal configuration for
each `Check*.tla`. The [full command](../docs/05-design/ci.md#case-evidence)
also checks actual configuration use by the running tests.
Removing a configuration and its test together can still
reduce coverage. Review the [full change](../docs/01-governance/repository-checks.md#reviewing-changes-to-checks).

The pytest runner gives each JVM its own temporary directory. In
[TLA+ Tools 1.7.4](https://github.com/tlaplus/tlaplus/blob/v1.7.4/tlatools/org.lamport.tlatools/src/util/SimpleFilenameToStream.java#L223-L224),
standard modules such as `Sequences.tla` can be [deleted by another process](https://github.com/tlaplus/tlaplus/issues/378)
even with a separate state directory. For parallel manual runs, set
`-Djava.io.tmpdir` to a different existing directory for each JVM.

## Configuration reload

[RELOAD-001](../docs/06-acceptance/reload.md#reload-001) checks a shared
service view against two [component models](../docs/05-design/reload.md#refinement).
The suite runs the system, the composed protocol, two order faults and
a bounded replay against packaged implementations. Run the full suite
for those cases; local contracts alone cannot identify both faults.

## CI evidence

Run `mise exec -- uv run --locked pytest -m tlc -k CheckCIEvidence`.
[CIEvidence](../specs/CIEvidence.tla) evaluates a set of observations
against one request. Repeated delivery and arrival order have no effect
on a set. A retry changes which attempt the request identifies for one
check. It can leave a gap while an older pass is still visible.

| Requirement | Property | Deliberate errors |
| --- | --- | --- |
| [CI-001](../docs/03-requirements/ci.md#ci-001) | `FullScope` expects the four suite or file checks and a separate check for each incoming message. `CurrentEvidence` distinguishes partial results. | [OmitMessages](OmitMessages.cfg) runs only the fixed checks. [TrustSubset](TrustSubset.cfg) accepts a partial suite as complete. |
| [CI-002](../docs/03-requirements/ci.md#ci-002) | `CurrentEvidence` compares the outcomes for one check with the expected observations in that case. | [UseHead](UseHead.cfg) accepts a different revision. [IgnoreCheck](IgnoreCheck.cfg) substitutes another check. [IgnoreInputs](IgnoreInputs.cfg) and [ReuseAttempt](ReuseAttempt.cfg) count stale reports. [UseUnknown](UseUnknown.cfg) matches two unknown inputs. [TrustSummary](TrustSummary.cfg) accepts a result with no reference. |
| [CI-003](../docs/03-requirements/ci.md#ci-003) | `Verdict` checks success, scope completeness and the exact sets of failures and gaps. | [AcceptPartial](AcceptPartial.cfg) trusts incomplete history. [SkipIsPass](SkipIsPass.cfg) clears a skipped check. [HideConflict](HideConflict.cfg) hides a gap when an attempt reports both pass and failure. |

[CheckCIEvidence](CheckCIEvidence.tla) combines report cases and a second
check's outcome across complete, partial, empty and unavailable histories.
A known empty range needs no message checks. Unavailable history still
leaves a gap even with the same reported checks.

The model takes history and suite completeness, input identity and the
current attempt as given. The [protocol](#ci-protocol) checks how to
derive suite completeness from individual observations.

## CI protocol

Run `mise exec -- uv run --locked pytest -m tlc -k CheckCIProtocol`.
[CIProtocol](../specs/CIProtocol.tla) collects the observations available
by the end of an attempt. [CheckCIProtocol](CheckCIProtocol.tla) varies a
model suite with two cases and one or two process exits. The other checks
each have one record covering their work and exit. The expected failures
and gaps are specified by scenario, independently of collection and
the [coverage comparison](../docs/04-contracts/ci.md#coverage).

| Property | Observation | Deliberate errors |
| --- | --- | --- |
| `WaitForReports` | Assessment waits for all observations that arrive before closure. | [CIIgnorePending](CIIgnorePending.cfg) can assess before receiving them. |
| `ExactResult` | The verdict agrees with [`Assess`](../specs/CIEvidence.tla) on the expected facts for the current request. | [CICountResults](CICountResults.cfg) lets a duplicate replace a missing case. [CIIgnoreExit](CIIgnoreExit.cfg) accepts missing completion. [CIAcceptAnyExit](CIAcceptAnyExit.cfg) counts one of two exits. [CIIgnoreUnexpected](CIIgnoreUnexpected.cfg) discards the gap for an extra case. [CIAllowEmpty](CIAllowEmpty.cfg) accepts an exit alone. [CISameNumber](CISameNumber.cfg) combines the first attempts of two runs. |
| `Refines` | A caller observes a change of request and one assessment at [use](../docs/02-architecture/ci.md#from-observations-to-a-verdict). Collection and preparation are internal. | [CIUseStale](CIUseStale.cfg) uses a prepared verdict after the request changes. |
| `Completion` | Under weak fairness the caller eventually gets a verdict, including on incomplete evidence. | [CIStall](CIStall.cfg) stops after preparation. |

In the [ordinary configuration](CheckCIProtocol.cfg), reports can arrive
in any order. The request can change once, even after preparation. The
model assumes finite delivery, a known end to collection and a current
request at use. It cannot establish those conditions for a host,
identify missing Git history or prove a test ran. Exercise the
[acceptance cases](../docs/06-acceptance/ci.md) when integrating CI.

## Verification planning

[PlanHandoff](../specs/PlanHandoff.tla) seals expectations before
dispatch, independently of the reports. [PlanOracle](PlanOracle.tla)
varies a missing unit among seven kinds, failure with and without a
missing target, and stale subject fields. [Replay](../tests/test_selection.py)
the 14 final observations from the 1,436 reachable states. Compare
`ExactCoverage`, `NoEarlyWork` and completion under weak fairness.
[Starting early](StartBeforeSeal.cfg), [counting only dispatched work](CountDispatch.cfg),
[ignoring extra exits](IgnoreExtraExit.cfg) and [accepting stale selection](UseStalePlan.cfg) must fail.
Inputs are small abstract sets. The model assumes sound discovery;
check the [native selections](../docs/05-design/planning.md) separately.
The [impact model](../../scopes/eng/verification/README.md#impact-and-planning)
checks that no explanation narrows that work.

## Trace evidence

[TraceEvidence](../specs/TraceEvidence.tla) models admission to a full
attempt after [job selection](../../scopes/eng/verification/README.md#one-job-build).
The [oracle](TraceEvidenceOracle.tla) varies fourteen declaration, owner and suite observations
and six exit/status pairs. [Replay](../tests/test_trace_evidence.py)
all 84 decisions against the report consumer. Only the two permutations
of the complete successful trace qualify. Omitting a [review](OnlyTests.cfg),
[deduplicating](SameSet.cfg) before counting, [ignoring the exit](TrustDocument.cfg)
[trusting a substituted owner](AnyKnownOwner.cfg) or
[ignoring the suite](TrustWitnessOwner.cfg) violates `ExactEvidence`.
For the automated declaration, `Witness` compares the supplied direct
suite, eligible set and file prefix. It does not discover directories.
The model assumes the expected set is known.
It does not infer obligations from the candidate's output or establish
that any test ran. Exercise [PLATFORM-003](../docs/06-acceptance/engineering-platform.md#platform-003)
on an actual checkout too.

## Checkout bootstrap

Run `mise exec -- uv run --locked pytest repo/tests/test_bootstrap.py`.
[PLATFORM-002](../docs/03-requirements/engineering-platform.md#platform-002)
uses [CheckoutExecution](../../scopes/eng/specs/CheckoutExecution.tla)
from the reader's scope. [BootstrapOracle](BootstrapOracle.tla) checks
the initial empty set and 32 transitions for four sets of saved builds.
`ExactLaunch` distinguishes [unnecessary builds](AlwaysCompile.cfg),
[damaged hits](TrustCacheEntry.cfg), [early publication](PublishFailedBuild.cfg)
and [search-path fallback](TryPath.cfg).

The [tests](../tests/test_bootstrap.py) replay the fresh TLC rows through
the selector with controlled SDK exits and files. Separately, a real
mise task, linked checkout and installed CLI exercise the build inputs
and process boundary. Observe subprocess starts, compare output with
the job's direct CLI and require a different answer after editing only a
reader rule. Neither the finite replay nor the native examples establish
[arbitrary input discovery](../docs/05-design/bootstrap.md#reuse-profile).

## Physical scope layout

[LAYOUT-001](../docs/06-acceptance/layout.md#layout-001) compares
[100 inputs](LayoutOracle.tla) against the real CLI. The model treats
host entries and repository files as explicit observations. Require
`ExactLayout` to fail on [trusting registration alone](TrustMappedPaths.cfg),
[skipping file placement](SkipLooseFiles.cfg),
[dropping ignored claims](SkipRegistered.cfg) and
[matching only one spelling](LiteralSlotOnly.cfg). It does not model
arbitrary native tool discovery, filesystem aliases or every host file.

## Original input protection

Run `mise exec -- uv run --locked pytest -m tlc -k "CheckOriginalInputs or CheckInputMoves"`
for the [input model](../specs/OriginalInputs.tla) and its counterexamples.

| Requirement | Property | Faulty alternatives |
| --- | --- | --- |
| [INPUT-001](../docs/03-requirements/original-inputs.md#input-001) | `AgentBoundary` permits reading, proposing elsewhere and submitting the human selection. | [AllowWrites](AllowWrites.cfg) permits edits. [CheckFinalOnly](CheckFinalOnly.cfg) misses a temporary replacement. [StageAll](StageAll.cfg) includes the unstaged addition. |
| [INPUT-002](../docs/03-requirements/original-inputs.md#input-002) | `ExactChanges` compares the four sets of paths against the example. | [TrustLength](TrustLength.cfg) mistakes an inserted heading followed by an append for a pure append. |
| [INPUT-003](../docs/03-requirements/original-inputs.md#input-003) | `ReviewOutcome` checks independent review and the specific need for maintainer confirmation in both directions. | [SelfReview](SelfReview.cfg) accepts the author's own review. [SkipEdits](SkipEdits.cfg) and [IgnoreConcerns](IgnoreConcerns.cfg) each omit one reason to require confirmation. |
| [INPUT-004](../docs/03-requirements/original-inputs.md#input-004) | `ReviewOutcome` also checks coverage and the revision pair as evidence changes. | [OnlyBase](OnlyBase.cfg) and [OnlyCandidate](OnlyCandidate.cfg) reuse stale evidence. [TrustClaim](TrustClaim.cfg) accepts evidence supplied by the candidate. |
| [INPUT-005](../docs/03-requirements/original-inputs.md#input-005) | `ExactMove` checks what an agent can move. `ReviewedMove` checks whether the PR meets the review requirements. | [PermitFanIn](PermitFanIn.cfg) and [PermitFanOut](PermitFanOut.cfg) allow ambiguous pairs. [IgnoreBytes](IgnoreBytes.cfg) accepts a rewrite. [IgnoreMapping](IgnoreMapping.cfg) reuses confirmation for a different pairing. |

The [finite examples](CheckOriginalInputs.tla) vary actions, changes and
evidence. Identical content can occur at different revisions. The
[ordinary check](CheckOriginalInputs.cfg) varies review and confirmation
independently across revision pairs, including absent evidence.

The [move cases](CheckInputMoves.tla) try all mappings between two
identical sources and two possible destinations. The [configuration](CheckInputMoves.cfg)
varies local effects separately from review and confirmation at each
endpoint. [AssumeReviewedTarget](AssumeReviewedTarget.cfg) supplies
a missing destination review. [SkipSourceDecision](SkipSourceDecision.cfg)
requires confirmation only at the destination of a move.
Varying only the local effect leaves the review outcome unchanged. A
temporary edit violates the local rule even when the submitted content
is identical. Review covers the submitted paths, content and references.

The model assumes resolved effects and snapshot contents. It cannot
establish which effects a hook observes. It takes the source and
meaning assessment (`supported`), reviewer independence and evidence
authority as inputs. With no input changes or move claims, `Satisfied`
has no input-specific review obligations. The [PR model](#input-protocol)
still requires ordinary review.

Check `AgentBoundary` against [hook behavior](#agent-hooks) and
[submission effects](#temporary-writes). For `ExactChanges`, `ReviewOutcome`
and `ReviewedMove`, follow the [Git comparison](../docs/04-contracts/original-inputs.md#comparison)
and examine the [review evidence](../docs/04-contracts/original-inputs.md#review-evidence).
Use the [acceptance cases](../docs/06-acceptance/original-inputs.md)
to exercise the decisions and the [documentation review examples](../../scopes/review-docs/docs/06-acceptance/review.md#review-docs-001)
to check whether a reviewer catches an edit described as an append or
a citation that changed speakers during a move.

### Agent hooks

Run `mise exec -- uv run --locked pytest repo/tests/test_protect_inputs.py repo/tests/test_apm.py`.
The [event tests](../tests/test_protect_inputs.py) exercise [`check`](../scripts/protect_inputs.py)
with synthetic paths and tool arguments. They check host-specific
decisions, path aliases, mixed patches, directory removals and moves.
For `ExactMove`, `test_preserve_selection_and_reject_overwrite` checks
that `unsafe_rename` rejects an occupied destination and the staged
and unstaged contents survive. A permitted operation still needs a
[comparison of the stored files](../docs/04-contracts/original-inputs.md#move-mapping).

The [installation test](../tests/test_apm.py) checks the deployed
tool filters and commands from the [hook declaration](../../scopes/protect-inputs/src/protect-inputs/.apm/hooks/originals.json)
after a frozen install.

For a client check, use [agent setup](../docs/02-architecture/apm-packages.md#agent-setup)
in a disposable checkout. Use a local model fixture to request edits
to a synthetic original, shell redirection into the collection and
creation of an ordinary file. Inspect the tool results and the files.
The protected writes should receive explicit hook denials while the
ordinary file can be created. A client skipping all writes would fail
this control.

On WSL, Copilot CLI 1.0.128 blocked `edit`, `create` and redirection.
Codex CLI 0.177.4 blocked `apply_patch` and redirection from a nested
working directory. Both created the ordinary file. These probes ran
with the fixture hooks enabled. They do not establish trust on another
checkout. Antigravity coverage here stops at deployment and simulated
events.

### Temporary writes

To reproduce the [read-only boundary](../docs/06-acceptance/original-inputs.md#input-001)
in a disposable clone, use a tracked Markdown fixture outside the original
inputs. Stage one addition, then leave a second unstaged. Observe the
working file from another process during `mise exec -- hk run pre-commit`.
Repeat with the fixture entirely unstaged and only a different file staged.

With [Git stashing](../../hk.pkl) and hk 2.18.0 on WSL, both runs exposed
the index version in the working file during checks. Both restored the
working contents and preserved the index. This behavior can affect a
file outside the commit. Checking only the final diff misses the write.

For a control, record the staged tree with `git write-tree`. Create a
detached worktree at the same base and populate its index and files
from that tree. Run the same checks and attempt a commit there with both
hooks installed. Both cases committed the selected tree. A third case
with trailing whitespace fixed only in the original working file failed
on the staged line and produced no commit.

The original index tree and the fixture's content, inode and modification
time stayed the same in all three controls.

### Submission races

In a disposable clone, prepare a detached commit as above. Stage different
content for the fixture in the original worktree without moving its
branch. Compare the selected tree IDs and try a branch update conditioned
only on the original parent. With Git 2.53.0 on WSL, that update accepted
the earlier commit while the index held the new selection. Retrying with
the obsolete parent failed. A parent check detected branch movement and
missed the index change. The [submission model](../docs/04-contracts/original-inputs.md#submission)
assumes that both remain current at publication. The probe demonstrates
why a parent check alone cannot establish this.

## Input protocol

Run `mise exec -- uv run --locked pytest -m tlc -k CheckInputProtocol`.
The [protocol](../specs/InputProtocol.tla) applies the [input rules](../specs/OriginalInputs.tla)
to local publication and PR review. The [examples](CheckInputProtocol.tla)
list the successful cases independently of the phase transitions.

| Property | What it checks | Deliberate fault |
| --- | --- | --- |
| `SafePreparation` | Refuse a temporary write or a larger selection before running local checks. | [AllowStash](AllowStash.cfg) allows a protected file to be replaced. |
| `ScopedReview` | Each PR needs independent review of its full diff. Only cases needing maintainer judgment request it. | [TrustCandidate](TrustCandidate.cfg) accepts self-review on a PR with no input changes. [IgnoreOmission](IgnoreOmission.cfg) counts an unreviewed path. [SkipCriteria](SkipCriteria.cfg) overlooks edits to the checks. [SkipOrdinary](SkipOrdinary.cfg) accepts a review that misses a source change accompanying an append. |
| `ExactUse` | Publish a positive result exactly when the evidence and live subject permit it. | [TrustPrepared](TrustPrepared.cfg) skips the tree comparison. [IgnoreIndex](IgnoreIndex.cfg) misses staging changes. [IgnoreRound](IgnoreRound.cfg) and [ReuseAnswer](ReuseAnswer.cfg) reuse an older review or confirmation. |
| `Refines` | A caller sees subject changes and one decision. Internal checks leave those observations unchanged. | [SkipRecheck](SkipRecheck.cfg) allows a positive decision after the subject changes. |
| `Completion` | Each attempt eventually returns a decision under weak fairness. | [StallInput](StallInput.cfg) stops making progress. |

The [configuration](CheckInputProtocol.cfg) varies the branch, parent or
index for submissions and the base, candidate, mapping or round for PRs.
The subject can change once before use. The model assumes external operations
eventually return evidence or report its absence. It assumes atomic use
of the current subject and represents missing evidence and violations
as negative answers. Exercise the [real operation](../docs/06-acceptance/original-inputs.md#submission-races)
and [review authority](../docs/06-acceptance/original-inputs.md#input-004)
separately.

The PR examples use a single diff. In `same` an unrelated change has
ordinary independent review. In `noReview` the same change lacks it.
In `withCode` and `missedCode` the same append is reviewed, but only
the first review covers the accompanying source file. Coverage of
ordinary paths is an observation, not a judgment about review quality.
In `hiddenInput` the reviewer misses the changed conversation while
reviewing changes to the criteria. TLC checks the consequences of
those observations. It cannot establish that a reviewer will notice
every weaker rule or that a host enforces review.

## Groups

For [JOINT-001](../docs/06-acceptance/joint-contracts.md#joint-001), run
`mise exec -- uv run --locked pytest scopes/eng/tests/test_eng_cli.py -k joint`.
[JointContractOracle](JointContractOracle.tla) uses the existing membership
operation, then checks contract shape separately from ID resolution.
The [CLI comparison](../../scopes/eng/tests/test_eng_cli.py) requires all 12 rows,
both commands and the exact rejection stage. The two controls must fail
on `ExactDecision`, not on parsing or an unrelated invariant.

The [group model](../specs/GroupOwnership.tla) separates direct membership,
the owner of a requirement and the components exercised by a test. It
assumes that each test project in the example has one governing scope.
Its membership relation includes incomplete declarations for comparison;
[JOINT-001](../docs/03-requirements/joint-contracts.md#joint-001) checks
the nonempty group requirement separately.

| Requirement | Property | Error exposed by the negative case |
| --- | --- | --- |
| [GROUP-001](../docs/03-requirements/groups.md#group-001) | `DirectMembership` checks both lookup directions and flags competing claims. | [AllowTwoGroups](AllowTwoGroups.cfg) silently accepts two direct groups. |
| [GROUP-002](../docs/03-requirements/groups.md#group-002) | `SharedRequirement` links participants to a shared requirement and distinguishes the checks for each guarantee. | [MatchParticipants](MatchParticipants.cfg) assigns the same checks to distinct requirements with identical participants. |
| [GROUP-003](../docs/03-requirements/groups.md#group-003) | `OwnershipAndCoverage` compares tests owned by a scope with tests exercising a component. | [OwnershipAsCoverage](OwnershipAsCoverage.cfg) misses checks of Billing owned by Orders and Checkout. |
| [GROUP-004](../docs/03-requirements/groups.md#group-004) | `NestedScopes` checks local ownership and group membership across nested component boundaries. | [FallBackToParent](FallBackToParent.cfg) attributes an unresolved child's tests to its parent. |

[CheckGroupOwnership](CheckGroupOwnership.tla) varies direct membership
and the presence of each [example test project](../docs/06-acceptance/groups.md#group-003).
The [ordinary configuration](CheckGroupOwnership.cfg) includes invalid claims.

For each unambiguous placement of `Orders`, `NestedScopes` checks a
hypothetical child named `Rules` and, when grouped, a child with the
group's name. It tries each with and without a resolved child declaration.
These are assertions on the same states. They assume the boundaries have
already been identified. The [catalog checks](../../scopes/eng/verification/README.md#catalog-boundaries)
vary the membership claim independently of the parent chain. See the [native tool probes](component-layout.md)
for separate observations about build and package inputs.

The model checks the links to the paid-order requirement. Payment
processing, nested groups, arbitrary nesting depth, path discovery and
mixed ownership within one test project are outside its scope.

## Catalog review

[GROUP-005](../docs/03-requirements/groups.md#group-005) has
three separate checks.

| Question | Check | Counterexample or limit |
| --- | --- | --- |
| Which projects belong to each owner? | [Native probes](../../scopes/eng/verification/native-discovery.md), [candidate evidence](../../scopes/eng/verification/README.md#candidate-evidence) and [declaration discovery](../../scopes/eng/verification/README.md#declaration-discovery) | The models assume observations about the file and its local boundary. The [catalog hook](catalog/README.md#probe-for-missed-registrations) cannot establish those facts. |
| Which audience applies to a use? | `PerUseAudience` compares each requested audience with its own declaration. | [DefaultPrivate](DefaultPrivate.cfg) silently fills an undeclared audience. |
| Which Component IDs changed between revisions? | `RevisionComparison` compares ID sets or reports an inconclusive comparison. | [CompareByPath](CompareByPath.cfg) mistakes a move for a removal. [AssumeEmpty](AssumeEmpty.cfg) treats a failed read as a valid inventory. |

[CheckCatalogReview](CheckCatalogReview.tla) exercises the
[review model](../specs/CatalogReview.tla) on pairs of snapshots.
The client can be nested, moved or renamed. The parent can remain alone.
The inventory can also be empty or invalid. The base client exposes a
public library and a private command. The [configuration](CheckCatalogReview.cfg)
varies each audience independently across public, private and missing,
and toggles publication. These changes alone must preserve the ID sets.

These are abstract inputs. The model assumes an inventory verdict and
resolved IDs. It checks neither a Git diff nor generated tool settings.
Run the Pkl example separately for declaration shape.

## Owner locations

The [path queries](../../scopes/eng/verification/README.md#path-queries) check
nested boundaries and inherited guidance against observed paths.
The [filesystem probes](../../scopes/eng/verification/README.md#filesystem-observations)
exercise directory links in WSL and on Windows.

The [ownership checks](../../scopes/eng/verification/README.md#ownership-and-verification)
use the discovery verdict, registered roots, Component IDs and owner-local
test paths. They check which lookups remain valid when discovery fails
or a primary project is missing, ambiguous or unreadable.

## Worker handoff

[WorkerHandoff](../specs/WorkerHandoff.tla) applies the
[CI identity rule](../specs/CIEvidence.tla) at closure. The ordered
[worker protocol](../../scopes/eng/specs/WorkerBatch.tla) precedes
this comparison. [ReceiptOracle](ReceiptOracle.tla) checks 13 deliveries
with and without a known failure. Compare the 26 rows with the actual
[receiver](../tests/test_worker_handoff.py). A physical slot has one
closure, not a bag of outcomes. Repeated identical phase findings
within it still count once. AcceptPreviousBatch, UseExitAlone,
TrustWorkerCount and AllowDiagnostic must violate ExactReceipt.

[HintOracle](HintOracle.tla) projects one wave onto two streams
with one sampled parent each. A journal append and hash is `Row`;
consuming the phase key and attempting the optional log write is
`Hint`. This leaves the real session and verdict unchanged. `Close`
observes completion or its absence. Assume responsive storage and
fair scheduling for eventual completion; cancellation can leave
a prefix. [Check](../tests/test_worker_hints.py) all six interleavings
of two ordered setup/teardown pairs in each of eight combinations
of loss, missing finish and failure. EarlyHint, RepeatHint, SwapHint
and TrustHint must violate Timely, Bound, AfterRow and Exact respectively.
The [sampling rule](../docs/05-design/pytest.md#worker-hints) and
actual writer errors need separate native tests.

## Node delivery

[NodeDelivery](../specs/NodeDelivery.tla) follows the
[execution](../../scopes/eng/verification/README.md#node-steps)
of one command with an independent obligation. Check explicit
sealing, continuation, closure and no repeated dispatch against
[NodeDeliveryOracle](NodeDeliveryOracle.tla): 15 examples, 105 states.
[Replay](../tests/test_node_delivery.py) the attempt handoff.
TrustNodeSubject and IgnoreNodeBytes violate ExactDelivery;
RetryStep violates NoReplay. StopOnFailure must violate Eventual
with stuttering, not just fail to parse or report a deadlock.
The actual pnpm member list, script semantics and diagnostic
projection require separate native and consumer checks.

## .NET delivery

[DotnetDelivery](../specs/DotnetDelivery.tla) uses the shared attempt
and completion rules with two test frameworks and a helper.
[DotnetDeliveryOracle](DotnetDeliveryOracle.tla) exports 16 scenarios
(240 states) to the [driver tests](../tests/test_dotnet_delivery.py).
RetryTarget violates OneDispatch. TrustTargetExit and TrustTrxRows
violate ExactDelivery. StopAfterFailure violates Eventual by leaving
an independent target undispatched. Progress assumes terminating work.

## Assessment handoff

[AssessmentHandoff](../specs/AssessmentHandoff.tla) separates sealing,
dispatch, receipt, possible live change and publication. [HandoffOracle](HandoffOracle.tla)
has 110 states and 23 observations across 18 scenarios. [Test the caller](../tests/test_assessment_handoff.py)
on both sides of each change. StaleDecision, ReplyAlone and SkipPublication
violate ExactUse. ResendOrder violates SingleUse. Progress assumes the
host eventually observes any loss; it is not a timeout guarantee.

## Agent completion

[FeedbackOracle](FeedbackOracle.tla) explores 15 finite sessions,
54 distinct states, with one worktree, repeated deliveries, at most
three observed work states and two named turns. `ExactFeedback`
compares the sequence of requests to continue. `Terminates` assumes
weak fairness for processing a finite sequence, not that the host
will deliver a response. `RebaseOnResume`, `RepeatContinuation`,
`RepeatNotice`, `IgnoreTurn` and `IgnoreWork` violate `ExactFeedback`.

Use [session tests](../tests/test_agent_feedback.py) to compare real
commands with the history tuples. Compare [status](../../scopes/eng/verification/README.md#completion-feedback)
with an independently selected passing and failing job. Preserve old
manual obligations and check the specific failed call and process
exits rather than test totals.

For actual host qualification, use a disposable clone, frozen APM
installation, private profiles and a loopback text fixture without
credentials. Inspect hook commands before enabling them. Have the
fixture emit a premature completion, introduce an edit or commit
and check for one corrective continuation. Include a change of only
executable permission on an already modified file. Confirm the next response
can report gaps without looping. Try an unchanged session and an
unavailable tool. Compare both the request count and event and response
shapes. Measure launcher cost separately from the agent turn. Keep
host admission, timeouts and the distinction between simulated events
and observed client behavior explicit.
