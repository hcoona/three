# Bind a publisher exchange to its serving Broker policy

## Inputs

[#2350](https://github.com/hcoona/three/issues/2350) fixes GitHub Actions as the
first issuer, the protected publisher job as the caller and the Broker as the
holder of the R2 parent credential. The publisher receives temporary S3
credentials for the designated bucket and approved operations.
[#2351](https://github.com/hcoona/three/issues/2351) gives a different protected
job authority to deploy reviewed versions of this Broker. The
[original Wave](https://github.com/hcoona/three/blob/ae62ae996a6e602a00b19b489529770ff6cca4b8/docs/delivery-wave.md#prepare-cloudflare-worker-deployer-and-r2-oidc-broker)
scoped the initial deployment work.

GitHub documents signed job identity tokens with an issuer, audience,
subject, workflow context and validity window. The model represents their
trusted interpretation as claim classes. The protected publisher class
stands for the intended repository, workflow and protected environment
together. Concrete claim encodings and production identifiers are open.
[GitHub OIDC documentation][github-oidc].

Cloudflare documents a parent-derived temporary key, secret and session token
bounded by a bucket, permissions and expiry. The [R2 guide][r2-credentials]
says that individual S3 actions require local signing and hosted support is
forthcoming. The [hosted API reference][r2-api] and [versioned SDK request
type][r2-sdk] already describe an explicit action list, including
`PutObject`. This discrepancy leaves live action-list availability
unverified here. All three references document permission presets. The broader object-read-write preset grants a whole group
of operations. The v1 Broker models the two object presets.

## Decisions for the model

- **Authorization instant.** The Worker verifies the publisher and checks token
  freshness again immediately before handing a scoped order to the provider.
  That handoff is the last event the Broker can control. The provider may mint
  the child after the OIDC token expires. The child's own lifetime starts at
  mint. The Broker can deliver the matching temporary result while it is
  unexpired, or lose it. An already issued child survives loss of the reply.
- **Permission representation.** The public contract permits an exact nonempty
  subset of reviewed operations within the parent scope. For this protocol
  choose the provider API and require one object permission preset to express
  exactly the requested scope. Decline an unrepresentable subset such as
  put alone. A future action-list contract would need to verify the
  documented hosted capability for the intended provider environment. Local signing would introduce a separate
  trust boundary. Approval is a ceiling on operations. The owner must
  approve every action in an offered preset. A ceiling that covers the
  entire write preset also covers the read preset for the same bucket.
  The parent must independently cover all requested actions.
- **Serving policy.** Each request keeps the policy of the immutable release
  serving it at dispatch. Cloudflare documents a rollout interval during which locations can serve
  different versions. The model permits an outstanding selection to reach
  one representative edge after an operator restore. This conservative
  scheduling choice makes rollback safety independent of notification order.
  The provider documentation cited here specifies neither cancellation of a
  pending selection nor its eventual delivery order after a restore.
  [Workers deployment documentation][worker-deployments].
- **State ownership.** The Deployer has deployment authority. The Broker
  has the publisher verifier, its reviewed policy, per-request state and
  access to the server-held parent. R2 controls the effective child grant.
  Only child credential metadata are observable on the publisher port. The
  model's ledger, clock and call tags are specification observers. A call tag
  correlates the response and confers no holder binding on an S3 bearer token.

## In-flight exchanges and administrator recovery

Suppose a write-capable release serves a request, then both the control plane
and the edge return to a read-only known-good release. With a policy pinned
at dispatch, the pending request can still submit a write-capable order and
return a usable temporary child. This happens even with a valid GitHub
identity at handoff. The joint model preserves a witness for this execution.

An owner requirement that rollback prevent further delegation by in-flight
requests would change the submission contract. A requirement to invalidate
already issued children would also need a mechanism at the credential
authority. The model assumes an otherwise valid child can remain usable
until expiry. The [HTTP contracts](../../../cloudflare-worker-deployer/docs/contracts/README.md)
carry this behavior into the publisher boundary and use roll-forward for
routine deployments. Privileged recovery stays with the administrator. The
production bucket, approved operations and TTL cap require owner configuration.
The [executable cases](../models/README.md) distinguish these decisions from
the constraints already carried by the two issues.

[github-oidc]: https://github.com/github/docs/blob/ae46c6db260490a6b8d738d65a011d901eb8899b/content/actions/concepts/security/openid-connect.md
[r2-credentials]: https://github.com/cloudflare/cloudflare-docs/blob/9849621b82009740ec8458ee720b6e94f949b787/src/content/docs/r2/api/s3/temporary-credentials.mdx
[r2-api]: https://developers.cloudflare.com/api/r2/temporary-credentials/methods/create/
[r2-sdk]: https://github.com/cloudflare/cloudflare-python/blob/a4f6bd2aab8798808ea4d4c63481fc4d416278c0/src/cloudflare/types/r2/temporary_credential_create_params.py
[worker-deployments]: https://github.com/cloudflare/cloudflare-docs/blob/9849621b82009740ec8458ee720b6e94f949b787/src/content/docs/workers/versions-and-deployments/index.mdx
