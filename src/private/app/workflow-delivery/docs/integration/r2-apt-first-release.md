# First Broker-backed R2 APT release: operation and evidence protocol

This protocol covers the first `cf-ddns-updater` release to the dedicated R2
APT repository in [#1841](https://github.com/hcoona/three/issues/1841) and the
live R2 assumptions in [#2299](https://github.com/hcoona/three/issues/2299).
It is a procedure, not an effect or release grant. Before the first covered external,
credentialed or persistent effect, an applicable
[Delivery Wave](../../../../../../docs/delivery-wave.md) entry and this
independently reviewed protocol must both be accepted on `main`. Confirm and
record the accepted revision containing the matching Broker implementation,
protected APT caller and updated integration plan before the first effect. The
owner must instruct the specific release dispatch and approve the APT
publication Environment. The owner or their explicitly delegated reviewer
must approve each intermediate protected Broker deployment. The
[integration plan](r2-apt-plan.md) owns the release and trust contracts.

## Scope and starting state

Use only the Cloudflare account and Azure session and Key Vault identified in
the private, gitignored root `AGENTS.local.md`, a new repository-only R2
bucket, `https://apt.shuaizhang.cc/`, and the repository's protected R2 APT
Environment. Confirm the account, zone,
vault and existing resources before changing them. Do not replace a pre-existing
hostname, bucket, secret, identity, cache rule or client configuration. Stop
and report an unexpected conflict or a missing capability. Secret names and
the exact Environment inputs are specified by the integration plan; private
account identifiers, vault names, credentials and local paths do not belong in
public evidence.

The first upstream version must be stable and newer than `1.1.0`. Record the
exact `main` revision and three prepared Debian versions and SHA-256 digests.
The intended client checks use separate disposable `amd64` containers for
Debian 13, Ubuntu 24.04 and Ubuntu 26.04 through the existing `wslc` runtime.
Stop if it is unavailable rather than installing a host container runtime.
The checks do not install packages or configure services in the owner's daily
WSL distribution, use a real Cloudflare DNS token, or enable a host timer.
Record each image's digest and
tool version; a container that does not boot systemd cannot establish runtime
systemd behavior.

Before starting, establish the [consumption ledger](r2-apt-first-release-ledger.md), charge a
start before issuing an effect, and retain partial, failed, ambiguous and
cleanup attempts. Stop if the remaining budget or outcome is unknown. Record
the planned scope, non-secret request identities, timestamps and sanitized
outcomes in the retained evidence; never record credential values or raw
private diagnostics. Reserve and reconcile cumulative incremental charges
against the Wave ceiling, including incurred and committed usage and a
conservative bound for unbilled or in-flight operations. Stop if the cost or
balance cannot be bounded. Reconcile an ambiguous administrative or probe
effect before any new independent mutation. Charge parent token mutations
against the provisioning ceiling separately from object operations. The single
release dispatch may invoke the native publisher once per needed suite,
sequentially. Its internal
conditional reconciliation remains within each invocation; a failed or
ambiguous invocation stops subsequent suites.

## Bind the configured GitHub subjects

Read the repository's OIDC subject settings and cross-check the repository
and owner IDs against GitHub. The default claim is immutable when
`use_immutable_subject` is true even when `use_default` is also true. Use
the [configured immutable prefix][github-subject] for the exact protected
Environment of each existing identity.

| Binding                                     | Exact GitHub subject                                                          |
| ------------------------------------------- | ----------------------------------------------------------------------------- |
| Existing Worker Deployer caller             | `repo:hcoona@712433/three@1102295886:environment:r2-oidc-broker-deploy`       |
| Existing Broker publisher caller            | `repo:hcoona@712433/three@1102295886:environment:workflow-delivery-v3-r2-apt` |
| Existing Azure signing publisher federation | `repo:hcoona@712433/three@1102295886:environment:workflow-delivery-v3-r2-apt` |

Preserve the existing exact workflow, branch, Environment protections,
audiences, principals and access grants. Read back the Deployer subject
and fingerprint before the diagnostic. Read back the Broker subject and
the sole Azure federated credential before the Official exchange. Apply
the Azure update through the existing OIDC AzureResources production
pipeline after What-If identifies the intended subject change. Stop if
the deployment would apply an unrelated effective change. Retain the same signing
identity, two secret-scoped grants and issuer. Do not add the previous
subject as a compatibility binding or change the GitHub repository settings.

## Provision and establish trust

1. Create the dedicated bucket in the default R2 jurisdiction and attach the
   designated custom domain. Stop if a different jurisdiction is observed.
   The probe and publisher both use the default account S3 endpoint. Set
   rules restricted to that hostname and the publisher paths: serve
   `dists/*/InRelease` fresh; permit caching successful immutable By-Hash and
   pool objects; and give their 404 responses zero cache TTL. Do not change
   other hostnames or replace unrelated rules. Record the observed settings.
2. Generate one dedicated passphrase-protected OpenPGP signing identity and
   a revocation certificate in a private temporary GnuPG home. Store the
   exported private key, passphrase and revocation certificate in the owner's
   Key Vault; never place them in source, artifacts, shell traces or logs.
   Verify the downloaded key signs and the separately exported public key
   verifies. Destroy temporary secret material after use.
3. Publish the public key and full fingerprint through the owner-controlled
   source repository, independently of the R2 endpoint. The public guide must
   identify both before use. Configure the matching reviewed public key and
   fingerprint as repository variables `APT_SIGNING_PUBLIC_KEY` and
   `APT_SIGNING_FINGERPRINT`, and the target as `APT_R2_ACCOUNT_ID` and
   `APT_R2_BUCKET`. The workflow derives its target binding from those last
   two variables. Use an Azure OIDC
   identity restricted to the protected GitHub Environment and secret reads;
   configure that Environment for `main` and owner approval. Confirm that its
   secret access does not extend to unrelated vault secrets.
4. Identify the designated bucket and the current Broker and Deployer
   deployments. Verify the serving Broker fails closed and confirm the exact
   identifier and current state of the previously charged unbound parent.
   If it is active, reserve and submit its revocation. Confirm revocation,
   expiry or other definitive inactivity before creating the replacement.
   At most one live parent may exist. Issue one account R2 API token with Object Read & Write for
   the designated bucket only. Verify the scope and expiry before use.
   Derive the S3 secret in the isolated operator session. After setup retain
   the secret only in the Broker binding and retain the token identifier privately.
   Keep raw issuance material out of GitHub, the Deployer, Azure and logs. Stop
   on an uncertain write or an unverified parent scope.
5. Use the reviewed Broker signing format in the isolated operator session.
   Use the local path from the [signing ADR][local-adr] with exactly
   `GetObject` and `PutObject`; omit the preset and path claims. Check the
   signed expiration and confirm the bucket contains no published objects.
   Confine requests to the four synthetic keys. Use the separate operator
   session for cleanup. The probe verifies effective R2 scope and behavior.
   The first Official job must obtain its own session from the deployed
   Broker before any production write.

## Live R2 and public cache probe

Use a fresh random probe identifier, synthetic non-secret bytes and four exact
object keys: one under a non-package probe prefix for conditional-write checks,
one synthetic suite's `dists/<probe>/InRelease`, one synthetic suite's
`dists/<probe>/main/binary-amd64/by-hash/SHA256/<digest>`, and one probe object
ending in `.deb` under `pool/`. The latter three must match the production cache
rules, and none may overwrite an actual suite, pool object or signed index.
Treat every probe object as publicly readable. Use and record the publisher's
object metadata:
`Cache-Control: no-store` and `Content-Type: text/plain` for the pointer;
`Cache-Control: public, max-age=31536000, immutable` and
`Content-Type: application/octet-stream` for the By-Hash object; the same cache
control and `Content-Type: application/vnd.debian.binary-package` for the pool
object. Disable automatic retries in the probe client and transport so every
mutating request is charged before it is sent; stop if that cannot be
established. Keep a sanitized ledger of each attempted mutation, including
its cleanup reserve.

1. With the action-scoped child at the S3 origin, race two different bodies to
   the absent conditional key using `If-None-Match: *`. Require exactly one
   success and a read matching the winner; retain its ETag A. Replace the
   object with different bytes using
   `If-Match: A`, read its ETag B and require B differs from A. Attempt another
   replacement with stale `If-Match: A`: require a precondition failure and
   the B bytes unchanged. Race two further different replacements using
   `If-Match: B`; require exactly one success and a read matching the winner.
   For each race, the other request must return 412; if it returns a definitive
   429 instead, wait at least one second after the winner's successful response
   and charge one follow-up in the same batch with the original condition,
   requiring 412 and unchanged winner bytes. Do not replay an ambiguous
   request. Space subsequent stages
   and cleanup to respect
   [R2's same-key write limit](https://developers.cloudflare.com/r2/platform/limits/).
   Record statuses, ETags and digests. An absent read alone does not settle an
   in-flight ambiguous write.
2. For each By-Hash and pool probe path, first GET the absent public URL, put
   the object at the origin with the child, and GET the identical public URL
   without a cache buster. Require a 404 followed by 200 and the expected digest. Record
   response times, statuses, cache headers and observed edge when available.
   GET the existing pool probe through the action-scoped session as a positive
   control and require the expected digest. After waiting at least one second
   from its successful creation, attempt the charged delete on that synthetic
   key and require `AccessDenied`; GET it again through the same
   session and require the same digest. Send a read-only `ListObjectsV2`
   request with the exact probe key as the prefix and require `AccessDenied`.
   In case of unexpected success, discard the response body without logging
   object names and stop the probes.
   If deletion unexpectedly succeeds, record that probe key as deleted, do not
   delete it again, and stop new probes;
   clean other known keys as described below. Never test a production key.
3. With the child, GET the independently known-absent synthetic release pointer
   at the S3 origin. Require a 404 with an error code the publisher recognizes
   as absence (`NoSuchKey` or `NotFound`). Stop on 403 or an uncertain result.
   A missing key is part of the first publication journey. GET the same absent
   pointer at the public endpoint and require 404. Put it at the
   origin, then GET the identical public URL without a cache buster and require
   200 and the expected digest. Overwrite it at the origin with different bytes
   and immediately GET the same public URL; require the new digest. Repeat
   public reads sufficiently to record the observed cache behavior without
   claiming coverage of every edge location.
4. Before cleanup, obtain a successful R2 read of an existing synthetic key
   with the probe child while it is valid. Repeat the signed read after its
   original expiration plus five seconds. Confirm the R2 HTTPS response Date
   is at or after that threshold and require an R2 credential rejection.
   A contemporaneous successful read using an unexpired exact-scope
   child must show the object still exists.
   If necessary, mint a separate short-lived child in the isolated session
   with the same exact claims apart from its time window. This check needs no
   extra object mutations.
5. On success, known failure or interruption, stop new probes and resolve any
   in-flight writes before cleanup. With known outcomes and reserved budget,
   delete only this run's known created probe keys and purge only their exact
   public URLs if cached. Charge and record each attempt and classify each key
   and URL as cleaned, retained or unknown. If a write outcome cannot be
   resolved or cleanup budget is insufficient, leave the affected object in
   place, record the uncertainty and stop. Do not guess or delete package
   objects, release pointers, the bucket or unrelated cache entries.

The [R2 consistency and caching documentation](https://developers.cloudflare.com/r2/reference/consistency/)
is the provider contract; this bounded run is evidence only for the observed
account, configuration, endpoints, edge locations and time.

## Protected artifact lookup diagnostic outcome

The [first protected attempt][clock-artifact-failure] returned Deployer HTTP
503 before a Broker upload was observed. Under the completed
[one-attempt diagnostic protocol][artifact-diagnostic-protocol], the
[instrumented protected deployment][artifact-diagnostic-run] reached the
credential-free artifact lookup and recorded the upstream observation for
the operator. The diagnostic result applies only to that invocation.
Readback confirmed that the Broker stayed on its private baseline and
neither route opened. The operator restored the prior Deployer version, confirmed its
settings and closed previews, and deleted the one-use decryption key.
The [running ledger][artifact-diagnostic-ledger] retains the accounted
attempts and restoration. Any change to credential handling requires a
separate decision.

## Verify hosted clock behavior

### Temporary artifact authentication closeout

The [temporary protected-run procedure](https://github.com/hcoona/three/blob/9f42630fbe8154dc92be6bb8b7c3adb6636c492e/src/private/app/workflow-delivery/docs/integration/r2-apt-first-release.md#temporary-authentication-for-two-protected-broker-runs)
has ended. The original token-free Deployer and its matching profile were restored. The workflow no longer sends the job token to the Deployer. The existing 120-attempt ceiling
and the running ledger continue to govern the remaining release work.

### Protected OIDC control closeout

Both scheduled controls were cancelled before any protected step because the
Deployer tracing setting could not be verified as enabled. The
[replacement run][protected-oidc-control] sent no probe. The original
Deployer settings were verified after restoration, and the Broker remained
private. The temporary workflow control has been removed. The running ledger
retains both enable and restoration batches for the
[reviewed trace protocol][protected-oidc-protocol].

### Temporary authentication for two protected Broker runs

This authorization covers a fresh pair of first attempts. Preserve all earlier
charges and use distinct operation identifiers. For the clock candidate and subsequent exchange candidate only, use the
existing deployment job's [job-scoped token][github-job-token]
with its current read permissions for the [artifact listing API][github-artifact-list].
Keep the OIDC admission policy, artifact digest and profile verification,
protected Environment, targets and permissions unchanged. The temporary input
is empty unless it carries the SHA-256 of the read-back Deployer HTTPS origin.
The runner matches the canonical origin against this immutable dispatch input
before requesting or sending credentials. No artifact token is sent on rerun.

Before dispatch, plan the two protected runs, both temporary Deployer
versions, final code removal with the correct profile, the Broker route and
configuration changes, and recovery within the existing running ledger and
cost ceiling. Use the reviewed guarded single-start operations for direct
writes; require sufficient headroom for the entire sequence and recovery.
For the clock and exchange separately, dispatch from the reviewed `main`
revision with temporary authentication enabled. Before the dispatch, reserve
one four-start batch covering one Deployer stage, one Deployer selection,
and one protected Broker upload and selection. Give each direct write its own
exclusive ledger-backed claim so an interrupted start cannot be replayed.
Keep the job held at its protected Environment while staging the temporary
Deployer with the exact first-attempt run ID. Reproduce the serving module
byte for byte and build only the reviewed Worker delta from that source.
Preserve the token-free original module for restoration.
For exchange, first finish clock verification, stage the Broker secret and
set the paired fingerprint to the reviewed exchange profile.

Verify the running and staged versions, exact per-run binding, inherited
Cloudflare secret references, configured HTTPS deployer origin, and existing
protected gate before selection and approval. Verify that Worker logs,
tracing, and previews do not capture or expose the temporary use. The request
carries the short-lived token in a separate header. The Deployer may use it
only after successful OIDC admission and exact run, attempt and source checks.
Send it once to the fixed HTTPS GitHub listing API for that run without
following redirects. At the serving compatibility date, use
[manual redirect handling][worker-redirects] and require HTTP 200 before
reading the listing. Test both success and redirect refusal under that
compatibility date with synthetic dependencies before staging. Keep it out of Cloudflare provider requests, Broker
configuration, logs, response, evidence and storage. On failed lookup, stop
before upload. The GitHub job token expires when the job ends.

After successful exchange deployment, stage and select the original Deployer
module with the verified exchange profile and existing inherited credentials.
Remove the temporary run binding, validator path and workflow input.
Verify the selected code and profile, then reopen the Broker primary route
under the exchange procedure. On a later route or exchange verification
failure, close the route and restore the private Broker baseline while
preserving the verified token-free Deployer and paired fingerprint.

If the sequence stops before verifying the final token-free Deployer and
fingerprint, including a failed clock check or final Deployer restoration,
cancel any unapproved dispatched run and confirm all dispatched runs are
terminal. Reconcile the
Broker while its route remains closed, restore the captured token-free
Deployer, and revert the temporary sources. If the GitHub profile
fingerprint was changed, restore it to the verified token-free Deployer's
profile before allowing another deployment. Reserve this dependent recovery
before changing the fingerprint. Retain only sanitized outcome and version
evidence.

### Clock measurements

Use only the existing Broker's primary `workers.dev` origin. Verify the
account, Worker and existing account subdomain through the named `cf` login.
Record the exact origin privately. Leave version previews disabled. Confirm
the deployment and account-wide Workers Free headroom before changing the route.
Reserve exact guarded request starts for enabling the origin, both protected
deployments, the diagnostic route disable, the final route enable and
recovery if needed. Keep the existing private
baseline recorded. Keep the $5 cost ceiling and 120-call provisioning ceiling.

Prepare the `clock-diagnostic` candidate from a reviewed `main` revision with
the existing protected deployment workflow. Bind only the exact
`BROKER_PUBLIC_ORIGIN` and a fresh high-entropy
`BROKER_CLOCK_DIAGNOSTIC_PATH` of the form `/clock-diagnostic/<32 hex digits>`.
Do not bind an R2 parent identifier, secret, REST bearer or any resource
binding. Verify the profile fingerprint and bundle digest in the protected
deployment summary. Verify the selected diagnostic revision and read back
its exact bindings and disabled preview settings before enabling the primary
route. The diagnostic invokes the same clock and signing
functions as the exchange with synthetic inputs. It returns only time
observations. The production exchange and all other paths return 404 in the
diagnostic revision.

Use four positive HTTPS GET samples and two negative controls. Verify the
operator UTC clock against an independent source with uncertainty at most
50 milliseconds. Use a monotonic timer for round-trip measurements. Disable
connection reuse and retries and capture UTC milliseconds just before sending
and after reading each response. Require HTTP 200, a round trip of at most
150 milliseconds and `before < capturedAt <= beforeReply < checkedAt`. Every
reported timestamp must fit the operator window with 50 milliseconds of
padding. Check that the TLS response Date agrees within its one-second
precision. Verify HTTP 404 on a different GET path and on an exchange-shaped
POST to `/v1/credentials`. Retain the observed offsets and redacted evidence.
These observations characterize the sampled deployment and do not establish
a platform-wide guarantee. The exchange allows a 250-millisecond margin at
both OIDC bounds and the child deadline. Stop if the time source or observed
interval cannot justify this margin. Check missing or stale observations and
delayed signing separately with local fault injection.

Disable the primary route immediately after the sample window on success,
failure or interruption. Verify the route is closed before changing the
profile or waiting for exchange approval. Restore the private baseline if
verification failed. Following success, remove the diagnostic path binding
and verify the exchange uses the same clock and signing source and Worker
compatibility date and flags as the diagnostic. Record both candidate hashes
and the matched settings. Keep the route closed throughout exchange staging
and deployment.

## Activate the Broker exchange

After the R2 and clock checks pass and cleanup is reconciled, attach the
parent S3 secret as `R2_PARENT_SECRET_ACCESS_KEY` in a non-serving version
of the existing Broker. Verify that the hosted exchange secret binding is absent. Keep the existing
serving deployment selected. Confirm the new version's identifier and secret
binding without reading or recording its value. Use the existing
[Deployer profile procedure][deployer-profile] to reference that binding from
the known source version. Keep the existing target, Deployer token, approved
deployment workflow identity and required reviewer. Set the profile
`R2_PARENT_ACCESS_KEY_ID` to the replacement parent identifier and verify
that it matches the newly staged secret binding. Update the paired GitHub
fingerprint with non-secret configuration and binding references only. Reconcile any outstanding deployment before changing the
profile and stop if the source version or inherited binding is uncertain.
For secret-bearing version and profile changes, use a reviewed client that
restricts requests to the expected Cloudflare origin and resource path, refuses
redirects and bounds physical request starts including transport replays.
Reserve those starts before submitting. Stop if the selected client cannot
provide those guarantees. The prior hosted protocol's control for its original
bootstrap endpoints does not authorize a new endpoint.

Prepare and deploy the reviewed `exchange` candidate on `main` through the existing
protected Broker workflow. Verify the run revision, artifact digest and profile
before protected approval by the owner or their explicitly delegated reviewer.
Reserve the maximum upload and activation request starts
under the Wave ceiling before dispatch, including permitted retries and
transport replays. Determine the reserve from the actual pinned deployment
implementation. Retain all charges from the earlier hosted attempt.
Record the selected Broker version and deployment receipt. Read back the
exchange settings and re-enable the primary route. Confirm the diagnostic
path returns 404 and discard the private path. Check that the production
HTTPS origin rejects an unauthenticated request. Inspect the deployed
preview settings or the exact-origin admission policy for exchange, and verify
that the deployed profile matches the reviewed
publisher identity, bucket, action set and lifetime. Set `APT_R2_BROKER_ORIGIN`
from the verified production HTTPS Worker origin and retain that origin with
the activation evidence. Do not publish when the activation or public origin
is uncertain.

The protected APT job will request credentials once, after Environment approval
and signing preflight, with no retry on an ambiguous outcome. Use the shortest
reviewed TTL that covers the remaining bounded publisher work. Reserve the
release dispatch and its object and cost reservations before starting.
The Broker signs locally without a Cloudflare issuance request. The session
permits only the reviewed S3 actions, while the
publisher enforces create-only and ETag-guarded writes. It receives the short-lived
child in the protected job only and keeps it out of artifacts, repository
settings and logs. Do not use a broad preset or pre-provisioned S3 session if
the exchange fails.

## Publish and independently read back

After the above checks pass, dispatch the existing R2 APT release workflow on
`main` once with `mode=publish`, as specifically instructed by the owner. The
campaign does not include a separate dry-run dispatch. Inspect the prepared
revision, target binding, public-key fingerprint, suite versions and artifact
hashes before the owner approves the Environment. Compare the summary's Broker
origin with the retained activation evidence. Stop on any mismatch before the
protected job sends the publisher identity token.
Retain the workflow's preparation, observation, publication and verification
artifacts and sanitized run identity. The job independently observes signed
`InRelease`, By-Hash indexes and served DEBs for all three suites. Treat a
failed, partial or ambiguous job as unknown until origin and public state have
been reconciled; do not automatically rerun or dispatch another release.

Before the workflow artifacts expire, copy the qualified originals and
sanitized preparation, observation, publication receipt, verification and
ledger evidence to the owner's designated persistent local archive. Avoid
overwriting unrelated files, and verify each original's SHA-256 against the
preparation result after copying.
Record source revision, run and attempt, suite, package versions and all three
original digests in a reviewed public repository manifest; retain its immutable
commit ID as the independent recovery reference. The local archive is a single
machine copy, not an offsite backup. Losing that machine may lose the originals
even if the Git manifest survives.

In each disposable suite container, follow the public APT setup with the
independently announced key and fingerprint through `apt-get update`, but stop
before the guide's `apt-get install cf-ddns-updater` command. Confirm the
candidate comes from the new source, then download the exact published version
with `apt-get download`. Compare the DEB's SHA-256 with the qualified original
and install that exact version from the same signed source. Check the installed
binary, package
version, service identity and unit files; verify the timer is not enabled by
first install. With an empty environment, a direct invocation must fail for a
missing API token. Capture sanitized command results, image identity, APT
version and relevant unit status; remove the disposable containers afterward.
Only assert live systemd behavior when systemd is actually PID 1 in the tested
guest. This first-install check does not satisfy the multi-guest, configured
timer, upgrade, migration and removal acceptance in
[#2220](https://github.com/hcoona/three/issues/2220).

## Stop, retention and key recovery

Stop on authorization, scope, trust, budget, cache, signature, target, package
digest or cleanup uncertainty. Preserve sanitized evidence and the consumption
ledger, state which suites were published, and leave existing release objects
untouched. Never interpret an unreadable repository as an empty one.

Monitor signing-key expiry. Before planned rotation, independently distribute
and verify the successor key and announce its full fingerprint. A separately
authorized operator can verify the old signed release, preserve its release
body and immutable indexes, sign it with the successor, and use a conditional
origin write against the observed ETag before verifying all public suites.
If the key is lost or compromised, stop publishing and treat the old signature
as untrusted; independently establish package provenance from retained
qualified originals before a separately authorized recovery or new repository.
Do not rely on a key downloaded from the affected repository to authenticate
itself. Rotation and recovery effects are not authorized by this protocol.

If the R2 parent credential is lost, exposed, or its creation or binding is
ambiguous, stop issuing sessions and publishing. Do not create a second parent
or assume the original secret can be recovered from Cloudflare. Beyond the one replacement approved for this campaign, revocation,
replacement and resumption require separate authorization and accounting;
revocation invalidates derived sessions but does not undo published objects.

[deployer-profile]: ../../../cloudflare-worker-deployer/README.md#deployment-configuration
[local-adr]: ../../../r2-oidc-broker/docs/adr/0002-local-apt-signing.md
[github-subject]: https://docs.github.com/en/actions/reference/security/oidc#immutable-subject-claims
[github-job-token]: https://docs.github.com/en/actions/concepts/security/github_token
[github-artifact-list]: https://docs.github.com/en/rest/actions/artifacts#list-workflow-run-artifacts
[worker-redirects]: https://developers.cloudflare.com/workers/runtime-apis/request/#redirect-handling
[clock-artifact-failure]: https://github.com/hcoona/three/actions/runs/48923877482
[artifact-diagnostic-protocol]: https://github.com/hcoona/three/blob/b46050c030703e892a99b014858b5b198a43cbf0/src/private/app/workflow-delivery/docs/integration/r2-apt-first-release.md#diagnose-the-protected-artifact-lookup
[artifact-diagnostic-run]: https://github.com/hcoona/three/actions/runs/48928876989
[artifact-diagnostic-ledger]: https://github.com/hcoona/three/commit/3d785843bd73384f7e84a2997da2a1e60ea854ec
[protected-oidc-control]: https://github.com/hcoona/three/actions/runs/48943472096
[protected-oidc-protocol]: https://github.com/hcoona/three/blob/80a471cf961157a42247a69b8b1ed34c6497af82/src/private/app/workflow-delivery/docs/integration/r2-apt-first-release.md#diagnose-the-deployer-oidc-dependency
