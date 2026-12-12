# R2 OIDC Broker

The Broker exchanges a protected GitHub Actions publisher identity for
short-lived S3 credentials for the designated R2 bucket and approved
operations. A separate protected deployment job updates the Broker through
the Cloudflare Worker Deployer. [Issue #2350](https://github.com/hcoona/three/issues/2350)
describes the workstream. The [hosted verification result](../cloudflare-worker-deployer/docs/hosted-verification.md#result)
records the completed deployment milestone.

The [credential-exchange HTTP contract](docs/contracts/openapi.yaml) defines the
publisher request, the temporary S3 response and failure outcomes. The
[contract-to-model mapping](../cloudflare-worker-deployer/docs/contracts/README.md)
connects this exchange and the deployment API to their separate authorities
and to the serving Broker release.

The Worker is bundled by the [Deployer workspace](../cloudflare-worker-deployer/README.md#build-and-local-verification).
It admits the configured APT publishing identity only at its configured HTTPS
origin. It returns HTTP 503 when its production bindings are absent. Before
activating those bindings, apply the local-signing acceptance requirements.
The [first release results](../workflow-delivery/docs/integration/r2-apt-first-release.md#first-release-results)
record the deployed exchange, its clock checks and the protected publisher's
first use of locally signed R2 credentials.

The production profile sets `BROKER_PUBLIC_ORIGIN`, `R2_ACCOUNT_ID`,
`R2_BUCKET`, `R2_PARENT_ACCESS_KEY_ID`, `GITHUB_REPOSITORY_ID`,
`GITHUB_OWNER_ID`, and the exact protected `GITHUB_SUBJECT`.
`R2_PARENT_SECRET_ACCESS_KEY` is inherited from a Broker version with the
bucket-scoped S3 secret binding. The Deployer profile carries the reference
only. Activation requires the local-signing procedure and operational authority.

The [local signing design](docs/adr/0002-local-apt-signing.md) governs the
APT exchange. Its [executable refinement](docs/models/README.md#local-signing-design)
uses the same abstract exchange and deployment boundaries as the hosted baseline.

The [parent rotation results](docs/parent-rotation.md#verified-replacement)
record the dedicated parent without a preset expiration. It remains subject
to revocation. The publisher still receives at most 4,200 seconds of access.

## Refinement tree

The tree shows the hosted baseline.

```text
FederationContract                           L0   BrokerUpdate + ExchangeContract, current and serving releases
└── FederationProtocol                       L1   route each call to the serving release
    ├── UpdateProtocol                            expose upload, activation, confirmation and restore
    │   ├── DeployerInterface ← DeployerSteps
    │   │                       └── DeploymentAdmission
    │   └── BrokerInterface   ← BrokerVersions
    └── ExchangeContract                          expose provider order, child grant and publisher reply
        └── BrokerExchangeProtocol                verify, choose scope, submit, mint and deliver
            └── ExchangePolicy                    identity, permission preset and provider decisions

WorkerFederation                             L2   run WorkerUpdateComposition + BrokerExchangeProtocol
       └── checked against FederationProtocol and FederationContract
```

The serving revision connects the two branches. Control-plane selections can
reach the modeled edge out of order, including an old selection arriving after
a restore. A publisher request pins the policy
of the release serving it at dispatch. Dispatch, provider submission,
issuance and delivery can all be separated by update, restore or time steps.
The [joint system contract](../cloudflare-worker-deployer/docs/models/FederationContract.tla)
and [joint protocol](../cloudflare-worker-deployer/docs/models/FederationProtocol.tla)
have their own configurations. The [concrete composition](../cloudflare-worker-deployer/docs/models/WorkerFederation.tla)
checks both projections and the independent update and exchange behaviors.

## Hosted baseline exchange model

| Responsibility      | Owned state or decision                                                       | Interface                                                                                                    |
| ------------------- | ----------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| Publisher admission | Trusted OIDC claim classes and validity window                                | Classifies the protected publisher job and checks the deadline again when the Broker submits the order.      |
| Scope selection     | Reviewed policy of the serving revision and permissible parent scope          | Converts the requested bucket, operations and lifetime into an exact supported permission group or declines. |
| Broker exchange     | Per-call serving policy, order, response and server-side access to the parent | Only a temporary grant for this call can reach the publisher.                                                |
| R2 issuer           | Effective parent permissions and issuance time of the bounded child           | Consumes the exact submitted order, with the parent held server-side. A response can arrive late or be lost. |

The [exchange contract](../cloudflare-worker-deployer/docs/models/ExchangeContract.tla)
admits exact approved scopes. The [exchange protocol](../cloudflare-worker-deployer/docs/models/BrokerExchangeProtocol.tla)
chooses the Temporary Credentials API and checks its own behavior against
that contract. The [exchange ADR](docs/adr/0001-publisher-exchange.md) records
why v1 accepts whole presets, how in-flight calls complete under the serving
policy and where the administrator handles exceptional recovery.
The [model checks](docs/models/README.md)
include independent, composed and deliberately weakened configurations.

## Deployment and recovery

The [Broker interface](../cloudflare-worker-deployer/docs/models/BrokerInterface.tla)
exposes upload, activation, designation of a known-good version, and operator
restore. Upload makes a version available. Activation selects it in the
Cloudflare control plane. A provisioned Worker can begin with no selected
version; the Deployer can activate its first version. Marking a selected
version good is a separate human decision. A successful deploy alone does not
make it a recovery target, and there is no previous version to restore before
the first activation.

The [Broker version model](../cloudflare-worker-deployer/docs/models/BrokerVersions.tla)
represents an image table keyed by immutable version ID, a selection pointer,
and a set of operator-designated IDs. Its refinement mapping looks up IDs in
the table to recover complete versions at the interface. The modeled
activation history lets TLC check what happened to each call. These are
platform and operator responsibilities. They do not require a management API
or database inside the Broker Worker.

The standalone [Broker configuration](../cloudflare-worker-deployer/docs/models/Broker.cfg)
checks this mapping, retention and the availability of operator restore under
arbitrary modeled client choices. The [joint model](../cloudflare-worker-deployer/docs/models/WorkerUpdateComposition.tla)
adds the Deployer's identity, reviewed-input and reply-correlation guarantees.
The control-plane model covers at most one selected version and retains its
eligible predecessors for the duration of each finite run. The joint model adds one delayed edge. Compatibility of
resources attached to an old version remains a deployment assumption. See the
[update results and assumptions](../cloudflare-worker-deployer/docs/models/README.md).
