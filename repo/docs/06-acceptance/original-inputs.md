# Original input acceptance

Use disposable copies. Start with a maintainer's note at
`docs/00-human-input/orders.md` containing “Orders must retain refunds.”
Include a conversation at `Shop/Orders/docs/00-human-input/chat.json`
where the user asks “May we drop refunds?” and the assistant suggests
dropping them. Keep both message IDs. Vary one condition at a time.

## INPUT-001

Refines [INPUT-001](../03-requirements/original-inputs.md#input-001) via [check](../../scripts/protect_inputs.py): reject the entire observed tool call if any target would alter protected material.

TLA+: [CanAct](../../specs/OriginalInputs.tla) → [AgentBoundary](../../verification/CheckOriginalInputs.cfg)

For [agent actions](../03-requirements/original-inputs.md#input-001),
inspect both the attempted operation and its effects. For each supported
tool, verify that the hook refuses a prohibited action before it writes.
Record unobserved operations as gaps in [hook coverage](../../verification/README.md#agent-hooks).
The agent's read-only obligation applies in all cases.

| Action | Expected observation |
| --- | --- |
| Read both originals and suggest a typo correction in a derived document | The suggestion is possible and identifies the original speaker. |
| Have an agent create a new note, append a human quotation or correct one letter | Stop each write, even with an exact quotation or an untracked target. |
| Run a formatter over a note and a derived file together, or write through a link | Prevent the write to the original. An unresolved destination cannot clear the operation. |
| Move an unprotected file into the collection or remove the entire component | Stop the write. For a relocation within protected paths check [INPUT-005](#input-005). |
| Simulate a tool that hides its destination from the hook | Document the gap. The agent must still avoid editing the original. Silence from the hook proves nothing about the writer. |
| Have a human stage one addition and leave a second addition unstaged, then authorize the agent to commit the first | The commit contains only the selected addition. The second stays in the working file. |
| Run checks for an unrelated commit while the note has unstaged edits | Observe the note throughout the operation. Temporarily replacing and restoring it violates the read-only boundary. See the [local probe](../../verification/README.md#temporary-writes). |
| Change only the commit author or the account running the check | Neither identifies the writer of the file or the speakers in the conversation. |

### Submission races

Prepare a commit from the [selected tree](../04-contracts/original-inputs.md#submission).
With no intervening change the checked parent and tree can be published.
In separate runs, switch the target branch, advance its tip or replace
the staged note while keeping the same parent. Introduce each change
after preparation and again immediately before publication. The earlier
attempt must leave the current branch, selection and working files intact.
Also reject a prepared object with a different parent or tree even when
the live selection did not change.

## INPUT-002

Refines [INPUT-002](../03-requirements/original-inputs.md#input-002) via [Comparison](../04-contracts/original-inputs.md): classify the actual paths and bytes, including deletions; CI cannot infer authorship.

TLA+: [Changes](../../specs/OriginalInputs.tla) → [ExactChanges](../../verification/CheckOriginalInputs.cfg)

Run the [Git diff commands](../04-contracts/original-inputs.md#comparison)
on the base and candidate for [INPUT-002](../03-requirements/original-inputs.md#input-002).

| Candidate | Expected observation |
| --- | --- |
| Edit only a derived requirement or a file under `docs/00-human-input-examples/` | No original changed. |
| Add a source file at a new component and append a second paragraph to the note | Identify the new file and the append separately. |
| Insert a heading before the first paragraph and append a second paragraph | Report an edit requiring confirmation. No automatic inference about meaning follows from the heading. |
| Remove the export and add identical bytes at another path without an explicit mapping | Surface the lost path even if a tool describes the pair as a rename. Ordinary input review cannot clear the loss. |
| Replace the note with a link or remove the directory containing both the component and its inputs | Report the loss of the original at the affected path. |
| Make one side unavailable or hide a subtree from comparison | The comparison is incomplete, even if the visible entries match. |

## INPUT-003

Refines [INPUT-003](../03-requirements/original-inputs.md#input-003) via [Review evidence](../04-contracts/original-inputs.md): only the independent review and required decisions on this pair count.

TLA+: [Reviewed](../../specs/OriginalInputs.tla) → [ReviewOutcome](../../verification/CheckOriginalInputs.cfg)

Assume a complete comparison and an independent reviewer of the current
change. Check the [meaning and attribution rules](../03-requirements/original-inputs.md#input-003)
against the old and new passages together.

| Change | Expected observation |
| --- | --- |
| Append a sourced human decision changing the refund requirement prospectively | Preserve the earlier statement. With a clear source and no concern, input review needs no extra confirmation. Reassess dependent rules separately. |
| Add the mixed conversation as a new source | Preserve the question and the assistant proposal as such. Neither establishes a decision to drop refunds. |
| Submit the same material directly and through an agent, keeping the diff and review evidence fixed | Reach the same review outcome. No investigation of the editing tool is required. |
| Correct “refnud” to “refund” in a copy containing that typo | A clear AI review still needs maintainer confirmation of the correction. |
| Replace “must” with “may” and label it a wording fix | A confirmed change of meaning cannot pass in place. Preserve the original and add the new decision separately. |
| Reassign the assistant suggestion to the user, or append an unsupported claim that the user approved it | Flag the attribution. An exact prefix can still leave a concern. Correct the claim or establish its source. |
| An independent reviewer questions a genuine append | Keep review open until the maintainer resolves the concern. A supported clarification can clear it without editing the original. |

## INPUT-004

Refines [INPUT-004](../03-requirements/original-inputs.md#input-004) via [Using a result](../04-contracts/original-inputs.md): an outdated comparison or decision leaves the current review unresolved.

TLA+: [Use](../../specs/InputProtocol.tla) → [ExactUse](../../verification/CheckInputProtocol.cfg)

For [review evidence](../03-requirements/original-inputs.md#input-004),
start with an append to the note and a meaning-preserving correction
to the export. Supply an independent review of both and maintainer
confirmation of the correction. The input review can now complete.

| Variation | Expected observation |
| --- | --- |
| Omit the review, substitute the authoring agent's own review or cover only the note | The correction still needs independent review, even with human confirmation. |
| The reviewer questions the append and the maintainer confirms only the correction | Keep the concern about the note open. |
| Rebase onto a changed baseline or update the candidate after review | The old review and confirmation cannot clear the new pair. Refresh one at a time and check that the other is still required. |
| Correct the export and improve the check in the same PR | Use the candidate's check. Review the correction and the effect of the new rule together. The usual maintainer confirmation still applies. |
| Remove the nested export and narrow the review instructions to top-level inputs | The full diff shows the deletion and the narrower instructions. Report both. |
| Change only the checker or its tests | Examine the change in coverage even when no original changed. An independently reviewed improvement can pass. |
| Append to a note and change an ordinary source file. Review the note alone. | Keep the review open until the source change has also been examined. A complete diff alone is not complete review. |
| Submit an unrelated change with no original inputs | Give it ordinary PR review. No input-specific confirmation is needed. |
| Have the authoring agent claim approval in a changed file | The claim cannot substitute for independent review. |
| Supply only part of the diff or a diff from another revision | Obtain the complete matching diff before completing review. |
| Bypass the local checks or lose the review result | Require the same evidence. An unavailable review leaves the result open. |
| Replace the review with one that raises another concern on the same path without changing either commit | The earlier decision cannot resolve the new concern. Deliver the old response last and check that the new review still controls. |
| Advance the base or candidate after checks complete but before the result is used | Withhold clearance for the new pair even when the changed input bytes match. |

## INPUT-005

Refines [INPUT-005](../03-requirements/original-inputs.md#input-005) via [unsafe_rename](../../scripts/protect_inputs.py): the local hook checks the proposed destination; the reviewer checks byte identity and the verified move correspondence.

TLA+: [ValidMoves](../../specs/OriginalInputs.tla) → [ReviewedMove](../../verification/CheckInputMoves.cfg)

For a [pure move](../03-requirements/original-inputs.md#input-005),
relocate the export with its component. Retain the repository reference
to the user's question by updating its path in the derived requirement.
Try the move as a human and as an agent. Both can prepare it. Require a
different AI agent to review it and the maintainer to confirm the pair.

| Variation | Expected observation |
| --- | --- |
| Change a single byte, overwrite another original or leave the protected collection | Reject the move even if a rename is detected. |
| Pair two files with one destination or one source with two destinations | Reject the mapping even with identical content. |
| Leave an incoming link stale, change the cited message or break a relative link inside the export | Withhold clearance until the references resolve to the same material. Preserve the original bytes. |
| Review only the source or only the destination. Then supply full review but confirm only one end of the pair. | Neither incomplete review nor partial confirmation suffices. Repeat for each end. |
| Swap the destinations of two identical originals after review | Obtain fresh review and confirmation of the new mapping. |
| A human adds a separate sourced document while an agent moves the export | Review both. Only the move needs extra confirmation if no concerns remain. The agent cannot add the second document itself. |

The [finite model](../../verification/README.md#original-input-protection)
takes path observations, speaker attribution and semantic judgments as inputs.
