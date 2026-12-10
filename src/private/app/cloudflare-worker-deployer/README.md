# Cloudflare Worker Deployer

The first milestone for [the Deployer](https://github.com/hcoona/three/issues/2351)
and [the R2 OIDC Broker](../r2-oidc-broker/README.md) is a reviewed update to
one existing Worker. A protected deployment job supplies a source revision and
bundle. A successful result identifies that revision, the Worker version and
the deployment that activated it. The administrator can restore a known-good
version. The [Delivery Wave](../../../../docs/delivery-wave.md#prepare-cloudflare-worker-deployer-and-r2-oidc-broker)
defines the current work stage. The [combined refinement tree](../r2-oidc-broker/README.md#refinement-tree)
also covers which Broker policy serves each credential exchange during an
update or restore.

The [deployment HTTP draft](docs/contracts/openapi.yaml) defines the reviewed
bundle, activation receipt and ambiguous outcome. Routine releases roll
forward. The [contract-to-model mapping](docs/contracts/README.md) also
describes the administrator's independent break-glass recovery path.
The [deployment component design](docs/adr/0002-protected-deployment-components.md)
assigns the approval to GitHub and traces the prepared bundle through
admission, upload, activation and the job's receipt.

## Refinement tree

Read the tree from the observable promise down to the responsibilities that
can be developed independently. A refinement check runs in the other
direction. Every step of the lower model must match an upper step or leave
the upper state unchanged.

```text
BrokerUpdate                         L0   observable update, confirmation and recovery
└── UpdateProtocol                   L1   composition of two public interfaces
    ├── DeployerInterface
    │   └── DeployerSteps            L2   bind each call to its upload and activation replies
    │       └── DeploymentAdmission       pure caller and reviewed-artifact decisions
    └── BrokerInterface
        └── BrokerVersions           L2   immutable versions, selected version and recovery
```

[BrokerUpdate](docs/models/BrokerUpdate.tla) distinguishes an activation from a
job subsequently recording it. [UpdateProtocol](docs/models/UpdateProtocol.tla)
instantiates both interfaces. It wires the version returned by an upload to the
activation command, and an actual activation to the confirmation.
[WorkerUpdateComposition](docs/models/WorkerUpdateComposition.tla) runs both
component state machines together. TLC checks its behavior against L1, L0 and
each component interface. Admission has its own finite decision check.

| Responsibility                                              | Owned state or decision                                                                                 | Input and guarantee at the boundary                                                                                                                                                         |
| ----------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [Deployment admission](docs/models/DeploymentAdmission.tla) | Stateless caller and request decisions                                                                  | Takes an authenticated identity classification, request and reviewed inputs. Only the dedicated protected job and exact target, bundle, revision and configuration combination qualify.     |
| [Deployer](docs/models/DeployerSteps.tla)                   | Per-call admission, pinned version, addressed command, lost response and success record                 | Accepts correlated upload and activation replies. Emits a command to the fixed Broker and records the result of that call. The verifier and reviewed-input source are trusted dependencies. |
| [Broker deployment surface](../r2-oidc-broker/README.md)    | Cloudflare owns version contents and the selected version. The operator identifies known-good versions. | Upload returns a version. Activating an uploaded version produces a deployment ID. The operator can restore an eligible known-good version independently of the deployment job.             |

The [model decision](docs/adr/0001-broker-update.md) traces these boundaries to
owner constraints and explains recovery with an outstanding command. The [check
matrix](docs/models/README.md) gives the projection on each edge, finite bounds,
reproduction commands and counterexamples.
