# Use the GitHub Environment to approve Broker deployments

## Decision

GitHub Environment approval is the single human decision for a routine
Broker deployment. GitHub controls when the deployment job can run. If the
Environment permits an administrator to bypass its rules, that is a separate
administrator break-glass action in GitHub. The Deployer trusts the
platform's admission decision in either case. It relies on GitHub's signed job identity
for admission and GitHub's artifact service for the candidate digest. The existing
[R2 APT workflow][release-workflow] already prepares artifacts and passes
immutable artifact IDs to an Environment-gated job. This design reuses that
pattern with a dedicated deployment identity. [GitHub Environment rules][environments].

The [deployment contract][contract] also promises to reject a request whose
bytes differ from the reviewed bundle. The OIDC token identifies the run and
source revision. GitHub stores the digest of the prepared file with the
artifact. They answer two different questions about the same deployment.

## From preparation to activation

1. **Prepare.** A dedicated workflow, proposed as
   `.github/workflows/r2-oidc-broker-deploy.yml`, is dispatched on protected
   `main`. Its `prepare` job builds the single Worker module from the run's
   exact Git SHA. It uploads the file as `broker-v1-<profile-sha256>.mjs` with
   `archive: false` and replacement disabled. The filename identifies the
   Broker deployment profile. With the repository's pinned upload action,
   the artifact name is the basename and its digest covers the raw file.
   The preparation summary shows the revision, profile fingerprint, artifact
   ID and digest before the deployment job asks for approval. The Cloudflare
   module remains named `broker-v1.mjs`. [Pinned upload action][upload].
2. **Approve and send.** The `deploy` job depends on `prepare` and references
   a dedicated GitHub Environment, proposed as `r2-oidc-broker-deploy`, with
   required reviewers and the protected branch restriction. GitHub owns this
   decision. Once released, the job downloads the prepared artifact by its
   immutable ID with digest mismatch treated as an error, obtains its Deployer
   audience token, and sends the source revision and those exact bytes to
   `POST /v1/deployments`. Only this job in the trusted workflow receives
   `id-token: write`. The job never receives the Cloudflare credential.
3. **Admit.** The Deployer checks the token using the [existing trust
   policy][auth]. It binds the trusted repository IDs, deployment
   workflow/ref and Environment to the signed `sha` and `run_id`. The body
   revision must equal that SHA. From the fixed repository and authenticated
   run ID it reads the metadata for the artifact whose name contains the
   fingerprint computed from its fixed profile. It
   accepts one unexpired record for that run and revision with a SHA-256
   digest equal to the hash of the decoded request bytes. GitHub documents
   run-scoped artifact metadata for public repositories with anonymous read
   access. This design needs only that metadata from GitHub. [OIDC claims][oidc],
   [workflow run artifacts API][artifacts] and [artifact response schema][schema].
4. **Activate and report.** The Deployer uploads those admitted bytes using
   the administrator's fixed target and settings. It pins the returned
   Worker version in this call, requests a deployment containing only that
   version at 100%, and confirms that exact allocation for the returned
   deployment ID. When the create response supplies only an ID, the adapter
   reads that deployment by ID. Only then does it return the revision,
   version ID and deployment ID. The job records the receipt alongside its
   GitHub run and candidate. Edge propagation can continue after confirmation.
   [Cloudflare deployment lookup][deployment].

## Component boundaries

