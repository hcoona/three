# APT repository publisher

The [private .NET application](../README.md) owns publication to an origin.
It does not own callers' release policy, APT clients or content delivery.

- app: [APT-001](06-acceptance/publishing.md#apt-001) — [EveryConfirmationHasTheRequestedSlots](../tests/AptRepositoryPublisher.Tests/HistoryTests.cs)
- app: [APT-002](06-acceptance/publishing.md#apt-002) — [EquivalentDebianVersionsCannotClaimDifferentArchivesAcrossSuites](../tests/AptRepositoryPublisher.Tests/PublicationTests.cs)
- app: [APT-003](06-acceptance/publishing.md#apt-003) — [AptInstallsPinnedVersionThenResolvesDependencyUpgradeAndForeignArchitecture](../tests/AptRepositoryPublisher.Tests/AptClientTests.cs)
- app: [APT-004](06-acceptance/publishing.md#apt-004) — [BatchDeadlineStopsPersistentWritesAndReplayCompletesTheRemainingInputs](../tests/AptRepositoryPublisher.Tests/PublicationTests.cs)
- app: [APT-005](06-acceptance/publishing.md#apt-005) — manual: qualify the origin, edge, release workflow and supported clients with operator authorization
- app: [APT-006](06-acceptance/publishing.md#apt-006) — [test_published_usage](../tests/test_apt_cli.py)

Start with the [requirements](03-requirements/publishing.md),
[architecture](02-architecture/overview.md) and [observable contract](04-contracts/publishing.md).
Follow the [design](05-design/publishing.md) into the [model checks](../verification/README.md)
and [test procedures](../tests/README.md). Use the [repository workflow](../../../repo/docs/01-governance/traceability.md)
for changes. The [operator guide](07-operations/operations.md) is not
a development runbook.
