# Worker federation

This [joint contract](../../../repo/docs/03-requirements/joint-contracts.md#joint-001)
references the [Deployer](../../cloudflare-worker-deployer/docs/README.md)
and [Broker](../../r2-oidc-broker/docs/README.md). It owns neither product.
Read [the shared guarantee](03-requirements/federation.md),
[composition](02-architecture/federation.md), [HTTP mapping](04-contracts/federation.md),
[trace projection](05-design/federation.md) and [test procedure](../tests/README.md).
Follow the [repository workflow](../../../repo/docs/01-governance/traceability.md).

- joint-contract: [FED-001](06-acceptance/federation.md#fed-001) — [test_worker_federation](../tests/test_worker_federation.py)
- joint-contract: [FED-002](06-acceptance/federation.md#fed-002) — [test_http_examples](../tests/test_worker_http.py)
- joint-contract: [FED-003](06-acceptance/federation.md#fed-003) — [test_handoff](../tests/test_worker_http.py)
