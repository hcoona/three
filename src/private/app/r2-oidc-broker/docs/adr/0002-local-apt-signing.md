# Sign temporary APT credentials inside the Broker

The owner selected local signing for the design of
[#2350](https://github.com/hcoona/three/issues/2350) before authorizing local implementation. The [hosted exchange](0001-publisher-exchange.md)
records the predecessor. The local implementation preserves the publisher
request and response fields in the [HTTP contract][http]. Operational authority
remains in the [release protocol][protocol], [Wave][wave] and consumption ledger.
The local model reuses the exchange observations to test a candidate internal
refinement. It grants no authority to provision, deploy or publish.

## Decision and evidence

Use Cloudflare's [local signing format][example] inside the existing Broker.
The Broker verifies the protected GitHub publisher, fixes the scope and
signs the temporary session. R2 checks the session and enforces permissions
when the publisher uses S3. There is no REST issuance call, new Worker or
operator login on the exchange path. Azure OIDC and OpenPGP signing of
repository metadata are independent of this decision.

The hosted implementation uses the bucket token as both the parent and
the REST bearer. Cloudflare [restricts object permissions to S3][permissions].
The [recorded controls][controls] agree. A missing S3 object returned
`NoSuchKey`. The same parent's bearer got HTTP 403 even for an empty
issuance body. Operator OAuth reached validation (400) and could request
an action-list session with the same parent ID (200). Reads inside and
outside one authorized path returned 404 and 403 respectively. This isolates
the caller authentication problem. The experiment established neither the
minimum REST privilege nor enforcement of write, list and delete restrictions.

A separate REST caller could retain managed signing. No suitably constrained
caller has been established. Local signing keeps the long-lived privilege
within one bucket and removes that dependency. The cost is ownership of
claim encoding, time checks, local audit and compatibility with R2. The
[guide][guide] and [hosted API reference][api] disagree on hosted action
support. This choice relies only on the documented local format.

## Trust and data flow

1. At the configured production origin, pin the serving revision and its
   bindings. Retain the protected publisher checks in the [existing
   mapping][mapping], including workflow, repository and owner IDs, GitHub
   issuer, audience, subject, environment, main dispatch and attempt one.
   Keep alternate routes inaccessible. The deployment identity cannot publish.
2. Accept only the configured bucket, `apt-publish` and an integer lifetime
   from 1 through 4200 seconds. Reject additional fields. Derive all signing
   inputs from verified configuration and that validated request. Do not
   accept caller-supplied claims, action lists, hosts, paths or algorithms.
3. Bind the bucket parent's **S3 secret access key** as a Broker secret,
   separate from its access key ID. The proposed binding is
   `R2_PARENT_SECRET_ACCESS_KEY`. Remove the REST bearer binding on migration
   and fail closed on missing or conflicting configuration. Keep secret
   values out of the Deployer profile, GitHub and Azure. A new binding name
   requires a matching protected deployment profile and fingerprint.
4. At admission to signing, recheck the verified identity window and freeze
   the following values together. Use a single integral UTC epoch second
   for `iat` and for computing `exp`. No asynchronous work separates the
   check from capture. A later completion cannot refresh this decision.

    | Field               | Authority and value                                                               |
    | ------------------- | --------------------------------------------------------------------------------- |
    | Protected header    | `alg=HS256`, `typ=JWT`                                                            |
    | `iss`, `sub`        | Parent access key ID and configured account ID, respectively                      |
    | `aud`               | Host name only of that account's default R2 S3 endpoint                           |
    | `bucket`, `actions` | Designated bucket and exactly `GetObject`, `PutObject`. Omit `scope` and `paths`. |
    | `iat`, `exp`        | Capture time and capture time plus the accepted TTL, exclusive at expiry          |

5. Follow the [provider example][example] using Worker Web Crypto. Sign
   the compact JWS input with HMAC-SHA256 using the UTF-8 bytes of the S3
   secret string. Do not hex-decode it. Return only the three fields below
   with `Cache-Control: no-store`. The publisher continues to use SigV4
   with the session token and conditional writes.

    | Response field    | Derivation                                                                                      |
    | ----------------- | ----------------------------------------------------------------------------------------------- |
    | `accessKeyId`     | Reuse the parent **identifier**                                                                 |
    | `secretAccessKey` | Lowercase hex SHA-256 of the UTF-8 compact signed JWT                                           |
    | `sessionToken`    | Standard Base64 of the UTF-8 string `jwt/` followed by the compact signed JWT, encoded together |

The JWT or session token alone permits recovery of the child secret.
Treat both as credentials. HMAC with identical inputs can produce identical
sessions within one second. Call identity in the model correlates replies
only. There is no unique-session, one-time-use or holder-binding guarantee.
Keep JWTs, credentials, signing inputs and request bodies out of diagnostics.
Record only non-secret correlation, serving revision, policy outcome and
timing information. A signed session provides no evidence of R2 acceptance.

## Time, failure and recovery

- The OIDC deadline gates signing input capture. A signature may finish
  after that deadline. The child deadline gates HTTP 200 independently.
  Commit only while the child is unexpired. Never extend its lifetime to
  compensate for scheduling, truncation to seconds or network latency.
  The publisher bounds curl separately and checks elapsed time from request
  start through response parsing before exporting the temporary credentials.
  R2 checks actual use.
- The model assumes a trustworthy clock at both decisions. Deployed
  [Worker clocks][clock] advance on I/O. Two local clock reads around Web
  Crypto do not establish elapsed wall time. Implementation must establish
  freshness at capture and commit, including a defensible bound on skew and
  unobserved delay or a verified fresh time observation. Reject a request
  when the remaining window cannot be established. A local timer test alone
  cannot establish this property on Workers.
- Preserve the existing malformed, invalid-identity and denied responses.
  Use 503 for a known dependency failure before any signing effect can
  occur. After signing starts, suppress the child and use 504 for uncertain
  completion or a missed deadline. Transport loss can hide a committed
  success. Never fall back to parent credentials, a broader preset or
  hosted issuance. Do not start a second exchange on an uncertain result.
- The Broker can exercise the parent's full object rights if compromised.
  Scope the parent to one bucket, separate deployment from publishing and
  keep the signer behind the protected deployment path. Reverting a release
  leaves pinned requests and already issued sessions possible. Account for
  delayed routes and old bindings. For compromise, halt publication and
  isolate the signer. The [provider][guide] documents parent revocation as
  invalidating derived sessions. Verify that separately before relying on
  recovery. Revocation cannot undo writes.

## Evidence still required for implementation

The [finite checks][checks] cover authorization and timing at the model
boundary. The Broker tests check the signing vector against an independent
HMAC, exact claims and the original expiry using a controlled clock. The
local runtime timer test covers the default adapter. Hosted evidence must
establish that the timer yields fresh clock observations around signing and
that their error bounds fit the supported deadlines. Reconcile the profile
and operational protocol before use.

The previous staged secret was discarded. Replacing the parent, revising
the exhausted provisioning allowance and any live verification need separate
authorization preserving prior charges. A future R2 check must exercise
the exact two-action session without an extra path filter that could mask
an action error. It must demonstrate successful reads and conditional writes,
denied list and delete, expiry and the existing concurrency and cache
requirements. The hosted path probe supplies none of that local-signing proof.

[http]: ../contracts/openapi.yaml
[mapping]: ../../../cloudflare-worker-deployer/docs/contracts/README.md
[checks]: ../models/README.md#local-signing-design
[wave]: ../../../../../../docs/delivery-wave.md
[protocol]: ../../../workflow-delivery/docs/integration/r2-apt-first-release.md
[controls]: https://github.com/hcoona/three/blob/801411a0f9791e8ecd587fef43a2e08ed610508b/src/private/app/workflow-delivery/docs/integration/r2-apt-first-release-ledger.md#L108-L115
[permissions]: https://github.com/cloudflare/cloudflare-docs/blob/9849621b82009740ec8458ee720b6e94f949b787/src/content/docs/r2/api/tokens.mdx
[guide]: https://github.com/cloudflare/cloudflare-docs/blob/9849621b82009740ec8458ee720b6e94f949b787/src/content/docs/r2/api/s3/temporary-credentials.mdx
[example]: https://github.com/cloudflare/cloudflare-docs/blob/9849621b82009740ec8458ee720b6e94f949b787/src/content/docs/r2/examples/authenticate-r2-temp-credentials.mdx
[clock]: https://github.com/cloudflare/cloudflare-docs/blob/9849621b82009740ec8458ee720b6e94f949b787/src/content/docs/workers/runtime-apis/performance.mdx
[api]: https://developers.cloudflare.com/api/r2/temporary-credentials/methods/create/
