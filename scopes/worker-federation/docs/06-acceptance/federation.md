# Joint checks

## FED-001

Refines [FED-001](../03-requirements/federation.md#fed-001) via [DispatchFrom](../../specs/WorkerFederation.tla): the platform supplies the edge release to the [exchange](../../../r2-oidc-broker/src/index.js) independently of the [activation receipt](../../../cloudflare-worker-deployer/src/index.js).
TLA+: [DispatchFrom](../../specs/WorkerFederation.tla) → [RefinesSystem](../../verification/FederatedWorkers.cfg)

Keep all 13 [composition cases](../../tests/test_worker_federation.py).
`WrongRouteLocally` preserves both branches in isolation;
`WrongServingPolicy` must violate the joint action at the public Spec.
Require separate witnesses for first dispatch, a delayed route after
restore, late delivery and a usable held child. Reject a phantom bootstrap.
Check both the issuer baseline and the [local composition](../../verification/LocalFederation.cfg).

## FED-002

Refines [FED-002](../03-requirements/federation.md#fed-002) via [deploy_rows](../../tests/http_projection.py): map [deployment](../../../cloudflare-worker-deployer/docs/04-contracts/openapi.yaml) and [exchange](../../../r2-oidc-broker/docs/04-contracts/openapi.yaml) examples and real [Deployer](../../../cloudflare-worker-deployer/src/index.js) responses to the same external decisions.
TLA+: [ResponsesAgree](../../specs/ObservedRows.tla) → [ResponsesAgree](../../verification/ObservedRows.cfg)

Require both sets of nine rows to pass separately. A missing deployment
or repeated exchange violates AllInputs. A foreign order, wrong deployment
or a real change removing the digest comparison from a private source
copy must violate ResponsesAgree. Check the actual substituted bytes
now reach upload and a 200, not an unrelated rejection.

## FED-003

Refines [FED-003](../03-requirements/federation.md#fed-003) via [handoff](../../tests/handoff.mjs): couple the [reviewed upload](../../../cloudflare-worker-deployer/src/index.js) and [local signer](../../../r2-oidc-broker/src/index.js) through controlled selections and measured wire outcomes.
TLA+: [ReplayNext](../../specs/HandoffReplay.tla) → [NoCompleteMatch](../../verification/HandoffReplay.cfg)

For each of the five [histories](../05-design/federation.md#serving-history)
require a full witness and every cursor in order. Reject missing events
before replay. Substituting the selected version at delayed dispatch,
the wrong deployment ID at confirmation or extending the expiry in a
newly compiled Broker must exhaust exactly the preceding prefix, never
reach the witness or count a tool error as rejection.
