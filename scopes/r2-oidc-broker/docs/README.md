# R2 OIDC Broker

See the [application](../README.md), [requirements](03-requirements/exchange.md),
[boundaries](02-architecture/exchange.md), [interface](04-contracts/exchange.md),
[design](05-design/exchange.md) and [checks](../tests/README.md).
The [Deployer](../../cloudflare-worker-deployer/docs/README.md) produces the
bundle. The [joint contract](../../worker-federation/docs/README.md) covers
serving policy through deployment and recovery. Follow the
[repository workflow](../../../repo/docs/01-governance/traceability.md).

- app: [BRK-001](06-acceptance/exchange.md#brk-001) — [invalid identity, scope and origin cannot trigger issuance](../tests/broker.test.mjs)
- app: [BRK-002](06-acceptance/exchange.md#brk-002) — [capture and response use their own time observations and the original expiry](../tests/broker.test.mjs)
- app: [BRK-003](06-acceptance/exchange.md#brk-003) — [clock diagnostic is unavailable on other routes or with a production parent binding](../tests/broker-clock-diagnostic.test.mjs)
- app: [BRK-004](06-acceptance/exchange.md#brk-004) — [test_version_port](../tests/test_worker_exchange.py)
- app: [BRK-005](06-acceptance/exchange.md#brk-005) — manual: qualify production bindings, routes, clocks, R2 rights and recovery separately
