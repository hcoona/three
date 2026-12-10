# Cloudflare Worker Deployer

The first milestone for [the Deployer](https://github.com/hcoona/three/issues/2351)
and [the R2 OIDC Broker](../r2-oidc-broker/README.md) is an initial reviewed
deployment and a later update to one provisioned Worker. A protected deployment
job supplies a source revision and bundle. A successful result identifies that
revision, the Worker version and the deployment that activated it. The
administrator can designate and restore a known-good version after one exists.
The [Delivery Wave](../../../../docs/delivery-wave.md#prepare-cloudflare-worker-deployer-and-r2-oidc-broker)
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

## Build and local verification

From the repository root, install the locked Node dependencies, build both
Workers and run the local boundary tests.

```sh
mise exec -- pnpm --filter @hcoona/cloudflare-worker-deployer... install --frozen-lockfile
mise exec -- pnpm --filter @hcoona/cloudflare-worker-deployer build
mise exec -- pnpm --filter @hcoona/cloudflare-worker-deployer test
mise exec -- uv run --script src/private/app/cloudflare-worker-deployer/docs/contracts/check-implementation.py
```

The build produces `dist/deployer.mjs` and `dist/broker-v1.mjs` inside this
project. The Broker currently responds with HTTP 503 to credential-exchange
requests. The repository's [deployment workflow](../../../../.github/workflows/r2-oidc-broker-deploy.yml)
builds a candidate before a protected GitHub Environment releases the deploy
job. It binds the candidate to a Broker configuration fingerprint and shows
that fingerprint and the candidate digest in the preparation summary. The
repository Node CI group runs the build and tests using synthetic dependencies.
The final command also runs TLC against the actual responses for the three
deployment examples. Its mutation controls check that the model rejects an
unrelated receipt and disabled artifact-digest checking.

## Implementation and model

The [Worker implementation](src/index.js) keeps each deployment's state in
one call. Its main decisions and provider interactions correspond to the model
as follows.

| Model action or decision              | Implementation                                                                                                                                     |
| ------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `DeploymentCaller` and `Authenticate` | `verifyGithubToken` verifies the issuer, audience and token; `admittedIdentity` checks the dedicated repository, workflow, Environment and run.    |
| `ReviewedRequest` and `Authorize`     | The request handler matches the revision to the signed SHA; `approvedArtifact` checks the run's digest and profile against the bytes and settings. |
| `BindUpload`                          | `deploy` keeps the version ID returned by this call's Cloudflare upload.                                                                           |
| `Send`                                | `deploy` submits that version to the fixed Broker as the sole 100% allocation.                                                                     |
| `Confirm`                             | `deploymentMatches` checks the deployment response or lookup; the [client](scripts/deploy.mjs) validates and records the returned receipt.         |
| `LoseReply`                           | `unknown` or the client reports an uncertain outcome when an activation or its receipt may have been lost.                                         |

Cloudflare owns the version store and activation represented by
`BrokerInterface`; the bootstrap Broker does not implement that platform
interface itself. The finite TLC checks and local tests provide bounded
evidence, not a proof that the Worker refines the model.
The client can also lose its connection before any activation is sent; that
uncertain outcome leaves the modeled deployment state unchanged.
The two Cloudflare write requests do not follow redirects: an upload redirect
cannot activate a version, and an activation redirect has an unknown outcome.

## Deployment configuration

An administrator provisions the Broker Worker resource and bootstraps the
Deployer with its bindings. The Broker resource need not have a selected
version before the Deployer's first deployment. The Deployer-held
`CLOUDFLARE_API_TOKEN` is a secret scoped to the Broker with the Individual
Workers Editor role. The Deployer takes these additional server-side values.

| Binding                                   | Purpose                                                                                                                                               |
| ----------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| `CLOUDFLARE_ACCOUNT_ID`                   | The 32-character Cloudflare account ID containing the Broker.                                                                                         |
| `GITHUB_OWNER`, `GITHUB_REPO`             | The trusted public repository owner and name used for artifact metadata lookup.                                                                       |
| `GITHUB_OWNER_ID`, `GITHUB_REPOSITORY_ID` | The corresponding GitHub numeric identifiers, represented as strings.                                                                                 |
| `GITHUB_WORKFLOW_REF`                     | Exact deployment workflow ref, such as `hcoona/three/.github/workflows/r2-oidc-broker-deploy.yml@refs/heads/main`.                                    |
| `GITHUB_SUBJECT`                          | Exact GitHub OIDC subject for the protected `r2-oidc-broker-deploy` Environment, using the repository's configured subject format.                    |
| `BROKER_PROFILE_REVISION`                 | Administrator-managed, non-secret revision of the Broker's deployment profile.                                                                        |
| `BROKER_CONFIG_JSON`                      | Approved Cloudflare version configuration as a JSON object, including `compatibility_date`. The Deployer supplies the module and fixed Broker target. |

Configure `CLOUDFLARE_WORKER_DEPLOYER_URL` as the HTTPS origin in the protected
GitHub Environment. Configure its required reviewers and branch restriction in
GitHub. Set the repository variable `CLOUDFLARE_BROKER_PROFILE_SHA256` to the
profile fingerprint computed from the Deployer's account, profile revision
and exact `BROKER_CONFIG_JSON`. With those three non-secret values in the local
environment, calculate the lowercase fingerprint as follows:

```sh
mise exec -- node src/private/app/cloudflare-worker-deployer/scripts/profile-digest.mjs
```

The candidate's immutable artifact name contains this fingerprint. The
Deployer computes it from its own settings before looking up the run artifact.
A candidate prepared for another profile is rejected before upload. Update
the fingerprint and start a fresh run when the profile changes. The fingerprint
is visible in artifact metadata; keep secret values in inherited bindings
instead of the metadata profile. By default, Cloudflare resolves inherited
bindings from the most recently uploaded version, so the fingerprint does not detect
independent changes to their values. The trusted administrator advances
`BROKER_PROFILE_REVISION` for a material change to a bound resource or its
authority; an equivalent secret rotation need not change it. This coordination
does not stop an in-flight request. A request waiting for artifact metadata
can still upload after the change and inherit the newer binding values.

An older-profile request can also upload after a profile change and become
the source for a later upload using the default `latest` inheritance. The
later upload fails if a required inherited binding is missing, but its profile
fingerprint does not detect a different resource that is successfully inherited.
When handling a material binding change or an uncertain upload, the
administrator can set `version_id` on the affected `inherit` bindings in
`BROKER_CONFIG_JSON` to a known version with the intended bindings, update the
profile fingerprint, and prepare a fresh run. This does not cancel outstanding
uploads or activations; the administrator handles their outcomes independently.
After rotating a Worker secret stored in a pinned version, the pin still refers
to the earlier value. Advance each affected pin to a version with the rotated
value, or remove the pin if the default source is acceptable, and refresh the
fingerprint for a fresh run.

Broker Version URLs and aliases must be disabled or inaccessible to publisher
calls, as specified by the [HTTP mapping](docs/contracts/README.md). The current
[hosted verification protocol](docs/hosted-verification.md) and its
[consumption ledger](docs/hosted-verification-ledger.md) describe the earlier
baseline-first procedure. Do not use that procedure for the first-deployment
path; the Delivery Wave requires independently reviewed updates to both records
to be accepted before hosted effects on that path.

The Deployer uses Cloudflare's [Create Worker Version API][upload-api] with
`deploy=false`, followed by its [deployment API][deploy-api]. The first call
maps to `BrokerInterface.Upload`; only the second can activate the returned
version. Cloudflare documents that the Version API rejects an
[unresolvable inherited binding][inherit-errors]. Local substitutes check the
request and response shape; real provider behavior remains to be verified
during the hosted stage.

[upload-api]: https://developers.cloudflare.com/api/workers/versions/methods/create/
[deploy-api]: https://developers.cloudflare.com/api/workers/deployments/methods/create/
[inherit-errors]: https://developers.cloudflare.com/workers/observability/errors/#inherit-binding-errors-10057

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
each component interface, including an initial deployment with no selected or
known-good version. Admission has its own finite decision check. Provisioning
the Worker and issuing its scoped token are outside these model checks.

| Responsibility                                              | Owned state or decision                                                                                 | Input and guarantee at the boundary                                                                                                                                                         |
| ----------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [Deployment admission](docs/models/DeploymentAdmission.tla) | Stateless caller and request decisions                                                                  | Takes an authenticated identity classification, request and reviewed inputs. Only the dedicated protected job and exact target, bundle, revision and configuration combination qualify.     |
| [Deployer](docs/models/DeployerSteps.tla)                   | Per-call admission, pinned version, addressed command, lost response and success record                 | Accepts correlated upload and activation replies. Emits a command to the fixed Broker and records the result of that call. The verifier and reviewed-input source are trusted dependencies. |
| [Broker deployment surface](../r2-oidc-broker/README.md)    | Cloudflare owns version contents and the selected version. The operator identifies known-good versions. | Upload returns a version. Activating an uploaded version produces a deployment ID. The operator can restore an eligible known-good version independently of the deployment job.             |

The [model decision](docs/adr/0001-broker-update.md) traces these boundaries to
owner constraints and explains recovery with an outstanding command. The [check
matrix](docs/models/README.md) gives the projection on each edge, finite bounds,
reproduction commands and counterexamples.
