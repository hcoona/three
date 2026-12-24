# Broker checks

Use the [Worker prerequisites](../../cloudflare-worker-deployer/tests/README.md)
and [repository Node runner](../../../repo/tests/README.md#nodejs-workspaces).
[Broker cases](broker.test.mjs) use ephemeral signing keys, an in-memory
key set and a synthetic parent. Check the independent signing vector,
controlled clock boundaries, timer adapter and separate
[diagnostic tests](broker-clock-diagnostic.test.mjs).
The [Deployer delivery consumer](../../cloudflare-worker-deployer/tests/qualify.mjs)
also checks the bundled default export with configured success.

From the repository root use
`mise exec -- uv run --locked pytest scopes/r2-oidc-broker/tests`.
Keep the 26 exchange presets and standalone version case. Use explicit
Deployer imports for the latter. See the [joint suite](../../worker-federation/tests/README.md)
and [live limits](../docs/07-operations/limits.md).
