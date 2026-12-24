# Selection and serving are different states

The [Deployer](../../../cloudflare-worker-deployer/docs/02-architecture/update.md)
and [Broker](../../../r2-oidc-broker/docs/02-architecture/exchange.md)
are independent private applications. The update contract ends at
confirmation, not at convergence of edge routes. The exchange begins
at a serving release, not at a control-plane read.

```text
FederationContract    BrokerUpdate + ExchangeContract + eligible edge
  FederationProtocol  UpdateProtocol + ExchangeContract + pending routes
    WorkerFederation  WorkerUpdateComposition + BrokerExchangeProtocol
    LocalSigningFederation  same update and edge + local signing steps
```

Read down for implementation choices and up for refinement checks.
[WorkerFederation](../../specs/WorkerFederation.tla) projects the
two update components through their views and each exchange lane through
its public record. [LocalSigningFederation](../../specs/LocalSigningFederation.tla)
keeps those projections and adds local signature safety.
[FederationProtocol](../../specs/FederationProtocol.tla) hides outstanding
notifications, uploads and commands to recover the [public state](../../specs/FederationContract.tla).
Both concrete branches check update and exchange projections separately
as well. Those two checks alone cannot establish correct dispatch.

## Ownership

The [upstream record bindings](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/docs/governance/record-families.yaml#L101-L169)
use one physical source directory. Here the Broker retains its exchange
and version specifications. The Deployer retains update values, admission,
the job interface and update composition. They import each other's
specifications explicitly where needed. The federation and two-API example
models, combined examples and corresponding checks live here under
[the joint ownership rule](../../../../repo/docs/02-architecture/adr/0013-separate-joint-contracts-from-groups.md).
No duplicated sources, deployment project, shared credentials or implicit
membership. The workflow and APT application are consumers, not participants
in this two-Worker contract.
