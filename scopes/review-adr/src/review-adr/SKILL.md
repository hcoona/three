---
name: review-adr
description: Review a proposed or changed architecture decision record (ADR) for source attribution, decision scope, tradeoffs, supersession and verification gaps.
---

# Review an architecture decision

Find the record's owning scope, local ADR guide, index and any inherited
template. Use the consumer's conventions. When reviewing a diff, compare the
previous decision with the proposed wording.

- Trace the decisive claims to their sources. In a conversation, distinguish
  a request, a question, an agent proposal and an explicit endorsement.
  Cite the speaker and the specific passage for any disputed attribution.
- Compare the options against the same drivers. Identify a concrete case
  where an unstated assumption could change the choice or its scope.
- Follow the decision into affected rules and consumers. Check whether the
  status, index and replacement links agree about which choice applies now.
- Look for an observable failure case. Distinguish a planned check from a
  result tied to a particular revision.

Lead with actionable findings in order of impact. For each, cite the record
and supporting evidence, describe the consequence and suggest the smallest
correction. Separate unresolved questions from contradictions. If no issues
are supported, say so and identify any evidence you could not verify.
