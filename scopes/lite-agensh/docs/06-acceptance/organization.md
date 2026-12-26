# Acceptance by requirement

Use the [full scenario matrix](scenarios.md) as well as these representative
links. A bound method or property is not a claim about a live SDK or an
unbounded implementation. The [separate workflow obligations](verification.md)
are not results of the Linux-only assessment.

## LA-REQ-001

Refines [LA-REQ-001](../03-requirements/organization.md#la-req-001) via [Initialize](../../src/Storage/RunContext.cs): only the ready commit admits a local cohort. Check the actual published executable on an isolated repository.
TLA+: [Publish](../../specs/RunAdmission.tla) → [ReadyOnlyAfterSetup](../../verification/RunAdmission.cfg)

## LA-REQ-002

Refines [LA-REQ-002](../03-requirements/organization.md#la-req-002) via [OpenAsync](../../src/Runtime/CopilotRuntime.cs): retain peer and saved-session identity at reattachment. Check [controlled recovery](../../tests/LiteAgensh.Tests/EpochScenarioTests.cs) and [typed journal qualification](../../tests/LiteAgensh.Tests/CopilotJournalTests.cs); live transport still needs authorized native evidence.
TLA+: [ReserveOrCheckSavedPeer](../../specs/EpochLifecycle.tla) → [AdmissionAndFallbackFenceStep](../../verification/EpochLifecycle.cfg)

Keep running `InterruptedTurnCanOnlyBeAccountedFromQualifiedOriginalSession`
and the other controlled tests. They supply session outcomes and cannot
establish live delivery. Under a separately authorized Windows protocol,
compare the original session and cold resume, peer-specific conversation,
worktree, helper identity, permission decision, event order through idle
and cumulative usage. Missing capabilities or indeterminate accounting
must block success. Record the host, SDK, revision and limits with the
observation, not credentials. The [paid audit](https://github.com/hcoona/three/issues/1552)
is suspended. Until a new grant, leave the native check open.

## LA-REQ-003

Refines [LA-REQ-003](../03-requirements/organization.md#la-req-003) via [RecoverAsync](../../src/Platform/EffectScopes.cs): a missing owner PID cannot establish root termination. Check the surviving state before new admission.
TLA+: [ReapExitedRoot](../../specs/OsScopeRefinement.tla) → [PrePidRootFailsClosed](../../verification/OsScopeRefinement.cfg)

## LA-REQ-004

Refines [LA-REQ-004](../03-requirements/organization.md#la-req-004) via [RunAsync](../../src/Runtime/EpochController.cs): admit and wake individual peers without assigning tasks. Check intervals on the controlled clock and competing, nonexclusive claims separately.
TLA+: [ComposedBeginTurn](../../specs/AgenshOrganization.tla) → [CrossPlaneCoherence](../../verification/AgenshOrganization.cfg)

## LA-REQ-005

Refines [LA-REQ-005](../03-requirements/organization.md#la-req-005) via [Post](../../src/Coordination/TeamBoard.cs): direct and team items share a sequence, not a mailbox per user. Check recipients, ordering and abort.
TLA+: [AppendLogItem](../../specs/CausalStream.tla) → [CausalFenceAndFoldingStep](../../verification/CausalStream.cfg)

## LA-REQ-006

Refines [LA-REQ-006](../03-requirements/organization.md#la-req-006) via [Publish](../../src/Coordination/TeamBoard.cs): adding a replacement extends the log without destroying earlier detail. The query language and expiry policy are concrete scenario obligations, not model theorems.
TLA+: [AppendLogItem](../../specs/CausalStream.tla) → [AtomicStreamSafetyRefinement](../../verification/CausalStream.cfg)

## LA-REQ-007

Refines [LA-REQ-007](../03-requirements/organization.md#la-req-007) via [Unread](../../src/Coordination/CausalLog.cs): projection folds visible keyed entries across cursors. Preserve unkeyed rows and check cursor rollback independently.
TLA+: [UnreadTurnIdx](../../specs/CausalStream.tla) → [CursorCoherence](../../verification/CausalStream.cfg)

## LA-REQ-008

Refines [LA-REQ-008](../03-requirements/organization.md#la-req-008) via [Call](../../src/Coordination/Collaboration.cs): a peer must have an active turn on its current token. Check the [real helper](../../tests/LiteAgensh.Tests/McpStdioTests.cs) as well as durable cursor state.
TLA+: [PeerToolCall](../../specs/CausalStream.tla) → [CausalFenceAndFoldingStep](../../verification/CausalStream.cfg)

## LA-REQ-009

Refines [LA-REQ-009](../03-requirements/organization.md#la-req-009) via [RunAsync](../../src/Transport/McpHost.cs): a launched helper must register its identity before serving. Check the full advertised tool list and rejected mutation over actual stdio.
TLA+: [McpMainSelfRegister](../../specs/OsScopeRefinement.tla) → [NoPrePidAmbiguousOnPeerChannel](../../verification/OsScopeRefinement.cfg)

## LA-REQ-010

Refines [LA-REQ-010](../03-requirements/organization.md#la-req-010) via [Create](../../src/Workspace/GitWorkspace.cs): worktrees follow binding to a specific base. Preserve the operator's edits, branch and instructions. The YAML spelling of the abstract base reference is `baseRevision`.
TLA+: [Materialize](../../specs/RunAdmission.tla) → [SnapshotFirst](../../verification/RunAdmission.cfg)

## LA-REQ-011

Refines [LA-REQ-011](../03-requirements/organization.md#la-req-011) via [Reconcile](../../src/Workspace/WorkspaceIntegrator.cs): on recovery the [guarded ancestry read](../../src/Workspace/GitWorkspace.cs) determines settlement, not the lost result. Observe the [store](../../src/Storage/RunStore.cs), [driver](../../tests/LiteAgensh.WorkspaceTrace/Program.cs), [capture](../../tests/lite_workspace/capture.py), [proxy](../../tests/lite_workspace/git_proxy.py), [replay](../../tests/lite_workspace/replay.py), [wire protocol](../../specs/WorkspaceTrace.tla), [guard constraints](../../specs/GuardedTrace.tla) and [configuration](../../verification/WorkspaceTrace.cfg).
TLA+: [RecoverAndReconcileStores](../../specs/WorkspaceCas.tla) → [RequestResolutionLiveness](../../verification/WorkspaceCas.cfg)

The [failure histories](../05-design/settlement.md) include busy and failed
reads, both crash cuts and a competing tip. Check divergent ancestry
in [native scenarios](../../tests/LiteAgensh.Tests/ProposalRecoveryTests.cs);
the replay only witnesses the stated fast-forward histories. At durable
precommit pause the epoch, cancel the evaluator and observe the target
and proposal settle with the cohort still fenced. Separately
[race cancellation with publication](../../tests/LiteAgensh.Tests/PrecommitCancellationTests.cs).
An interrupted attempt must not strand a precommit. A request can
resolve by reopening, not necessarily by a successful integration.

## LA-REQ-012

Refines [LA-REQ-012](../03-requirements/organization.md#la-req-012) via [EvaluateAdmittedAsync](../../src/Workspace/WorkspaceIntegrator.cs): check the [actual merge](../../src/Workspace/GitWorkspace.cs), not the reviewer patch. Exercise approval changes, staged checks, interference and [divergence](../../tests/LiteAgensh.Tests/GitDivergenceTests.cs).
TLA+: [CompleteVerificationAndPreCommit](../../specs/WorkspaceCas.tla) → [MonotonicVerifiedCasStep](../../verification/WorkspaceCas.cfg)

With global review off, [rename either endpoint across the protected
boundary](../../tests/LiteAgensh.Tests/ProtectedDiffTests.cs). Both need peer
approval. Reverting the protected edit while keeping a public change
must not require a review of a nonexistent protected diff.

## LA-REQ-013

Refines [LA-REQ-013](../03-requirements/organization.md#la-req-013) via [Activate](../../src/Runtime/EpochState.cs): a resumed cohort rotates channels while the deadline survives. Check drain and [bottom-up shutdown](../../src/Platform/EffectScopes.cs) separately.
TLA+: [ActivateEpoch](../../specs/EpochLifecycle.tla) → [BoundedControllerTermination](../../verification/EpochLifecycle.cfg)

## LA-REQ-014

Refines [LA-REQ-014](../03-requirements/organization.md#la-req-014) via [Charge](../../src/Runtime/EpochState.cs): commit the qualified [cumulative delta](../../src/Kernel/Transitions.cs) and the completing cursor pair together. Check unknown usage, rollback and stop reasons.
TLA+: [CompletePeerTurn](../../specs/EpochLifecycle.tla) → [FencedEpochAndMeterSafety](../../verification/EpochLifecycle.cfg)

## LA-REQ-015

Refines [LA-REQ-015](../03-requirements/organization.md#la-req-015) via [FinalizeAsync](../../src/Workspace/WorkspaceIntegrator.cs): a stored verdict returns the same attempt. Interrupted checks do not publish; cleanup uses a durable [ownership intent](../../src/Storage/RunContext.cs).
TLA+: [CompleteVerifyFinal](../../specs/EpochLifecycle.tla) → [AtomicLifecycleSpecRefinement](../../verification/EpochLifecycle.cfg)

Use [real check processes](../../tests/LiteAgensh.Tests/CheckTreeTests.cs)
to distinguish a stopped parent from a settled subtree. Exercise the
[runner](../../src/Platform/VerificationRunner.cs) through `finalize`.
Require a released child lease before the next command; a timed-out
command instead forbids the next command and yields a failed verdict.
Check both admission and acquisition against the [command model](../05-design/settlement.md#final-check-settlement)
and [controlled observations](verification.md#command-observations).

## LA-REQ-016

Refines [LA-REQ-016](../03-requirements/organization.md#la-req-016) via [Validate](../../src/Configuration/RunConfig.cs): check default denial, explicit policy values and the [notice](../../THIRD-PARTY-NOTICES.txt) in the published application. Check [live permission decisions](../../src/Runtime/CopilotPeerTurn.cs) under the separate native protocol.
Predicate: given the same configuration and distribution, accept only deny or trusted and preserve the notice bytes. These comparisons do not depend on operation order; channel lifetime and runtime permission checks remain under [LA-REQ-008](#la-req-008) and [LA-REQ-002](#la-req-002).

## LA-REQ-017

Refines [LA-REQ-017](../03-requirements/organization.md#la-req-017) via [Initialize](../../src/Storage/RunContext.cs): validate [configuration](../../src/Configuration/RunConfig.cs) before reserving state, resolve the Git base and commit the inputs before creating worktrees or starting runtimes. Also check the [example](../../examples/run.yaml) and the [schema](../../schemas/run.schema.json).
TLA+: [Bind](../../specs/RunAdmission.tla) → [SnapshotFirst](../../verification/RunAdmission.cfg)

## LA-REQ-019

Refines [LA-REQ-019](../03-requirements/local-ipc.md#la-req-019) via [RunAsync](../../src/Runtime/EpochController.cs): reserve the [listener](../../src/Transport/CoordinatorPipe.cs) before activation and serve only after the fence. Match [both](../../src/Platform/EffectScopes.cs) [ends](../../src/Platform/PlatformChild.cs) to the [same directory](../../src/Platform/LocalPipeName.cs).
TLA+: [Admit](../../specs/LocalHandoff.tla) → [Admitted](../../verification/LocalHandoff.cfg)

Compare the [finite outcomes and faults](../../tests/test_models.py)
with the [published CLI](../../tests/test_delivery.py) and
[live root observations](verification.md#local-pipe-observations).
Require a real [forwarded transaction and drain](../../tests/LiteAgensh.Tests/CoordinatorPipeTests.cs),
[helper identity](../../tests/LiteAgensh.Tests/McpStdioTests.cs)
and [both prepared-guard races](../../tests/LiteAgensh.Tests/ProposalInterleavingTests.cs).
A passing command alone does not establish socket ownership.
