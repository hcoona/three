# Original input protection

A human stages one paragraph of a new note and leaves a second unstaged.
An agent moves a component together with its conversation export.
The agent can submit the selected paragraph and relocate the export.
The reviewer needs to see both ends of the move, the updated citations
and the new note.

## Before a write

[Agent instructions](../../../AGENTS.md) make original content read-only.
A [pre-action hook](../04-contracts/original-inputs.md#agent-action)
can catch a mistaken edit when the host exposes its target in time.
We trust the agent to respect the same rule through other tools.
A later diff can reveal a changed passage even when the hook missed it.
It cannot identify the writer or reveal a temporary write that was undone.

## Submission

Preserve the [human's selection](../04-contracts/original-inputs.md#submission).
In this example the second paragraph stays in the working file. If
[local checks](../01-governance/repository-checks.md#before-a-commit)
could [temporarily replace that file](../../verification/README.md#temporary-writes),
run them on a separate copy of the selection. Keep both the original
and the selection intact.

## PR review

The independent reviewer starts from the [full Git diff](../04-contracts/original-inputs.md#comparison)
on every PR. This works even when the PR removes the component from the
catalog. Review [changes to the checks](../01-governance/repository-checks.md#reviewing-changes-to-checks)
in the same pass.

For the export, the independent AI reviewer checks the old and new paths,
stored content, and citations down to the message and speaker. The
maintainer confirms the move. For the note, the same reviewer checks
source and attribution. A clear, uncontested addition needs no extra
confirmation. Apply the [same rules](../03-requirements/original-inputs.md#input-003)
if the PR changes after review.

The [model](../../verification/README.md#input-protocol) checks which
submissions and review outcomes meet these requirements under stated
assumptions. It cannot establish hook coverage or enforce PR review.
