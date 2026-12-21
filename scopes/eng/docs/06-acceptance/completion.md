# Inspecting completion evidence

## ENG-015

Refines [ENG-015](../03-requirements/completion.md#eng-015) via [InspectAsync](../../src/AgentStatus.cs): join the current [plan](../../src/Planning.cs) and [reported decision](../../src/AgentEvidence.cs) to independent pins at use, retaining review as a different observation.
TLA+: [Describe](../../specs/CompletionEvidence.tla) → [ExactStatus](../../verification/CompletionOracle.cfg)

Compare [CLI observations](../../tests/test_completion.py) with the
finite [model](../../verification/README.md#completion-feedback).
Distinguish an idle checkout, edits after verification and a new
commit with the same tree. Stage an edit and restore the working bytes
without unstaging. Against HEAD, retain the path, current owner and
linked requirement even with no net diff. Count a staged addition
removed on disk without claiming to have verified its contents.
Replace a file by a directory and vice versa. Keep the deletion and
new path distinct and detect subsequent changes to the child.
Keep manual IDs and a review gap visible
beside a passing job. Report a failure and a gap together. Try a late
delivery after reselecting the attempt, a different merge or review,
an altered receipt and a missing, damaged, symbolic or hard-linked file.
Remove a failure or gap from every summary but leave it in the sealed
observations. Reject the contradiction even with a fresh digest. Never infer
scope from a report when planning failed. Check the installed tool
as well as the [host boundary](../../../../repo/docs/06-acceptance/engineering-platform.md#platform-011).
