# Rotate the APT Broker parent

This maintenance procedure implements the owner's choice of a dedicated
R2 parent without a preset expiration. A compromise can persist until
revocation. The existing [local signing decision](adr/0002-local-apt-signing.md)
still limits publisher sessions to 4,200 seconds and the two object actions.
Keep the secret in the Broker. No renewal service or new publishing authority
is part of this change. Require the matching [Wave](../../../../../docs/delivery-wave.md)
on `main` before operating. The first release remains closed.

## Verified replacement

On 2026-12-12, [protected deployment 49031964206](https://github.com/hcoona/three/actions/runs/49031964206)
succeeded on its first attempt from [the approved revision](https://github.com/hcoona/three/commit/3ac4651437acd6059bdd16fd9efc26bddc5f54c0).
The selected Broker module matched the prior deployment and the local build
at SHA-256 `78d5ed48a7362e47468450ae33336fe9254526a270211c38209bd4ddfb3fb470`.
Only the parent access key ID and pinned secret version changed in the
Broker profile. The existing Deployer selected the updated profile with
the matching GitHub fingerprint. Both Workers retained their primary
routes with version previews disabled.

The operator disabled the expiring parent before creating the replacement.
Readback confirmed the same single bucket and object role with no preset
expiration. Before binding, a locally signed child with the two approved
actions and a 4,200-second lifetime read the qualified trixie package with
the expected digest. Listing returned 403. One conditional write to an
absent synthetic key and its readback both returned 200. The parent removed
the 40-byte object. An independent read returned 404.

After deployment, the operator revoked the disabled parent. Its ID returned
404 and the replacement remained active. An unauthenticated exchange still
returned 401. The public trixie package still matched the qualified bytes.
The operator removed temporary key material and retained a private metadata
receipt. No APT release ran. The S3 checks used the replacement locally and
did not exercise another authenticated hosted exchange or wait for expiry.

The [maintenance ledger](https://github.com/hcoona/three/blob/68c47954d572f89891664a7bb04a018a36ee3be0/src/private/app/workflow-delivery/docs/integration/r2-apt-first-release-ledger.md#running-entries)
includes all prior charges. Cumulative reservations reached 109 of 120
provisioning starts and 17 of 18 probe mutations. The USD 4.90 cost reserve
remained unchanged. Actual billing was unavailable. This completes the
[one-time maintenance authorization](https://github.com/hcoona/three/blob/3ac4651437acd6059bdd16fd9efc26bddc5f54c0/docs/delivery-wave.md#replace-the-expiring-r2-apt-parent).
The procedure below records that operation and grants no further effects.

## Preconditions and accounting

- Start with the [settled release ledger][baseline]. Continue its running branch
  by fast-forward, preserving every charge. Verify the initialization marker,
  ancestry, remote head, clean checkout and lack of pending operations. Apply
  its pending-before-effect, reconciliation, retention and stop rules. Keep
  single-use local start claims bound to the acknowledged ledger head.
- At entry 96 of 120 provisioning starts and 15 of 18 object mutations are
  consumed. The purge and publication allowances are exhausted. Keep the USD
  4.90 reserve within USD 5, the 250 MiB limits and the existing Free plans.
  Recheck [pricing][prices] and headroom before effects. Allow at most one
  additional small object, under 1 KiB, covered by the prior conservative
  bucket allowance. Stop if costs or outstanding effects cannot be bounded.
- Charge configuration and credential operations including any dedicated
  administrator session setup and cleanup. Reserve deployment dispatch,
  approval, upload, activation and any possible transport replays together.
  Do not replay an ambiguous attempt. Keep enough budget for cleanup and
  restoring the original settings, including at least six provisioning starts
  before cutover and one object deletion before creating the probe.
- Use the existing local Cloudflare CLI session or a separate temporary
  interactive login if needed. Check the private account designation, the
  dedicated bucket, the [original parent receipt][baseline], recorded private
  parent ID and expiration, the live token policy and active status. Verify
  the original Broker and Deployer modules, versions, compatibility settings,
  pinned secret reference and paired GitHub fingerprint against the retained
  deployment receipts. Record the rollback versions privately.
- Check GitHub for outstanding publisher or deployment work. Require exclusive
  maintenance with no such work in flight and no still-valid publisher session
  from the prior release. Recheck before changing identities and before
  deployment. Preserve the protected workflow, its Environment and the exact
  owner and repository trust. No service interruption for public downloads is
  expected. Publishing is unavailable while the old parent is disabled.

## Replacement and verification

1. Use the [account token API][edit] to disable the exact expiring parent,
   retaining its policy, expiry and rollback identity. Confirm it is inactive
   before [creating][create] one new parent with no `expires_on`. Use exactly
   the same single bucket resource, single object read/write role and no
   additional grants. Read back the unique active replacement by ID. Verify
   its status, policy and absent expiration against the [R2 token model][tokens].
   Keep the API value only in memory. Derive the S3 secret in the isolated
   operator context. If handoff is needed use a private memory filesystem,
   owner-only directory and file, exclusive creation and no logs or arguments
   containing secrets.
2. Before binding, use the agreed [local signing format][local] with the new
   parent to check a synthetic 4,200-second session. Verify the exact bucket,
   `GetObject` and `PutObject`, no path filter, and the signed lifetime.
   Compare one authenticated DEB read with the [qualified digest][originals].
   Require a denied bucket listing. Confirm a fresh random key outside
   `dists/` and `pool/` is absent. Conditionally create only that key with
   `If-None-Match: *`, read back and compare the harmless bytes. Delete only
   the identified probe using the operator's scoped parent and confirm absence.
   Reconcile a lost response by reading before any cleanup. Never delete a
   mismatching or pre-existing object. Reserve the final object attempt for
   cleanup only. Do not infer a new hosted OIDC exchange or elapsed expiry
   test from these observations.
3. Stage the verified S3 secret on a non-serving version of the same Broker.
   Remove the temporary secret copy once bound. Preserve the existing Worker
   code. Follow the [Deployer configuration procedure][profile] to pair the new
   ID and exact secret version with the existing account and bucket. Update
   only the Deployer profile, its revision and matching GitHub fingerprint.
   Verify the selected profile and disabled previews. Use the existing
   [protected deployment][workflow] on the reviewed main revision once.
   The delegated reviewer checks its first attempt, source, module digest,
   target, fingerprint and Environment before approval. Keep anonymous
   artifact lookup and the existing gate. No temporary token forwarding.
4. Require a successful receipt matching the selected Broker version, module
   digest and bindings. Verify the original primary origin, disabled previews,
   unauthorized exchange rejection and an unchanged public package digest.
   Verify the new parent again. Only then revoke the disabled predecessor
   and independently confirm its absence. Keep only the new ID and
   non-sensitive metadata privately. Preserve the original Deployer credential.
   Record the actual evidence and limitations in the running ledger and PR.

## Failure and cleanup

On a target, permission, binding, digest, concurrency or budget mismatch,
stop advancement. Reconcile uncertain operations against authoritative
inventory, deployment history and job outcomes without retrying them. Never
activate a second live parent. For a confirmed pre-retirement failure, wait
for outstanding work to terminate, restore the recorded Worker versions and
paired fingerprint where changed, and remove only a verified synthetic
object. Revoke the identified replacement and verify inactivity before
re-enabling the original with its original policy and expiration. If a
transition is uncertain, leave publication stopped for reconciliation.
Never recreate a revoked predecessor or broaden permissions. Clear temporary
secret files and any dedicated login on every exit. Leave the default login
unchanged. Keep sanitized outcomes and no private identifiers, raw provider
responses or credentials in public evidence.

[baseline]: https://github.com/hcoona/three/blob/7acbf4eb97eff2a299c61e35927f26be4cca9300/src/private/app/workflow-delivery/docs/integration/r2-apt-first-release-ledger.md
[prices]: https://developers.cloudflare.com/r2/pricing/
[edit]: https://developers.cloudflare.com/api/accounts/tokens/methods/update/
[create]: https://developers.cloudflare.com/api/accounts/tokens/methods/create/
[tokens]: https://developers.cloudflare.com/r2/api/tokens/
[local]: https://developers.cloudflare.com/r2/api/s3/temporary-credentials/
[originals]: https://github.com/hcoona/three/blob/15b7da48b58e766e03a43b3057195a38af27177f/src/private/app/workflow-delivery/docs/integration/r2-apt-first-release-manifest.json
[profile]: ../../cloudflare-worker-deployer/README.md#deployment-configuration
[workflow]: ../../../../../.github/workflows/r2-oidc-broker-deploy.yml
