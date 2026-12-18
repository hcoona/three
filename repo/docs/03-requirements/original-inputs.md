# Original input protection

Basis: [Initial idea](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_initial-idea.md#2026-12-14-wave-1), items 2 and 4, with the maintainer clarifications below.

An agent can help a human submit a source document without acquiring
permission to edit it. A reviewer needs to see what changed, who said
what and which decisions still require a human.

## Intent and constraints

Items 2 and 4 of [Initial idea, Wave 1](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_initial-idea.md#2026-12-14-wave-1)
call for traceable sources, hooks restricting agent edits,
append-only input with limited corrections and an additional AI reviewer
on pull requests. [Wave 3](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_initial-idea.md#2026-12-14-wave-3)
identifies mixed authorship in the conversation export.

Agent summary of the maintainer's decisions, 2026-12-16. Humans write
the originals. Agents may check and commit human-supplied material and
propose changes elsewhere. The maintainer must confirm in-place corrections
and resolve review concerns. Clear, uncontested additions and appends need
no extra approval specific to input protection. The maintainer permits
both people and agents to relocate originals with an explicit one-to-one
mapping, unchanged content, updated repository references, independent
AI review and maintainer confirmation. The maintainer agreed to review
Git diffs directly, excluded investigating the editing tool from PR
review and proposed best-effort interception of agent writes.

The [division of responsibilities](../01-governance/repository-checks.md#where-a-rule-belongs)
informs the safeguards, including how to handle missing paths
and stale reviews. The [current rule](../01-governance/document-governance.md#original-input)
applies today. The [architecture](../02-architecture/input-protection.md)
and [contracts](../04-contracts/original-inputs.md) describe the
[agent hook](../01-governance/repository-checks.md#agent-write-checks)
and how to review changes.
The [model checks](../../verification/README.md#original-input-protection)
exercise the requirements under explicit assumptions.

## INPUT-001

Protect original material under `docs/00-human-input/` at each
[documentation scope](../02-architecture/documentation-layout.md#directories-by-purpose).
Agents must leave the content intact. The only permitted change to the
collection by an agent is a [pure move](#input-005). This rule covers
indirect and temporary writes, including checks that replace a working
file and later restore it.

Rely on agents to follow this rule. Use a best-effort agent hook to
block recognized violations before execution. Test and document which
actions it can see. A missed action remains subject to the same rule.

Reading, checking and proposing a correction elsewhere remain possible.
When authorized to commit, an agent must preserve the human's selection,
including any partial staging, and leave the original files intact.
[Exercise both permissions](../06-acceptance/original-inputs.md#input-001)
with the same material. Neither a silent hook nor the Git history can
establish who performed a particular write.

## INPUT-002

Use the [Git diff](../04-contracts/original-inputs.md#comparison) to find
every affected original on either side of the change, including nested
scopes that disappear from the catalog. Identify each new file, exact
append, other edit and missing original by path. An append retains the
entire prior content as a prefix.

A missing original or replacement by an indirect reference cannot pass
as a correction. An incomplete comparison cannot establish an unchanged
collection. [Compare the same examples](../06-acceptance/original-inputs.md#input-002)
with and without the baseline available.

Reconcile lost paths with [explicit moves](#input-005). A rename suggested
by a comparison tool carries no authority.

## INPUT-003

Every PR change to original material requires review by an additional
AI agent independent of the authoring work. Review the full change for
source, attribution, qualifications and preservation of prior meaning.
Whether an agent edited the file is outside the scope of PR review.

For example, a human can record a conversation containing agent output.
Check who made each statement and distinguish a question from a decision.

Apply the following conditions to each affected input. An unresolved
source, a disputed interpretation or missing evidence leaves the review
open. A confirmed change to prior meaning requires a new entry that
preserves the old one. Approval cannot turn a rewrite into a correction.

| Observation | Evidence needed after independent review |
| --- | --- |
| New file or exact append | Clear source and no outstanding concern. |
| In-place correction, including a correction combined with an append | Maintainer confirmation that the correction preserves meaning and attribution. |
| [Pure move](#input-005) | Maintainer confirmation of the mapping and updated references. |
| Concern about any change | Maintainer resolution addressing the concern. |

Check [corrections, attribution and disagreements](../06-acceptance/original-inputs.md#input-003).
Completing this review grants no new authority to the statements in a
source. Follow the [decision process](../01-governance/document-governance.md#maintaining-decisions-and-current-rules)
when adopting a proposal.

## INPUT-004

During [ordinary PR review](../01-governance/repository-checks.md#where-a-rule-belongs),
inspect the complete diff, including [changes to the evaluation criteria](../01-governance/repository-checks.md#reviewing-changes-to-checks)
even when no original changed. Review and confirmation must cover the
same baseline, candidate and move mapping. Reassess when any of them changes.
Partial coverage, a missing independent review or a stale confirmation
cannot establish completion. [Vary the evidence](../06-acceptance/original-inputs.md#input-004)
while keeping the proposed text fixed.

This result covers input protection only. It neither authorizes a merge
nor verifies the downstream changes required by [traceability](../01-governance/traceability.md#following-a-change).

## INPUT-005

A person or an agent may relocate an original to a new protected path.
Pair each disappearing path with exactly one new path. Each destination
has one source. Keep the stored bytes identical and update repository
references in the same change. Preserve message IDs, speakers and the
passages the references identify. If moving a file would break a link
inside an original, find a placement that preserves it or leave the
original in place.

An agent can prepare the move and adjust derived references. Independent
AI review and maintainer confirmation must cover both ends of each pair.
Other human contributions in the same PR retain their own review
requirements. Check [moves alongside additions](../06-acceptance/original-inputs.md#input-005).
