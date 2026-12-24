# Deployment authority

GitHub owns the run, protected branch and Environment approval. The
dedicated preparation job builds from that run's exact revision. It
reserves one raw, non-replaceable module artifact per profile and run.
The summary must expose revision, profile fingerprint, artifact ID and
digest before approval. A rerun reuses the original candidate by immutable
ID, checking its digest. An expired or missing original needs a fresh run.
Only the gated deployment job may request the deployment identity. A GitHub
administrator override is a separate break-glass action. The Worker trusts
GitHub's admission decision; a job display name cannot distinguish equal claims.

The [handler](../../src/index.js) verifies identity and artifact provenance
separately. The former identifies a job, run and revision; the latter
binds actual reviewed bytes and the server profile. The Worker holds the
Broker-scoped Individual Workers Editor credential. GitHub does not receive
it. Neither job can choose a different Worker. Provisioning, managing the
Deployer and exceptional recovery are administrator responsibilities.
The [Broker version port](../../../r2-oidc-broker/docs/02-architecture/exchange.md)
models Cloudflare, not code in either handler.

## Inherited decisions

The [update ADR](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/cloudflare-worker-deployer/docs/adr/0001-broker-update.md) selects per-call
upload correlation over correlation by content. Test that choice with
[identical uploads](../06-acceptance/update.md#dep-001).
The [protected jobs ADR](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/cloudflare-worker-deployer/docs/adr/0002-protected-deployment-components.md)
selects GitHub admission and a server profile over caller-provided evidence.
Check [substitution](../06-acceptance/update.md#dep-004) and review the
[actual host separately](../06-acceptance/update.md#dep-006).
These are upstream decisions, not new approvals or operational authority.
