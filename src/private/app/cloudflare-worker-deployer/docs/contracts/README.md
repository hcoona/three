# Worker HTTP contracts

Two private HTTPS operations serve two different GitHub Actions jobs. The
[deployment draft](openapi.yaml) belongs to the Deployer. The
[credential-exchange draft](../../../r2-oidc-broker/docs/contracts/openapi.yaml)
belongs to the Broker. The example origins use the reserved `.invalid`
domain. The [Wave](../../../../../../docs/delivery-wave.md#prepare-cloudflare-worker-deployer-and-r2-oidc-broker)
defines the work stage.

## Authentication and authority

A job requests a GitHub Actions OIDC identity token for the intended Worker
and sends it as `Authorization: Bearer <token>`. Grant `id-token: write` only
to the job that needs to request it. The permission allows obtaining a JWT.
The receiving Worker makes its own authorization decision. [GitHub OIDC
reference][github-oidc].

| Recipient | Exact audience                         | Authorized caller                           | Server-side authority                                                                                                     |
| --------- | -------------------------------------- | ------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| Deployer  | `urn:three:cloudflare-worker-deployer` | Dedicated protected deployment workflow job | Deployer-held Cloudflare token scoped to the one existing Broker. The Deployer fixes the target and configuration.        |
| Broker    | `urn:three:r2-oidc-broker`             | Dedicated protected publisher workflow job  | Broker-held R2 parent credential, one approved bucket, a ceiling on approved S3 operations, and a maximum child lifetime. |

Both verifiers pin the GitHub Actions issuer
(`https://token.actions.githubusercontent.com`), use its trusted discovery
and signing keys, enforce the configured signature algorithm allowlist, and
validate `iss`, the intended `aud`, `nbf` and `exp`. Accept the audience as
a string or a singleton array containing the one expected value. Reject an
extra audience. Check the exact trusted repository and owner IDs, protected
environment subject and workflow/ref allowed for that recipient. For a reusable
privileged workflow also bind the trusted `job_workflow_ref` and its approved
revision. The subject is configured for the repository's actual GitHub
subject format. Environment protection rules and control of which job may
request the token are responsibilities of the GitHub workflow owner. Jobs
with identical signed claims cannot be distinguished by a display name.
[GitHub claims and subject formats][github-oidc] and [JWT validation BCP][jwt-bcp].

An absent, invalid, expired or wrong-audience token yields HTTP 401. A valid
token for the recipient whose principal lacks the required role yields 403.
For a missing token the 401 carries a Bearer realm challenge and an empty
JSON object. For an invalid token the challenge also carries
`error="invalid_token"`. The 403 challenge uses `insufficient_scope`.
If a dependency failure prevents verification, fail closed. Keep raw OIDC
tokens, parent secrets and child credentials out of logs, errors and recovery
evidence. This contract assumes authenticated TLS all the way to the Worker.
[Bearer-token security][bearer].

## Routine deployment and administrator recovery

`POST /v1/deployments` is a low-frequency roll-forward operation. The
caller supplies a full Git revision and the exact bytes of a single
prebundled UTF-8 JavaScript module in standard padded base64. The Deployer
hashes the decoded bytes with SHA-256. It matches the revision, digest
and server-fixed configuration against independently trusted review data
before uploading. The HTTP caller cannot provide the review evidence,
target or Worker configuration in this payload. GitHub Environment approval
releases the deployment job. The [deployment component design](../adr/0002-protected-deployment-components.md)
binds that job to the immutable candidate prepared in its GitHub Actions run.

The target Worker resource must already exist, but it need not have a selected
version. Before the first activation there is no previous version to restore.
A successful activation does not by itself designate a known-good version;
that is a separate administrator decision.

The caller needs one positive receipt. Its source revision, Worker version
ID and deployment ID describe the same confirmed activation. The Deployer
submits and confirms a control-plane deployment containing exactly one
entry, the reviewed version at 100%. The same one-entry allocation applies
when an administrator selects a bootstrap release or restores a version.
Cloudflare permits overrides
for zero-percent entries in deployments that list multiple versions.
Retained versions belong in history. [Cloudflare version overrides][overrides].
Edge propagation can continue after confirmation. An upload
alone cannot produce that receipt. A later version might already be
selected by the time the caller receives it. A lost reply leaves the caller
uncertain even when activation ultimately succeeds.

One deployment job at a time is the normal operating pattern. Each accepted
call can finish independently. The API offers no ordering across callers,
deduplication, fence for an outstanding command or automatic rollback. A
subsequent deliberate call is a new forward deployment. For a bad release
the routine recovery is a new reviewed fix. If the deployment record is
ambiguous and matters for recovery, first use available non-secret evidence.
The administrator can inspect provider version and deployment IDs. Identifying
this call and its Git revision also requires a trusted, non-secret binding
between the call, revision and provider evidence. Two calls can use identical
bytes. If the binding is missing, record the original outcome as unknown.
The administrator can still use the independent break-glass recovery path
in [#2351][deployer-issue], including selecting a known-good Broker version.
The deployment job receives no rollback operation or admin token.

## Publisher exchange

`POST /v1/credentials` requests one named bucket, one entire object permission
preset and an integral TTL in seconds. Only a request within the serving
Broker policy and the R2 parent's permissions qualifies. The bucket must
match exactly. Compare every operation in the requested preset with the
reviewed set of operations and the parent permissions. A ceiling covering
the whole read-write group also permits a read-only request when the parent
covers the read-only group. Check the TTL cap independently. Decline an
excessive request without silently widening or narrowing it. An unknown
preset, such as a request for `PutObject` alone, is an invalid v1 payload.
A recognized preset which policy excludes yields 403.

Configure the parent as narrowly as the job permits. Production approval
must identify the whole permission group actually required. Cloudflare's
[R2 guide][r2-temp] says explicit S3 actions require local signing and
hosted support is forthcoming. Its [API reference][r2-api] documents
action lists for hosted issuance. Both sources document permission presets.
The v1 Broker uses the two modeled object presets. A job approved only for `PutObject` cannot receive the broader
object-read-write preset. A read-only parent
limits even a write-capable serving policy. A missing approval grants no
access. Set the policy TTL to the shortest duration that covers one intended
transfer. The fixture uses 900 seconds as an example cap. The documented
provider limit is seven days. Neither value grants a production lifetime or
selects a production bucket. [R2 scoping and TTL guidance][r2-temp] and
[Temporary Credentials API][r2-api].

The Broker pins policy at request dispatch and rechecks the identity
deadline immediately before submitting the order. R2 can complete a valid
order after the OIDC token expires. The child has its own TTL beginning at
provider issuance. A successful response contains only the child's access
key ID, secret access key and session token, with `Cache-Control: no-store`.
The child must be unexpired when the Broker commits the HTTP 200. With only
the triple available, the Broker commits success only while the elapsed
time since provider submission is below the requested TTL. Otherwise it
discards the child and reports an uncertain outcome. The caller counts
elapsed time from the start of its own request and discards a late response
once the TTL has elapsed. Network transit consumes part of that window.
These conservative deadlines avoid relying on an exact provider expiry.
The publisher uses the child directly against R2.

The modeled publisher port is the production Broker origin. The
administrator's fixed configuration must disable Broker Version URLs and
their aliases, or prevent publisher calls from reaching those routes, before
exposing the exchange. This applies to uploaded and retained versions.
Cloudflare documents that Version URLs can run the version with its existing
production resources independently of activation. The joint model treats
this isolation as a routing assumption. [Cloudflare Version URLs][version-urls].

A release change permits an exchange already in flight to complete under its
pinned policy. A client losing the response may have an unseen issued child.
A deliberate retry may obtain another one. Changing the Broker version
does not promise revocation of previously issued children. Any exceptional
credential incident requiring privileged action belongs to the administrator.

## Correspondence with TLA+

| Engineering observation                          | Model projection                                                                                 | What can be checked                                                                                                                                                                   |
| ------------------------------------------------ | ------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Deployment identity and reviewed bytes           | `DeploymentCaller`, `ReviewedRequest` in `DeploymentAdmission`                                   | Map the exact bytes by their independently reviewed digest and the Git ID by the reviewed revision. Check role, target and fixed configuration before upload.                         |
| Deployment HTTP 200                              | `BrokerUpdate.Confirm`, `ReceiptFor`, `ReportedActivations`                                      | The three wire fields identify the activation for this call. Call identity is transport correlation.                                                                                  |
| Timeout or deployment outcome unknown            | `DeployerSteps.LoseReply` and `WorkerUpdateComposition.Activate`                                 | A command can apply after the timeout. An absent response cannot establish either activation or cancellation.                                                                         |
| Exchange scope and caller                        | `PublisherAt`, `ChoosePreset`, `ExchangeContract.Submit`                                         | A wire preset maps to its entire group and seconds map to elapsed time. The serving Broker's policy and the R2 parent scope bound the request.                                        |
| Exchange HTTP 200                                | `ExchangeContract.Issue` then `Deliver` for the same call                                        | The returned triple represents a temporary child issued for this order. Its secret bytes stay opaque in TLA+. The parent, policy pin and model clock are never response fields.       |
| Malformed input or authorization failure         | Wire rejection before admission, or `Refuse` before issuance                                     | HTTP 400 handles malformed or unrepresentable input. The HTTP 401/403 split distinguishes token validation from authority. A pre-admission rejection can stutter in the public model. |
| Definite dependency failure or uncertain outcome | Update steps before activation, or exchange stuttering followed by the observed provider outcome | HTTP 503 requires evidence that the effect did not occur and cannot still occur. An ambiguous submission yields 504 or transport loss.                                                |
| Release at credential dispatch                   | `WorkerFederation.DispatchFrom` with the edge release                                            | Updates travel via the Cloudflare control plane. The publisher uses the Broker's separate HTTP boundary. Edge routing, including delayed propagation, stays in the composition model. |

The protected effects above are Broker activation and R2 child issuance.
An exchange that closes with a 504 before R2 answers can stutter in
`ExchangeContract` at that instant. The provider can refuse the order, leave
it outstanding, or mint a child whose response is lost (`Issue`, then
`Lose`). A closed HTTP call can never subsequently commit a 200. If the
Broker already committed a 200 before a transport failure, the model can
observe `Deliver` and the caller can still miss the response. A known or
still-possible issue excludes a definite-no-effect 503. For deployment,
uploading a version without activating it can precede a 503.
Retrying a 503 may repeat preliminary work. Retrying an unknown operation
creates another attempt. These drafts add neither a client polling endpoint
nor a cross-service transaction. The [update ADR][update-adr] and [exchange
ADR][exchange-adr] retain the rationale and recovery witnesses.

## Reproduce the checks

From the repository root run the example checker and the normal deployment
configuration. The last invocation intentionally produces the named
`NoApplyAfterLostReply` counterexample.

```sh
mise exec -- uv run --script src/private/app/cloudflare-worker-deployer/docs/contracts/check_examples.py
m=src/private/app/cloudflare-worker-deployer/docs/models
mise run tla:tlc -- -workers 1 -fp 0 -config "$m/ForwardOnly.cfg" "$m/WorkerUpdateComposition.tla"
mise run tla:tlc -- -workers 1 -fp 0 -config "$m/ForwardUnknown.cfg" "$m/WorkerUpdateComposition.tla"
```

The checker validates both OpenAPI 3.1.1 documents, their request/response
body and response header examples and the rejected shapes in `x-invalid-examples`. It projects
the named HTTP examples using a [synthetic review record, activation and
policy fixture](examples.json), then evaluates the existing model decisions
and checks the deployment receipt and the returned child against the issuer's
independent call, bucket, permission and lifetime record in TLC. The eleven fixture cases include a read-only request under a read-write ceiling, changed bytes,
a crossed audience, an unprotected publisher, allowed and denied presets,
the wrong bucket and an excessive TTL. One fixture tick stands for 450
seconds. Production durations need only be integral seconds. The example
bytes are inert module text accepted by the fixture. The provider identities
and child values are synthetic.

The one-call roll-forward model explored 24 states. The timeout witness
shows the platform activating the outstanding command after the caller lost
its response. The [broader model suite][model-checks] continues to exercise
overlap, administrator recovery and the joint exchange path. These checks
establish the documented finite decisions and model histories. A future
Worker implementation will need real verifier tests, validation of reviewed
artifact provenance and boundary traces for provider results and errors.

[github-oidc]: https://github.com/github/docs/blob/ae46c6db260490a6b8d738d65a011d901eb8899b/content/actions/reference/security/oidc.md
[jwt-bcp]: https://www.rfc-editor.org/rfc/rfc8725
[bearer]: https://www.rfc-editor.org/rfc/rfc6750
[r2-temp]: https://github.com/cloudflare/cloudflare-docs/blob/9849621b82009740ec8458ee720b6e94f949b787/src/content/docs/r2/api/s3/temporary-credentials.mdx
[r2-api]: https://developers.cloudflare.com/api/r2/temporary-credentials/methods/create/
[deployer-issue]: https://github.com/hcoona/three/issues/2351
[update-adr]: ../adr/0001-broker-update.md
[exchange-adr]: ../../../r2-oidc-broker/docs/adr/0001-publisher-exchange.md
[overrides]: https://github.com/cloudflare/cloudflare-docs/blob/9849621b82009740ec8458ee720b6e94f949b787/src/content/docs/workers/versions-and-deployments/version-overrides.mdx
[version-urls]: https://github.com/cloudflare/cloudflare-docs/blob/9849621b82009740ec8458ee720b6e94f949b787/src/content/docs/workers/versions-and-deployments/version-urls.mdx
[model-checks]: ../../../r2-oidc-broker/docs/models/README.md
