# Coding Agent Notifier engineering guide

This public application includes the installer, shared extension and
delivery worker. Follow the [repository guide](../../../repo/docs/README.md)
and [component workflow](../../../repo/docs/02-architecture/repository-layout.md#developing-a-component).

- [Architecture](02-architecture/overview.md) and [source ledger](02-architecture/provenance.md)
- [Functional requirements](03-requirements/notifier.md) and [distribution](03-requirements/distribution.md)
- [Interfaces](04-contracts/notifications.md), [refinement](05-design/refinement.md) and [model scope](../verification/README.md)
- [Quality targets](06-acceptance/quality.md), [development checks](../tests/README.md) and [operator guide](../README.md)

## Acceptance index

- app: [FR-001](06-acceptance/notifier.md#fr-001) — [test_notifier_package](../tests/test_notifier_delivery.py)
- app: [FR-002](06-acceptance/notifier.md#fr-002) — [UpgradeCleansLocalAndRetriesAfterSettingsFailure](../tests/Hcoona.CodingAgentNotifier.Tests/UserCommandServiceTests.cs)
- app: [FR-003](06-acceptance/notifier.md#fr-003) — [RetryOnlyBeforeTheFirstAcknowledgedPart](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [FR-004](06-acceptance/notifier.md#fr-004) — [RetryOnlyBeforeTheFirstAcknowledgedPart](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [FR-005](06-acceptance/notifier.md#fr-005) — [RetryOnlyBeforeTheFirstAcknowledgedPart](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [FR-006](06-acceptance/notifier.md#fr-006) — [RetryOnlyBeforeTheFirstAcknowledgedPart](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [FR-007](06-acceptance/notifier.md#fr-007) — [RetryOnlyBeforeTheFirstAcknowledgedPart](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [FR-008](06-acceptance/notifier.md#fr-008) — [RetryOnlyBeforeTheFirstAcknowledgedPart](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [FR-009](06-acceptance/notifier.md#fr-009) — [RetryOnlyBeforeTheFirstAcknowledgedPart](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [FR-012](06-acceptance/notifier.md#fr-012) — [RetryOnlyBeforeTheFirstAcknowledgedPart](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [FR-013](06-acceptance/notifier.md#fr-013) — [EditorWaitsForRootAnswerAndSuppressesChildAndRepeatedIdle](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliExtensionManagerTests.cs)
- app: [FR-014](06-acceptance/notifier.md#fr-014) — [GeneratedExtensionPublishesOnlyActionableRootEvents](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliExtensionManagerTests.cs)
- app: [FR-015](06-acceptance/notifier.md#fr-015) — [RetryOnlyBeforeTheFirstAcknowledgedPart](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [FR-016](06-acceptance/notifier.md#fr-016) — [DiagnosticUsesOnlyExplicitOverridesWithoutChangingTheInstallation](../tests/Hcoona.CodingAgentNotifier.Tests/UserCommandServiceTests.cs)
- app: [FR-017](06-acceptance/notifier.md#fr-017) — [DiagnosticUsesOnlyExplicitOverridesWithoutChangingTheInstallation](../tests/Hcoona.CodingAgentNotifier.Tests/UserCommandServiceTests.cs)
- app: [FR-018](06-acceptance/notifier.md#fr-018) — [SendMessagesAsyncRetriesTooManyRequestsViaResilienceAndUsesHtmlPayload](../tests/Hcoona.CodingAgentNotifier.Tests/TelegramBotClientTests.cs)
- app: [FR-019](06-acceptance/notifier.md#fr-019) — [RetryOnlyBeforeTheFirstAcknowledgedPart](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [FR-020](06-acceptance/notifier.md#fr-020) — [RetryOnlyBeforeTheFirstAcknowledgedPart](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [FR-021](06-acceptance/notifier.md#fr-021) — [ComposeEscapesStructuredPreviewEntries](../tests/Hcoona.CodingAgentNotifier.Tests/NotificationComposerTests.cs)
- app: [FR-022](06-acceptance/notifier.md#fr-022) — [StartupRecoverySettlesTheEventWhileAnotherWorkerIsSending](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [FR-023](06-acceptance/notifier.md#fr-023) — [RetryOnlyBeforeTheFirstAcknowledgedPart](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [FR-024](06-acceptance/notifier.md#fr-024) — [RetryOnlyBeforeTheFirstAcknowledgedPart](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [FR-025](06-acceptance/notifier.md#fr-025) — [RetryOnlyBeforeTheFirstAcknowledgedPart](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [FR-026](06-acceptance/notifier.md#fr-026) — [RetryOnlyBeforeTheFirstAcknowledgedPart](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [FR-027](06-acceptance/notifier.md#fr-027) — [RetryOnlyBeforeTheFirstAcknowledgedPart](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [FR-028](06-acceptance/notifier.md#fr-028) — [RetryOnlyBeforeTheFirstAcknowledgedPart](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [FR-029](06-acceptance/notifier.md#fr-029) — [StartupRecoveryRestoresAnAbandonedClaimAndDeliversIt](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [FR-030](06-acceptance/notifier.md#fr-030) — [EditorWaitsForRootAnswerAndSuppressesChildAndRepeatedIdle](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliExtensionManagerTests.cs)
- app: [FR-031](06-acceptance/notifier.md#fr-031) — [OnlyUnansweredRequestsSurviveRootIdle](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [FR-032](06-acceptance/notifier.md#fr-032) — [OnlyUnansweredRequestsSurviveRootIdle](../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs)
- app: [PACKAGE-001](06-acceptance/distribution.md#package-001) — [test_notifier_package](../tests/test_notifier_delivery.py)
- app: [PACKAGE-002](06-acceptance/distribution.md#package-002) — manual: qualify host activation, installation and delivery on authorized targets
