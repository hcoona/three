# What the observations mean

## HTTP examples

[Projection](../../tests/http_projection.py) checks both OpenAPI documents
with their positive and invalid body and header examples. Compare the
decoded UTF-8 bundle's digest with the fixture review, and all three
receipt fields with the corresponding activation. For exchange, use the
issuer's separate call, bucket, permission and lifetime record. One example
tick is 2100 seconds. These six exchange examples are schema data, not
actual Broker observations.

The [native peer](../../tests/deployment.mjs) supplies authenticated claim
classes and in-memory provider replies for three real Deployer requests.
Compare actual responses and calls before projecting to the same model.
The [adapter](../../specs/ObservedRows.tla) checks multiplicity before
applying the original set predicate. The model's only state has
`checked = TRUE`. Conjoining it with the constant predicate makes a
disagreement a state violation; do not accept a TLC configuration error.

## Serving history

[The harness](../../tests/handoff.mjs) uses the compiled Broker image,
the Deployer handler, a synthetic review, one platform version and one
publisher. The shared verifier processes a fresh synthetic publisher
identity with an in-memory key set. An independent signature and field
check returns only normalized actions, bucket and times to the test.
The delivery consumer separately exercises both built default exports.

| Observation | Step in [the replay](../../specs/HandoffReplay.tla) |
| --- | --- |
| Fixture bootstrap, route and restore | Select v0, consume an edge notification, restore v0 separately from observing it. Only v1 enters the real handler. |
| Metadata read, verified upload, deployment POST | Authenticate, infer authorization before upload and binding before send. The peer checks the actual bytes, metadata, fixed destination and sole allocation. |
| Application or lost response | Apply v1 with d1 and confirm the matching tuple, or lose the reply before the simulated late application. No report follows loss. |
| Dispatch and key read | Pin v1 at entry. The scheduler can restore during key lookup or deliver v1 to the edge after restore. |
| Clock input and result | Infer Verify and Prepare before capture. Tick to the first sample, Submit and, if admitted, Freeze. A stale identity denies instead. Signing can finish before the second sample. Commit the observed grant or lose it on expiry. |

In this **different** fixture one tick is 60 seconds from a fresh epoch.
The token ends at 2. Capture at 1 fixes expiry at 3. Delivery at 2 is
allowed; stale capture at 2 and delivery at 3 are not. These samples
are away from subsecond margins except at the rejected deadline.
The [test](../../tests/test_worker_http.py) checks the full event order
and response fields before replay. The cursor advances only on a matching
`LocalNext` transition. A complete witness is an explicit violation
of `NoCompleteMatch` at the final cursor. A mismatch exhausts the
deterministic prefix instead.

Internal steps are possible explanations, not instrumented observations.
Control-plane effects, routing and time are simulated. The older issuer
baseline, fair progress and two-call interleavings have separate finite
checks, not extra observations from this one-call replay. Neither an
unbounded refinement proof nor a hosted deployment follows.
