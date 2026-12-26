# Local communication

Basis: [Single-user host](organization.md#la-req-001), [controller ownership](organization.md#la-req-003), [actor-bound tools](organization.md#la-req-009), [epoch admission](organization.md#la-req-013) and [finalization](organization.md#la-req-015).

Agent summary, 2026-12-26: the maintainer requested a root-cause fix
for problems in our implementation. [Three #2696](https://github.com/hcoona/three/issues/2696)
is the agent's reproduction, not a maintainer specification of the fix.
The following is a local refinement of those guarantees.

## LA-REQ-019

**Local pipe admission and lifetime**

On a [supported host](../04-contracts/runtime.md#local-pipes), a long
Linux temporary path must not prevent local coordination or launching
a verification or runtime root. Use the same run or launch identity
at both ends, with current-user-only access. Keep the name bound to
its intended directory through cleanup.

If the first coordinator listener cannot bind, report failure without
consuming an epoch or dispatching peers. Binding alone must not admit
tool requests. Reserve all three root streams before recording launch
intent or starting the child. Release partial reservations on failure.
On orderly stop, drain the handlers before retiring their address.
Neither a connection nor a lost reply permits replay or overrides
the [channel fence](organization.md#la-req-008).
