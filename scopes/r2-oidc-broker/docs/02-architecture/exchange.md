# One Worker, two different boundaries

The [exchange handler](../../src/index.js) owns identity and policy checks,
the local signer and temporary result. R2 enforces the effective rights on
use. Neither the deployment identity nor its provider credential grants
publisher access. The [shared verifier](../../../cloudflare-worker-deployer/src/github-oidc.js)
is bundled, not a second network service.

The [exchange decision](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/r2-oidc-broker/docs/adr/0001-publisher-exchange.md)
models a hosted issuer. The [local signing decision](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/r2-oidc-broker/docs/adr/0002-local-apt-signing.md)
retains the external grant and response, removing dependence on REST
issuance for APT. The cost is explicit session encoding and time handling.
Keep [hosted and local checks](../06-acceptance/exchange.md#brk-002)
separate. Historical provider observations do not turn an example preset
into a new supported operation.

## Version port

The platform owns immutable versions, selection and operator restore.
[BrokerVersions](../../specs/BrokerVersions.tla) stores artifacts by ID,
the selected ID, designated IDs and an activation ledger. Looking up these
IDs projects the [interface](../../specs/BrokerInterface.tla). A provisioned
Worker need not have an active version. Optional bootstrap of a baseline,
activation of a reviewed version, operator designation and restore are
different events. Check [exact restore](../06-acceptance/exchange.md#brk-004).
There is no version database inside the exchange handler. The
[Deployer](../../../cloudflare-worker-deployer/docs/05-design/update.md)
owns the update composition; [federation](../../../worker-federation/docs/README.md)
adds edge routing.
