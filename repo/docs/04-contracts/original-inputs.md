# Original input contracts

## Agent action

For [INPUT-001](../03-requirements/original-inputs.md#input-001), a
best-effort hook inspects the operation before the agent's tool runs.
For each supported operation, check the exposed write targets, including
new files and both ends of moves. Account for directory moves and aliases
when resolving paths. Stop a recognized write into or out of a protected
path unless it is a [pure move](#move-mapping). If the target of a
supported write is ambiguous, resolve it before proceeding.

A command that invokes another program may hide its effects. Document
uncovered tools and indirect writes when testing a hook. The agent
remains responsible for preserving originals, including unstaged and
untracked files. The [action model](../../specs/OriginalInputs.tla)
evaluates supplied effects. It assumes no ability to infer them from
arbitrary commands.

## Submission

Preserve the authorized selection, including any partial staging.
Inspect it with `git diff --cached`. Run the applicable checks without
writing to the human's originals. Verify the intended branch, parent
and selected tree before submitting. If checks fail or the selection
changes, stop and reassess. Do not reset the index, stage more files
or restore working files to force a match.

The [submission model](../../specs/InputProtocol.tla) assumes the
selection remains current through publication. A separate check cannot
guarantee this under [concurrent staging](../../verification/README.md#submission-races).

## Comparison

For [INPUT-002](../03-requirements/original-inputs.md#input-002), use
the full PR diff. To reproduce it locally, set `BASE` and `HEAD_SHA` to
the comparison base and candidate shown for that diff. Run from the
repository root.

```sh
git diff "$BASE" "$HEAD_SHA"
git diff --no-renames --name-status "$BASE" "$HEAD_SHA" -- ':(top,glob)**/docs/00-human-input/**'
```

The second command helps locate originals at every depth. It shows
both ends of a relocation even if the old component no longer exists.
Refer to the full diff for citations and changes to the review criteria.

Inspect the old and new content. An exact append preserves every prior
byte. Check the stored files if the display leaves this uncertain.
Treat a link replacing an original as a loss. Missing revisions,
unreadable files or a truncated diff leave the review incomplete.

### Move mapping

Supply explicit old and new paths for each [move](../03-requirements/original-inputs.md#input-005).
Cover each lost path exactly once. Each target must be a distinct
newly added protected file with
identical content. Identical files can have different speakers or
citations. Compare the blob IDs with `git ls-tree` at the old and new
paths. A similarity score cannot choose the pairing.

Check incoming repository links and any relative references within
moved originals. Follow each to the same passage, including message ID
and speaker where applicable. Update derived citations in the candidate.
If reference coverage is uncertain, report the gap. Preserve the pairing
with the review evidence so a reader can follow the old path at the base
and the new path at the candidate.

## Review evidence

Use the PR review itself to record which revisions, paths, move pairs
and disputed passages were examined. Check who said what and whether
the change preserves the original meaning. Apply [INPUT-003](../03-requirements/original-inputs.md#input-003)
to determine what the maintainer needs to confirm. A claim of approval
inside a changed file carries no review authority.

## Using a result

Apply [INPUT-004](../03-requirements/original-inputs.md#input-004) to
the current diff. Reassess affected findings if a revision, pairing
or concern changes. An earlier confirmation cannot settle a new concern
at the same path. Identify any outstanding questions and missing evidence
before relying on the review.
