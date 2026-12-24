# Deployment interface

The [OpenAPI draft](openapi.yaml) specifies `POST /v1/deployments`.
Use authenticated HTTPS. Accept a full lowercase 40- or 64-digit Git ID
and one nonempty UTF-8 module in canonical padded standard base64, no
other fields. Check identity before parsing the JSON body. Accept JSON
media type with parameters. See the [two audiences](../../../worker-federation/docs/04-contracts/federation.md).

## Profile

| Server input | Meaning |
| --- | --- |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | Fixed account and secret for the existing `three-r2-oidc-broker` only. |
| `GITHUB_OWNER`, `GITHUB_REPO`, `GITHUB_OWNER_ID`, `GITHUB_REPOSITORY_ID` | Fixed public repository name and numeric IDs. |
| `GITHUB_WORKFLOW_REF`, `GITHUB_SUBJECT` | Exact deployment workflow at main and exact protected Environment subject, including IDs where configured. |
| `BROKER_PROFILE_REVISION`, `BROKER_CONFIG_JSON` | Administrator revision and exact approved upload metadata with compatibility date. No module fields or secret values. |

The [fingerprint](../../src/profile.js) is lowercase SHA-256 of the UTF-8
JSON array of `three-broker-profile-v1`, account ID, fixed Worker name,
profile revision and exact metadata **string**. Whitespace matters.
The prepared name is `broker-v1-<fingerprint>.mjs`. Require one unexpired
artifact for the signed run and revision, matching repository and head
repository IDs, exact name and SHA-256 of the decoded request bytes.
Use `broker-v1.mjs` as the provider module name. Never accept target,
configuration or approval data from this HTTP caller.

## Outcomes

- **200**: report this revision, uploaded Worker version ID and confirmed
  deployment ID. A compatible partial create response permits a lookup of
  that same ID. A contradiction cannot be repaired with a different lookup.
- **400/401/403**: invalid request, missing or invalid identity, or denied.
  A revision mismatch or confirmed absence of the approved artifact denies
  before upload. An application 403 permits one same-bearer empty-object
  control; it can describe only the control's admission.
- **503**: a required dependency failed and activation is impossible for
  this call. A preliminary upload may still have happened.
- **504 or lost response**: the caller cannot infer activation or cancellation.
  A later reviewed call is a new operation.

Neither write follows redirects. Each metadata or provider request has
a 60-second deadline through JSON consumption. The client allows five
minutes for the deployment response and body. No cross-call ordering,
automatic retry, deployment polling or job rollback.

## Administrator selection

A bootstrap or restore confirmation must include the [entire allocation](../06-acceptance/update.md#dep-006).
A selected ID or a sum of percentages does not determine the entries.
Zero-percent entries can participate in overrides. Keep retained versions
in history, not as additional deployment entries.

## Bootstrap transport

The [guard](../../cli/cf-deploy-guard.mjs) restricts the pinned transport
to the configured API origin and prefix. Allow reads and only the intended
Deployer upload and subdomain writes. Force HTTP/1 and count mutation
dispatches separately from physical starts, including internal retries.
An unexpected request, redirect, mutation HTTP status of 400 or higher,
mutation transport error or budget overrun stops the guard. It does not
inspect application-level envelopes. Check that distinction in the
[separate integration](../06-acceptance/update.md#dep-010).
