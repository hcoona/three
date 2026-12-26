# LiteAgensh engineering guide

This [private application](../README.md), its controlled scenarios and its
workspace driver share one owner. Follow the [repository guide](../../../repo/docs/README.md)
and [CLI build profile](../../../repo/build/dotnet/cli/Directory.Build.props).

- [Organization and refinement](02-architecture/organization.md) and [provenance](02-architecture/provenance.md)
- [Inherited behavior](03-requirements/organization.md) and [runtime interfaces](04-contracts/runtime.md)
- [Local communication](03-requirements/local-ipc.md) and [admission and lifetime](05-design/settlement.md#local-pipe-lifetime)
- [Implementation and recovery observations](05-design/settlement.md)
- [Acceptance routes](06-acceptance/organization.md), [scenario matrix](06-acceptance/scenarios.md) and [verification procedures](06-acceptance/verification.md)

## Acceptance index

- app: [LA-REQ-001](06-acceptance/organization.md#la-req-001) — [test_published_init](../tests/test_delivery.py)
- app: [LA-REQ-002](06-acceptance/organization.md#la-req-002) — manual: Windows native session and usage observation requires an explicit audit grant
- app: [LA-REQ-003](06-acceptance/organization.md#la-req-003) — [PrePidAmbiguityBlocksControllerAndPreservesInterruptedState](../tests/LiteAgensh.Tests/FinalizationScenarioTests.cs)
- app: [LA-REQ-004](06-acceptance/organization.md#la-req-004) — [RampAdmitsPeersAtIntervalsAndIdlePeerWakesWithoutAnEvent](../tests/LiteAgensh.Tests/EpochScenarioTests.cs)
- app: [LA-REQ-005](06-acceptance/organization.md#la-req-005) — [CompetingClaimsAndDirectedNotificationsSurviveAbortWithoutAcknowledgment](../tests/LiteAgensh.Tests/CollaborationScenarioTests.cs)
- app: [LA-REQ-006](06-acceptance/organization.md#la-req-006) — [ContextReplacementPreservesSearchableHistoryAndFullDetail](../tests/LiteAgensh.Tests/CollaborationScenarioTests.cs)
- app: [LA-REQ-007](06-acceptance/organization.md#la-req-007) — [UnreadFoldsAcrossImmediateCursorAndPreservesUnkeyedRows](../tests/LiteAgensh.Tests/CausalLogTests.cs)
- app: [LA-REQ-008](06-acceptance/organization.md#la-req-008) — [FenceAllRewindsProvisionalDeliveryAcrossSignedChannelTokens](../tests/LiteAgensh.Tests/CausalLogTests.cs)
- app: [LA-REQ-009](06-acceptance/organization.md#la-req-009) — [HelperRegistersListsToolsAndRejectsFencedMutationOverStdio](../tests/LiteAgensh.Tests/McpStdioTests.cs)
- app: [LA-REQ-010](06-acceptance/organization.md#la-req-010) — [InitializationSnapshotsInputsAndLeavesUserCheckoutUntouched](../tests/LiteAgensh.Tests/RunAdmissionTests.cs)
- app: [LA-REQ-011](06-acceptance/organization.md#la-req-011) — [test_workspace_trace](../tests/lite_workspace/test_trace.py)
- app: [LA-REQ-012](06-acceptance/organization.md#la-req-012) — [ProtectedPathRequiresPeerApprovalEvenWhenGlobalReviewIsDisabled](../tests/LiteAgensh.Tests/ProposalEvaluationTests.cs)
- app: [LA-REQ-013](06-acceptance/organization.md#la-req-013) — [PausedContinuationRotatesChannelBootstrapsAndKeepsDeadline](../tests/LiteAgensh.Tests/EpochScenarioTests.cs)
- app: [LA-REQ-014](06-acceptance/organization.md#la-req-014) — [AllowanceCrossingCommitsOnlyCompletingPeerCursorsAndFencesBoth](../tests/LiteAgensh.Tests/EpochScenarioTests.cs)
- app: [LA-REQ-015](06-acceptance/organization.md#la-req-015) — [FinalizeRerunsInterruptedChecksAndCleanupContinuesOwnedIntent](../tests/LiteAgensh.Tests/FinalizationScenarioTests.cs)
- app: [LA-REQ-016](06-acceptance/organization.md#la-req-016) — [test_published_init](../tests/test_delivery.py)
- app: [LA-REQ-017](06-acceptance/organization.md#la-req-017) — [InvalidYamlLeavesNoRunState](../tests/LiteAgensh.Tests/RunAdmissionTests.cs)
- app: [LA-REQ-019](06-acceptance/organization.md#la-req-019) — [test_pipe_admission](../tests/test_delivery.py)
