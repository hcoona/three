# Completion feedback

Basis: [Agent feedback](../../../../repo/docs/03-requirements/engineering-platform.md#platform-011), [current CI evidence](../../../../repo/docs/03-requirements/ci.md#ci-002) and [independent review](../../../../repo/docs/02-architecture/adr/0012-review-verification-changes-independently.md#decision).

## ENG-015

An agent or developer needs to distinguish current work, the full checks
owed, the observations from a specific automated attempt and the review
still required. An empty diff against a new HEAD cannot answer this for
an earlier base. A [plan](planning.md#eng-009) cannot observe execution
and a [job verdict](assessment.md#eng-013) cannot observe later edits.

Compare the checkout with the pinned base, including commits, index,
working edits and visible additions. Preserve the full plan, possible
impact, unknowns and manual work. Relate a reported outcome only to
the independently selected attempt and exact publication for the
current source and comparison. Distinguish failed checks from gaps.
Do not promote stale, incomplete or conflicting data, a workflow exit
alone or another attempt to a current pass. No second assessment.

Identify a matching review reference separately from job evidence;
a reference cannot prove independence, adequacy, human confirmation
or approval. Missing evidence means not observed, not necessarily
not run. Support a [manual query](../04-contracts/completion.md) even
if no host supports the event. See the [contrasts](../06-acceptance/completion.md#eng-015).
