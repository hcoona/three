# Cloudflare Worker Deployer

Private Worker for a protected GitHub Actions job to update a single
provisioned R2 OIDC Broker. A receipt identifies the source, version and
deployment for **that call**. It is not a statement about which release an
edge serves now. See the [deployment contract](docs/04-contracts/update.md)
and the [serving-policy contract](../worker-federation/docs/README.md).

The [workspace build](package.json) produces `dist/deployer.mjs`,
`dist/broker-v1.mjs` and the separate `dist/broker-clock-diagnostic.mjs`.
Use the [local test procedure](tests/README.md) to check them without a
Cloudflare account. There is no deployment workflow in this checkout.
The [administrator boundary](docs/07-operations/limits.md) applies even
to rehearsals with an installed CLI. See the [engineering guide](docs/README.md).
