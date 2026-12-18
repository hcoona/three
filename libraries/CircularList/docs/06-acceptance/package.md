# IO.Github.Hcoona.Collections.CircularList acceptance

## RING-001

Refines [RING-001](../03-requirements/package.md#ring-001) via [AddCore](../../src/CircularList.cs): commit the new FIFO suffix and eviction before calling the observer. See the [state mapping](../05-design/overflow.md).

TLA+: [CallerAdd](../../specs/CircularList.tla) → [Refines](../../verification/AppendOracle.cfg)

Build a consumer of the generic circular list. Its assembly must come from the tested package. A full ring must evict the oldest item and raise the expected overflow event.

Contract and invariant verification coverage is recorded in [validation and formal verification](../../docs/06-acceptance/validation.md).
