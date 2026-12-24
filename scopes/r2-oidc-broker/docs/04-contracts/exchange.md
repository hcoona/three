# APT exchange

The [OpenAPI draft](openapi.yaml) defines `POST /v1/credentials`.
Use [the publisher audience](../../../worker-federation/docs/04-contracts/federation.md)
at the HTTPS `BROKER_PUBLIC_ORIGIN` only. Require the exact configured
`GITHUB_REPOSITORY_ID`, `GITHUB_OWNER_ID` and `GITHUB_SUBJECT`, repository
`hcoona/three`, Environment `workflow-delivery-v3-r2-apt` and
`hcoona/three/.github/workflows/workflow-delivery-v3-r2-apt-release.yml@refs/heads/main`.
Check a main workflow dispatch and attempt one. The Worker verifies this
identity, not the display name of a job.

Require the three fields `bucket`, `permission` and `ttlSeconds`.
Only the designated `R2_BUCKET`, `apt-publish` and an integral lifetime
from 1 through 4200 seconds qualify. Reject an unsupported permission or
malformed body with 400. A different bucket or excessive TTL yields 403.
The schema describes possible requests, not the authorization decision.

The server also needs `R2_ACCOUNT_ID`, `R2_PARENT_ACCESS_KEY_ID` and
`R2_PARENT_SECRET_ACCESS_KEY`. Missing or conflicting legacy configuration
yields 503, before identity exchange. A configured origin mismatch or
unsupported route yields 404. Invalid identity yields 401; failure of
authority yields 403. Known unavailability before signing yields 503.
After signing starts, uncertain completion or a missed child deadline
requires 504, without credentials or a fallback. A transport failure can
hide a committed result.

A 200 response contains only `accessKeyId`, `secretAccessKey` and
`sessionToken`, with `Cache-Control: no-store`. The caller must discard
a result if the requested lifetime may have elapsed since exchange start.
The publisher uses the session directly against R2, not through this
handler. Never log request or session data.
