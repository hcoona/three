# Serial append refinement

[AppendStep](../../verification/AppendOracle.tla) specifies the
[visible operation](../04-contracts/overflow.md). Its abstract state is
capacity, the input prefix, the bounded sequence and the eviction history.
[The concrete model](../../specs/CircularList.tla) starts with count and
start index zero, empty histories and no pending callback.

| Model step or observation | Realization and check |
| --- | --- |
| `RingSeq` | Read the live slots from `startIndex` in logical order, wrapping at capacity. This must equal `specSeq`, including capacity one. |
| `CallerAdd` / `AddCoreTransition` | [AddCore](../../src/CircularList.cs) writes the slot and commits the count or advances the head before dispatch. This is one visible append under the single-caller assumption. |
| `pendingEvicted` | `Add` passes the old head to `OnOverflow`. Record the item and enumerate the sender **in** the callback, not just after return. |
| `OverflowHandlerReturn` | The observer returns without writing. Clearing callback bookkeeping stutters at the sequence interface. |
| `Done` | Stop at the input bound; no liveness claim beyond a synchronous returning observer. |

The [configuration](../../verification/AppendOracle.cfg) checks refinement
and emits a row at each completed prefix. Use capacities 1–3 and all words
over 1 and 2 of length 0–4. One uninterrupted caller and a returning,
non-reentrant subscriber are required. The [negative configuration](../../verification/ReverseView.cfg)
projects the sequence backwards: two distinct values distinguish it
even though the underlying ring still satisfies its invariants.

[The differential test](../../tests/test_contract.py) builds and loads
[the NuGet consumer](../../tests/fixtures/Program.cs.in). Compare all 93
distinct prefixes against the fresh TLC rows, including the callback view
after overflow. An unchanged count cannot hide an incorrect eviction.
This checks observed implementations within the stated bound, not the
equivalence of arbitrary C# and TLA+.