| Owner                           | Input and output                                                                                                               | State and semantic mapping                                                                                                                                                                            |
| ------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GitHub workflow and Environment | Source SHA → immutable candidate → approved job with an OIDC token                                                             | GitHub owns the run, artifact and approval. The protected workflow is the sole producer of the reserved candidate. It supplies the reviewed inputs assumed by `DeploymentAdmission`.                  |
| Job identity verifier           | Bearer token and configured trust policy → authenticated repository, run and source SHA, or rejection                          | Uses GitHub's trusted keys and the claim requirements of `DeploymentCaller`. Only the configured workflow job may request this identity.                                                              |
| Artifact lookup and admission   | Authenticated run, request bytes and fixed profile → admitted revision and exact bytes, or rejection                           | The GitHub adapter supplies the expected revision and digest. The comparison is a stateless decision corresponding to `ReviewedRequest`. The fixed profile supplies the target and approved settings. |
| Deployment coordinator          | Admitted input → confirmed receipt, definite failure or unknown outcome                                                        | Owns the uploaded version and activation result for the lifetime of this call. `DeployerSteps.BindUpload`, `Send`, `Confirm` and `LoseReply` specify the ordering.                                    |
| Cloudflare deployment adapter   | Fixed target, bundle and configuration → uploaded version. Pinned version → activation result for the corresponding deployment | It uses the Deployer-held credential. Cloudflare owns immutable versions, deployment IDs and routing. `BrokerInterface` and `BrokerVersions` describe that provider boundary.                         |

The verifier, admission decision, coordinator and Cloudflare adapter live
inside the Deployer Worker. The Broker is the deployment target. Its
credential-exchange handler is outside this design. The fixed profile names
the existing `three-r2-oidc-broker` and its approved configuration. A
materially different target or deployment configuration needs a distinct
profile identity so a Deployer using the new profile rejects candidates
prepared under the old profile. The
fingerprint covers the Cloudflare account, fixed Worker name, administrator's
profile revision and exact upload metadata. The administrator advances that
revision when a material change to an inherited binding's resource or
authority would not change the metadata. Cloudflare resolves inherited binding
values independently. The fingerprint cannot observe those changes or stop
an in-flight request. A request waiting for artifact metadata can still upload
after a profile change and inherit the newer binding values.

## Retry, failure and recovery

There is one prepared candidate for this profile per run. Initial preparation
creates the reserved artifact. Later attempts of that run reuse it, including
when only the deployment job is retried. If the original candidate has expired
or been deleted, preparation starts in a fresh run. Two independent calls
may deploy identical bytes. Each call can report only its own activation.

Malformed input, invalid identity and valid-but-unapproved requests use the
contract's 400, 401 and 403 outcomes respectively. A revision or digest
mismatch or a confirmed absence of an eligible candidate is a 403 before
upload. An unavailable metadata service yields 503 before the Deployer
contacts Cloudflare. A 503 after preliminary work also requires certainty
that this call cannot activate a version. After an activation
submission whose result is uncertain, the job records 504 or transport loss
as an unknown outcome. GitHub artifact lookup and Cloudflare requests have a
60-second deadline through response parsing; the deployment client waits up
to five minutes for the Deployer response and its body. After submission, a
timeout does not establish whether the outstanding activation completed.

Ordinary recovery is a reviewed forward fix. For an exceptional case the
administrator can correlate the non-secret run, revision, artifact and any
known provider IDs, or independently select a known-good version. Insufficient
correlation leaves the original call unknown. The
[update ADR](0001-broker-update.md) and [HTTP mapping][contract] define the
receipt and recovery guarantees. These are design obligations for a future
implementation.

[release-workflow]: ../../../../../../.github/workflows/workflow-delivery-v3-r2-apt-release.yml
[environments]: https://github.com/github/docs/blob/ae46c6db260490a6b8d738d65a011d901eb8899b/content/actions/reference/workflows-and-actions/deployments-and-environments.md#required-reviewers
[contract]: ../contracts/README.md#routine-deployment-and-administrator-recovery
[auth]: ../contracts/README.md#authentication-and-authority
[upload]: https://github.com/actions/upload-artifact/blob/cf430e030ddbb5b0abf93d22962f4752f3646cd9/action.yml
[oidc]: https://github.com/github/docs/blob/ae46c6db260490a6b8d738d65a011d901eb8899b/content/actions/reference/security/oidc.md
[artifacts]: https://docs.github.com/en/rest/actions/artifacts#list-workflow-run-artifacts
[schema]: https://github.com/github/rest-api-description/blob/66955801a9917d29d168d39beb707e788fcc4f12/descriptions/api.github.com/api.github.com.json
[deployment]: https://developers.cloudflare.com/api/workers/deployments/methods/get/
