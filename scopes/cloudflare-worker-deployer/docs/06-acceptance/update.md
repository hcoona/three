# Update checks

## DEP-001

Refines [DEP-001](../03-requirements/update.md#dep-001) via [deploy](../../src/index.js): only an exact allocation for the pinned upload yields a receipt, even when [the next call](../../tests/deployment.test.mjs) has already returned.
TLA+: [Confirm](../../specs/WorkerUpdateComposition.tla) → [ReportsMatchHistory](../../verification/Composition.cfg)

Test the first and later activations, ID-only create, conflicting versions,
multiple entries (even at zero percent), redirects and ambiguous replies.
The [preset suite](../../tests/test_worker_deployment.py) must distinguish
`SameBytesSystem` (passes) from `SameBytesProtocol` (wrong upload at send),
loss before late activation, a superseded receipt and both fair progress
cases. The [version port](../../../r2-oidc-broker/specs/BrokerVersions.tla)
is a provider assumption.

## DEP-002

Refines [DEP-002](../03-requirements/update.md#dep-002) via [build](../../package.json): compile the Deployer, [exchange](../../../r2-oidc-broker/src/index.js) and [diagnostic](../../../r2-oidc-broker/src/clock-diagnostic.js), then import only the three copied files as application modules.
Predicate: Each file maps to one expected role in independent requests. Compare the exact inventory, status matrix and configured default results; this is a property of these fixed artifacts, not of rollout order.

For deployment, exchange and clock requests respectively, require
`401/404/404`, `404/503/404`, `404/404/200`. Check challenges, no-store
and body shape as applicable. The [consumer](../../tests/qualify.mjs)
must reject the diagnostic emitted under the exchange name. Also require
two configured **default** entry successes with independent synthetic
identities and the actual Broker bytes. Dropping either environment at
the entry still passes the role matrix and named calls but fails here.
For ordering see the [handoff](../../../worker-federation/docs/06-acceptance/federation.md#fed-003).

## DEP-003

Refines [DEP-003](../03-requirements/update.md#dep-003) via [pinnedCfFiles](../../cli/provision-broker.mjs): the [test profile](../../tests/adapter-runtime.mjs) selects the [locked graph](../../verification/adapter/.mise/locks/npm-cf/1.1.0/aube-lock.yaml) without changing production lookup or [allowed roots](../../cli/cf-module-allowlist.mjs).
Predicate: Eligibility is equality of a fixed runtime and dependency tree against the pins. Neither which workspace line calls first nor a matching top-level version proves it.

Check the real [loader](../../tests/cf-module-allowlist.test.mjs), a modified
[resolved dependency](../../tests/installation-fixture.mjs), a symlink outside
the verified tree and [two loopback 421 responses](../../tests/provision.test.mjs).
Without the pinned runtime four selected cases must fail; missing cf
must fail three. Do not skip, relax the hashes or launch the executable.

## DEP-004

Refines [DEP-004](../03-requirements/update.md#dep-004) via [approvedArtifact](../../src/index.js): after [identity verification](../../src/github-oidc.js), bind this run and [profile](../../src/profile.js) to this request's revision and decoded bytes.
TLA+: [ReviewedRequest](../../specs/DeploymentAdmission.tla) → [PolicyAgrees](../../verification/Admission.cfg)

Check 1,152 decisions. Deny altered bytes, a crossed role, stale,
ambiguous or foreign artifacts and profile changes before upload.
Require 503 for unavailable metadata. Compare with the
[implementation control](../../../worker-federation/docs/06-acceptance/federation.md#fed-002)
that admits altered bytes.

## DEP-005

Refines [DEP-005](../03-requirements/update.md#dep-005) via [installDeployGuard](../../cli/cf-deploy-guard.mjs): separate dispatch and start counts and a latched stop constrain [observed callbacks](../../tests/cf-deploy-guard.test.mjs) compared with the [TLC output](../../tests/test_worker_deployment.py).
TLA+: [Handle](../../specs/MutationGuard.tla) → [Bounded](../../verification/GuardOracle.cfg)

Check the two thirteenth events separately, and read/write after a
redirect, wrong target or transport error. Match every prefix of
[the table](../../verification/guard.json) to TLC and to actual guarded
callbacks. `OneMoreWrite` must violate Bounded and `ReopenGuard` Sticky.
Keep the separate one-create behavior of `guardedFetch` and the pinned
client test. [Late callback controls](https://github.com/hcoona/three/issues/2667).

## DEP-006

Refines [DEP-006](../03-requirements/update.md#dep-006) via [Restore](../../../r2-oidc-broker/specs/BrokerVersions.tla): the provisioned platform must keep the requested known-good version eligible independently of the protected deployment job.
TLA+: [Restore](../../specs/WorkerUpdateComposition.tla) → [OperatorCanRestore](../../verification/Composition.cfg)

For an explicitly authorized operation follow the [review boundary](../07-operations/limits.md).
Reject an unprotected job, substituted artifact, mismatched profile,
unapproved target or unavailable recovery binding. Record the requested
and confirmed version IDs and unsettled commands. A dry run or historical
activation is not actual recovery of this revision.

## DEP-007

Refines [DEP-007](../03-requirements/update.md#dep-007) via [deploy](../../cli/deploy.mjs): the client reports only the matching confirmation; an [identity control](../../cli/deployment-denial.mjs) cannot repair a missing receipt.
TLA+: [LoseReply](../../specs/DeployerSteps.tla) → [NoSuccessAfterLoss](../../verification/Deployer.cfg)

Run the client only against the synthetic transport. Require exact bytes,
audience and receipt escaping. A missing ID, stalled body or transport loss
must not retry or report success. A failed summary after confirmation must
retain the IDs and report the summary failure. A proxy denial must not
trigger the [application control](../../tests/deployment-denial.test.mjs).

## DEP-008

Refines [DEP-008](../03-requirements/update.md#dep-008) via [prepare](../../cli/prepare-bootstrap.mjs): the local descriptor identifies one module and its role, route settings and binding declarations.
Predicate: Check the final temporary package against its supplied module and profile. No remote or concurrent state participates in this input/output comparison.

Require the reviewed module contents, no preview, no exposed Broker
route or secret values, the fixed Deployer identity, an independently
computed [profile digest](../../tests/profile.test.mjs), and clean failure
on invalid account or copying error.

## DEP-009

Refines [DEP-009](../03-requirements/update.md#dep-009) via [deploySecrets](../../cli/deploy-dashboard-token.mjs): verifyAndDeploy checks the active token identity first; the child receives stdin and cannot confirm after timeout or interruption.
TLA+: [ZeroExit](../../specs/OperatorHandoff.tla) → [Confirmed](../../verification/OperatorHandoff.cfg)

Require rejection before transfer on an invalid or inactive identity.
Use substituted streams and a local process peer for hidden input, pipe,
group signaling and timeout cases. Distinguish a failed signal from proven
termination. The [late callback](../../tests/dashboard-token.test.mjs)
must reject a zero exit after stop. `PrematureInput` and `IgnoreOperatorStop`
must violate Authorized and Confirmed respectively.
