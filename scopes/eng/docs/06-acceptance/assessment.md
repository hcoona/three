# Full assessment cases

## ENG-013

Refines [ENG-013](../03-requirements/assessment.md#eng-013) via [Decide](../../src/Assessment.cs): reconcile the current full plan and sealed selections with all observed cases, process exits, links and adapter handoffs before issuing a single automated verdict.
TLA+: [Decide](../../specs/AttemptVerdict.tla) → [ExactVerdict](../../verification/AssessmentOracle.cfg)

[Compare actual assessments](../../tests/test_assessment.py) with the
model. Submit freshly sealed passing, failed and incomplete observations,
not only invalid hashes. Vary duplicates, conflicts, child findings,
unknown history, extra items, a stale receipt, missing work and manual
obligations. Repeat with a changed projection after selection. Removing
a case together with its result or a confirmed message together with
its exit cannot pass. Between admission and stage closure, substitute
a sibling .NET command, lose the Node runtime or discovery identity,
remove a worker timing or interpreter path, or change a projected
child count. Remove a helper's input inventory even when other
targets cover the same files. Repeating a valid TLC observation
keeps one link without losing a journal row. Substitute a selected
sibling as the parent of an unrouted configuration, lose a repeated
observation, remove a source mapping or drop one of two witness
bindings. These changes must not qualify.
Also [seal a partial C# witness](../../tests/test_assessment.py)
*before* the checkpoint. Omit one matching row, a target's links or
its source map. A malformed sibling source is not a complete map.
Give a failing sibling a file or method with an unpaired JSON surrogate.
Require a decision with both its failure and a binding gap even when
integrity matches. Reject duplicate IDs but accept a reordered set.
Accept a complete map on which one target compiled the file but
reports no such method.
Seal a plan with an extra conventional Node test file. Also drop the
file from only one runtime's selection, roster or compiler step. No
other runtime can discharge it. Use a member named `tests` with both
a Vitest and a delivery witness. Neither a neighboring case nor an
unconfirmed delivery file can supply the binding. Contrast a nested
`read` with a literal `neighbor > read` yielding the same case ID.
Omit a planned pytest module in one environment or change only its
session paths. Preserve a separate failure and reject the gap even
with freshly sealed inputs. Leave the project union intact but remove
an indexed test file from its issuing session. A different worker
reporting that file cannot supply the binding. Cover every model slot.
[Check three distinct model exits](../../tests/test_companion_verdict.py)
against [CompanionVerdict](../../verification/CompanionVerdict.cfg).
Keep a failed peer even beside an absent exit. Reject an early
companion, a borrowed ticket or an unbound configuration even when
the logical model suite and project module union match.
[Drop, empty or rename an assignment](../../tests/test_companion_verdict.py)
before sealing while retaining every reply and selected phase. Require
unknown scope and the specific logical selection gap for shared and
isolated work. Contrast a missing reply with intact assignments and
module inventory: known scope, but incomplete execution.
Check the actual acquisition seals and fresh contradictory
records independently. Confirm the [plan cases](../../../../repo/docs/06-acceptance/engineering-platform.md#platform-004)
and [delivery cases](../../../../repo/docs/06-acceptance/engineering-platform.md#platform-009).
