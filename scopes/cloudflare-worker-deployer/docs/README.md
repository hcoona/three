# Cloudflare Worker Deployer

[Private application](../README.md) for updating one provisioned Broker.
Start with [deployment](03-requirements/update.md), the [trust boundary](02-architecture/update.md),
[HTTP and profile](04-contracts/update.md) and [refinement](05-design/update.md).
See the [Broker](../../r2-oidc-broker/docs/README.md), [joint contract](../../worker-federation/docs/README.md),
[local checks](../tests/README.md) and [operational limits](07-operations/limits.md).
Follow the [repository workflow](../../../repo/docs/01-governance/traceability.md).

- app: [DEP-001](06-acceptance/update.md#dep-001) — [overlapping calls keep their own versions and receipts without waiting for a prior call](../tests/deployment.test.mjs)
- app: [DEP-002](06-acceptance/update.md#dep-002) — [test:delivery](../tests/qualify.mjs)
- app: [DEP-003](06-acceptance/update.md#dep-003) — [rejects a modified dependency resolved by the cf installation](../tests/cf-pin.test.mjs)
- app: [DEP-004](06-acceptance/update.md#dep-004) — [rejects a validly encoded but substituted bundle for the same signed source](../tests/deployment.test.mjs)
- app: [DEP-005](06-acceptance/update.md#dep-005) — [the transport follows each dispatch and start decision through stop](../tests/cf-deploy-guard.test.mjs)
- app: [DEP-006](06-acceptance/update.md#dep-006) — manual: protected preparation, activation and operator recovery require separate authorization
- app: [DEP-007](06-acceptance/update.md#dep-007) — [deployment client keeps confirmed IDs when the job summary cannot be written](../tests/deploy-client.test.mjs)
- app: [DEP-008](06-acceptance/update.md#dep-008) — [Broker bootstrap packages the built module without an accessible route or preview](../tests/bootstrap.test.mjs)
- app: [DEP-009](06-acceptance/update.md#dep-009) — [a zero exit after a stop request cannot confirm the operator handoff](../tests/dashboard-token.test.mjs)
- app: [DEP-010](06-acceptance/update.md#dep-010) — manual: the optional offline CLI transport check requires separate authorization and Linux namespaces
