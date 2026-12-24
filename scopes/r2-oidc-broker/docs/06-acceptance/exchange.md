# Exchange checks

## BRK-001

Refines [BRK-001](../03-requirements/exchange.md#brk-001) via [publisherIdentity](../../src/index.js): after [OIDC verification](../../../cloudflare-worker-deployer/src/github-oidc.js), require the protected caller and exact scope on the configured origin.
TLA+: [PublisherAt](../../specs/ExchangePolicy.tla) → [AuthAgrees](../../verification/PublisherAdmission.cfg)

Check absent or conflicting bindings before key lookup, incorrect audience,
workflow, Environment, attempt, origin, bucket, TTL and permission.
An unknown permission is not the same as a denied operation.
The [delivery consumer](../../../cloudflare-worker-deployer/tests/qualify.mjs)
must also succeed through the production default with synthetic bindings.

## BRK-002

Refines [BRK-002](../03-requirements/exchange.md#brk-002) via [exchange](../../src/index.js): observe capture and commit separately around local signing, preserving the original authorization instant and exact child.
TLA+: [Freeze](../../specs/ExchangeLocalSigning.tla) → [LocalSafety](../../verification/LocalSigning.cfg)

Compare exact fields, independent HMAC, derived secret and the fixed vector.
Use controlled clocks to deny stale capture, a backward or unavailable
clock and delivery at or too near expiry. An unexpired child can be delivered
after identity expiry. Require both local and predecessor
[presets](../../tests/test_worker_exchange.py), including deliberate broadening,
unsigned delivery, moved expiry, parent exposure, late completion, held
session, loss and fair progress. The [joint trace](../../../worker-federation/docs/06-acceptance/federation.md#fed-003)
must reject a child with an extra minute.

## BRK-003

Refines [BRK-003](../03-requirements/exchange.md#brk-003) via [fetch](../../src/clock-diagnostic.js): match the exact configured origin, path and method without a query or parent binding.
Predicate: Each isolated request yields either no route, known unavailability or a no-store record containing just four samples with before < capturedAt <= beforeReply < checkedAt. No state from another request participates.

Check response keys and order on the valid route. Require 404 on the
publisher route, wrong origin, query and each parent binding. Cross-check
the two built roles separately. These observations cannot qualify the
production clock.

## BRK-004

Refines [BRK-004](../03-requirements/exchange.md#brk-004) via [Materialize](../../specs/BrokerVersions.tla): the observed image table supplies the [platform port](../../specs/BrokerInterface.tla) used by the [update protocol](../../../cloudflare-worker-deployer/specs/UpdateProtocol.tla), not an in-Worker management API.
TLA+: [Restore](../../specs/BrokerVersions.tla) → [OperatorCanRestore](../../verification/Broker.cfg)

Check the standalone 770 states, refinement and retention. Every eligible
alternative must be enabled and no selection for a different argument can
satisfy this restore. Contrast the [swapped target](../../../cloudflare-worker-deployer/verification/SwappedRestoreTarget.cfg)
and first activation without implicit designation. This is model evidence only.

## BRK-005

Refines [BRK-005](../03-requirements/exchange.md#brk-005) via [issue](../../src/index.js): the signed claim set requests a temporary grant; only R2 can demonstrate effective restrictions at use.
TLA+: [Commit](../../specs/ExchangeLocalSigning.tla) → [LocalSafety](../../verification/LocalSigning.cfg)

Under [separate authority](../07-operations/limits.md), check binding
inheritance, route isolation, capture and response error bounds. Require
successful reads and conditional writes, denied list and delete without a
masking path restriction, and expiry. Record only non-secret observations
for the exact revision. Check rotation, revocation and downstream
[APT acceptance](../../../apt-repository-publisher/docs/06-acceptance/publishing.md#apt-005)
separately. A timer run or locally valid signature cannot supply these results.
