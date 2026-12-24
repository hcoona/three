# Two HTTPS boundaries

| Recipient | Protected job and exact audience | Authority |
| --- | --- | --- |
| [Deployer](../../../cloudflare-worker-deployer/docs/04-contracts/update.md) | Deployment, `urn:three:cloudflare-worker-deployer` | Review binding and update of one existing Broker |
| [Broker](../../../r2-oidc-broker/docs/04-contracts/exchange.md) | APT publisher, `urn:three:r2-oidc-broker` | Temporary credentials for one bucket and approved actions |

Only the intended protected job may request its GitHub Actions identity.
ID-token permission is not Worker authorization. The
[verifier](../../../cloudflare-worker-deployer/src/github-oidc.js)
pins the GitHub Actions issuer, JWKS endpoint and RS256, requires issuer,
audience, not-before and expiry and accepts only the exact string audience
or its singleton array. Each recipient checks repository, owner IDs,
protected Environment subject and workflow/ref. Signed claims cannot
distinguish identically configured jobs. Do not assume a reusable
privileged workflow is covered: it also needs a trusted job workflow
ref and approved revision.

A missing token on a configured route has a realm challenge and empty
object. An invalid token adds `invalid_token`; a denied principal or
operation uses `insufficient_scope`. Do not log credentials or infer
an effect from a challenge. The [fixture](../../verification/examples.json)
maps independently reviewed source, activation and issuer observations
to the [HTTP example predicate](../../specs/UpdateHttpExamples.tla).
The example base policy denies a write that r1 permits. This is not
an instruction to restore a read-only policy in production.

## Routing and recovery

Start unselected, with no edge or call. A real bootstrap or activation
makes a release eligible. The representative edge can lag, refresh,
coalesce notifications or receive pending selections out of order.
Dispatch fixes the serving release for the call. Restoring an earlier
release does not fence submitted commands, terminate a pinned request,
revoke a held session or guarantee convergence. Assume alternate routes
are unavailable and bindings remain compatible for eligible releases.

The separate [upstream workflow](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/.github/workflows/workflow-delivery-v3-r2-apt-release.yml)
owns the publisher handoff. The [APT application](../../../apt-repository-publisher/src/Program.cs)
receives access ID, secret and session through the AWS environment. Its
[store](../../../apt-repository-publisher/src/R2ObjectStore.cs) uses GET and
conditional PUT. This suite does not run the workflow, sign an index or
prove S3 access. See [operator acceptance](../../../apt-repository-publisher/docs/06-acceptance/publishing.md#apt-005).
