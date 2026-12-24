# Reviewed Broker updates

[Three #2351](https://github.com/hcoona/three/issues/2351) fixes the protected
deployment, single target, receipts and independent recovery.

Basis: [Three's update decision](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/cloudflare-worker-deployer/docs/adr/0001-broker-update.md) adds call correlation; the [protected jobs decision](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/cloudflare-worker-deployer/docs/adr/0002-protected-deployment-components.md) assigns approval and artifact provenance to GitHub.
Basis: [Hosted protocol and stop](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/cloudflare-worker-deployer/docs/hosted-verification.md#protocol), [operator fixtures](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/tests/private/app/cloudflare-worker-deployer/dashboard-token.test.mjs) and [tool pins](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/cloudflare-worker-deployer/scripts/provision-broker.mjs#L212-L253) and [build](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/cloudflare-worker-deployer/package.json) are inherited.

Basis: [Administrator allocation](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/cloudflare-worker-deployer/docs/contracts/README.md#L65-L76) and the [optional isolated transport check](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/cloudflare-worker-deployer/docs/hosted-verification-ledger.md#L60-L79) with its [original matrix](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/tests/private/app/cloudflare-worker-deployer/cf-deploy-guard.integration.mjs) are inherited qualifications.

[Output substitution](https://github.com/hcoona/three/issues/2651), [sibling dependencies](https://github.com/hcoona/three/issues/2668), [entry binding loss](https://github.com/hcoona/three/issues/2666),
[late callbacks](https://github.com/hcoona/three/issues/2667) and [skipped pin checks](https://github.com/hcoona/three/issues/2656) motivate the development tests, not additional release authority.

## DEP-001

For each admitted call, upload the exact reviewed bytes without activating.
Deploy only this upload's version at 100% as the only entry. Report the
source revision, Worker version and deployment ID together only after
confirming that allocation on this deployment. A timeout after submission
is not cancellation. Progress assumes fair, loss-free responses, enough
IDs and no provider failure. Independent calls can overlap, even with
the same revision and bytes. No last-writer, deduplication or rollback promise.

## DEP-002

Build three self-contained ESM modules. Each must load alone, without
source files, installed packages or either other output. The Deployer,
production Broker and clock diagnostic must serve their respective routes.
Both configured default exports must complete their respective application
calls. Never accept a filename, a failure path or a named factory alone.

## DEP-003

The Linux operator adapter qualification requires Node 26.15.0, Undici
8.14.1 and the known cf 1.1.0 graph. Check the entry, distribution and
resolved dependencies, not just a package version. Admit only verified
module roots. Missing or substituted inputs cannot skip a required check.

## DEP-004

Only the dedicated protected GitHub deployment identity may cause an upload.
Match its run, signed source and the exact module to the unique unexpired
artifact for the fixed profile. No caller-selected target, settings or
review evidence. A valid publisher identity cannot grant deployment.

## DEP-005

The separate bootstrap adapter bounds write dispatches and actual request
starts independently to twelve apiece. Refuse unexpected targets, redirects
and retries after a mutation HTTP or transport failure. Once stopped,
reject new dispatches and abort even the late start of a previously
accepted request. A local preflight is not an authorization or a
replacement for effect accounting.

## DEP-006

Only an administrator with specific authority provisions the resource,
bootstraps or maintains the Deployer and handles exceptional recovery.
Routine updates are protected roll-forward jobs. Preserve separate approval,
immutable preparation, reconciliation and the independent break-glass path.
An administrator can select an eligible designated release but cannot infer
a fence for outstanding commands from a successful restore. For **both**
bootstrap and restore, require the [original one-entry allocation](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/cloudflare-worker-deployer/docs/contracts/README.md#L65-L76):
only the requested version at 100%. Even an extra 0% entry is forbidden.

## DEP-007

The job client sends the prepared bytes once for the intended audience,
does not follow a deployment redirect and reports ambiguous outcomes as
unknown. Keep confirmed IDs visible if writing the summary fails. A bounded
identity diagnostic after denial is not a retry or proof about the first call.

## DEP-008

Local bootstrap preparation binds the intended module, route settings and
fixed identity profile without embedding secrets. Invalid input or a failed
copy must not report a prepared output.

## DEP-009

Only verified active, matching operator input can reach the guarded helper;
never expose it in command arguments or diagnostics. A stop request rules
out reporting a successful handoff even if the child subsequently exits zero.
A failed attempt to signal its group is not evidence of termination.

## DEP-010

Retain the optional isolated Linux rehearsal of the pinned CLI, system
pipe and guard together. Observe physical requests, delegation, module
loading on error and internal replay. Dispatch doubles and the separate
provisioning client cannot establish this result. It is not a hosted
qualification or a routine development command.
