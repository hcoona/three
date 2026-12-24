# R2 OIDC Broker

Private Worker for the protected GitHub Actions APT publisher. At the
configured origin, a successful exchange returns a temporary S3 session for
the designated bucket and just GetObject and PutObject. It does not publish
packages, sign repository metadata or manage deployment. An unconfigured
Worker refuses the exchange.

The [Deployer](../cloudflare-worker-deployer/README.md) builds the production
and separate clock images. See the [HTTP contract](docs/04-contracts/exchange.md),
[local checks](tests/README.md), [operating limits](docs/07-operations/limits.md)
and [engineering guide](docs/README.md). No live verification or rollout
is authorized by this checkout.
