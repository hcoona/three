# First R2 APT release: operation and evidence protocol

This protocol covers the first `cf-ddns-updater` release to the dedicated R2
APT repository in [#1841](https://github.com/hcoona/three/issues/1841) and the
live R2 assumptions in [#2299](https://github.com/hcoona/three/issues/2299).
It is a procedure, not an effect or release grant. Before the first covered external,
credentialed or persistent effect, an applicable
[Delivery Wave](../../../../../../docs/delivery-wave.md) entry and this
independently reviewed protocol must both be accepted on `main`. The owner must
instruct the specific release dispatch and approve its protected Environment;
an agent must not approve it. The [integration plan](r2-apt-plan.md) owns the
release and trust contracts.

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
effect before any new independent mutation. The single release dispatch may
invoke the native publisher once per needed suite, sequentially. Its internal
conditional reconciliation remains within each invocation; a failed or
ambiguous invocation stops subsequent suites.

## Provision and establish trust

1. Create the dedicated bucket and attach the designated custom domain. Set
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
4. Verify an existing parent R2 credential is scoped to the repository bucket,
   or create at most one bucket-scoped Object Read & Write parent if needed.
   Store its private material in separate secrets in the designated vault,
   outside GitHub Actions and inaccessible to the publisher identity. Locally
   sign an action-scoped temporary session for the protected job with only
   required reads and writes and no deletion; its lifetime must cover approval
   and the 70-minute job. Verify its bucket, expiry, action and path claims:
   they must include the production paths and the pool probe key but exclude
   `DeleteObject` and `DeleteObjects`. Locally sign a separate short-lived
   probe session scoped to the four synthetic keys. During the probe, charge
   and send one publisher-session delete against the existing pool probe key
   and require the provider's `AccessDenied` error. Verify authorized GETs of
   that exact key before and after the denied delete; stop if scope, expiry or
   the positive controls cannot be established. The
   [provider's temporary credential documentation](https://developers.cloudflare.com/r2/api/s3/temporary-credentials/)
   describes the session boundary.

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

1. At the S3 origin, race two different bodies to the absent conditional key
   using `If-None-Match: *`. Require exactly one success and a read matching the
   winner; retain its ETag A. Replace the object with different bytes using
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
   the object at the origin, and GET the identical public URL without a cache
   buster. Require a 404 followed by 200 and the expected digest. Record
   response times, statuses, cache headers and observed edge when available.
   GET the existing pool probe through the publisher session as a positive
   control and require the expected digest. After waiting at least one second
   from its successful creation, attempt the charged delete on that synthetic
   key and require `AccessDenied`; GET it again through the same
   session and require the same digest. If deletion unexpectedly succeeds,
   record that probe key as deleted, do not delete it again, and stop new probes;
   clean other known keys as described below. Never test a production key.
3. GET the absent synthetic release pointer and require 404. Put it at the
   origin, then GET the identical public URL without a cache buster and require
   200 and the expected digest. Overwrite it at the origin with different bytes
   and immediately GET the same public URL; require the new digest. Repeat
   public reads sufficiently to record the observed cache behavior without
   claiming coverage of every edge location.
4. On success, known failure or interruption, stop new probes and resolve any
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

## Publish and independently read back

After the above checks pass, dispatch the existing R2 APT release workflow on
`main` once with `mode=publish`, as specifically instructed by the owner. The
campaign does not include a separate dry-run dispatch. Do not approve the
Environment. Inspect the prepared revision, target binding, public-key
fingerprint, suite versions and artifact hashes before the owner approves it.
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

If the R2 parent credential is lost, exposed, or its creation or vault write is
ambiguous, stop issuing sessions and publishing. Do not create a second parent
or assume the original secret can be recovered from Cloudflare. Revocation,
replacement and resumption require separate authorization and accounting;
revocation invalidates derived sessions but does not undo published objects.
