# Reading a completion handoff

A developer with a matching tool can ask [what remains](../04-contracts/completion.md)
even without an agent. [CompletionEvidence](../../specs/CompletionEvidence.tla)
models correlation at use, not the production of an
[assessment](assessment.md). An automated verdict is an input, not the
conclusion of a second coverage algorithm.

1. Pin the base and current checkout using the same Git observations as
   [planning](planning.md). A changed commit, dirty index or working
   edit cannot disappear just because the net file diff is empty. Use
   the union of net changes and pending paths from one full plan and
   trace. Project the work and manual routes without
   promoting potential impact into a test selection.
2. Read the independent selection, publication record and delivery.
   File reads and decoding are unobservable preparation. Match the
   observed job exit and report digest. Require admission, the same
   invocation and request, the original order and evidence seals,
   compatible outcome, summaries and findings. The collection summary
   must match the original sealed findings, not just agree with the
   final totals. A retained gap cannot conceal a removed failure. Never reopen paths
   named inside the report, infer the denominator from observed cases,
   call `assess` again or borrow a missing response. `Delivered`
   abstracts these integrity checks.
3. For `SameAttempt` and `SameWork`, compare the live selection and
   current clean source with the published subject, local merge parents,
   tree and full plan and trace. A failure or gap of a correlated job
   remains visible even if review is missing. Retain the original
   decision, not a derived pass for this worktree. No result here
   extends coverage to a different build, profile or revision.
4. `ReviewMatches` requires the exact pair and publication. It cannot
   authenticate the coordinator or determine what a reviewer read.
   `Describe` commits the observation at the final comparison. A late
   retry or edit invalidates the earlier observation. This assumes stable
   ordinary Git and private inputs during a read; it is not a filesystem
   transaction or protection against a writer replacing both controls
   and evidence. Use a new query after a change.

[Host calls](../../../../repo/docs/05-design/agent-feedback.md) can tell
without planning that no handoff was supplied. Only the explicit status
query or a selected handoff needs full qualification. Neither a prompt
nor its absence decides correctness.
