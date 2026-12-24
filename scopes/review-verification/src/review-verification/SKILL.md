---
name: review-verification
description: Independently review a change for missed consumer failures, reduced verification and stale evidence. Use for development diffs, test or policy changes and completion claims.
---

# Review a change against its guarantees

Review only. Use the full diff including deleted and renamed files. If you
authored the change, report a self-check, not an independent approval.
Establish the trusted prior criteria and the exact candidate first. If
either is missing, say what cannot be concluded. Read the applicable
decisions before reopening a question. Review changes to both a criterion
and its checker together. Missing review is not an undecided policy.

1. Identify the owner and every consumer commitment affected, including
   shared dependencies. Follow the owner's acceptance IDs to the observable
   behavior. For new behavior start from the request; distinguish an
   author's proposal from an accepted requirement. Check the user request
   for obligations missing from the index. Trace the stable ID in reverse
   from a failing case. Test whether the mapping preserves the operation,
   order, failure boundary and progress; a matched name is not a proof.
2. Compare each prior check with its replacement. Inspect changed selection,
   assertions, model bounds, assumptions, skips, tooling, hooks and workflows.
   Which bad product or lost check could now pass? An unchanged test count
   is not an answer. Include paths that stopped participating.
   Set aside case labels. Can the fixture still produce the cases the
   contract distinguishes, and can the observer tell them apart when
   the caller acts? Check for a shared conversion that hides the same
   difference on both sides. Allow variations the contract treats alike.
3. Trace one concrete failure from input to consumer observation. Look for
   a test of internals instead of the installed product, a mock sharing the
   implementation's assumption or a missing target. Prefer a small reversible
   control in an isolated checkout when safe. Separate demonstrated failures
   from hypotheses. Never publish or contact live services to reproduce one.
4. Match the selection, outcomes and process completion to the requested
   revision, runtime and attempt. Distinguish a repeatable check from an
   experiment, a missing result from a failed check and a bounded model
   from observed implementation behavior. Recheck after relevant edits.
   A local checkout link can be absent from a shipped archive. A source
   import can succeed when the installed command is missing. Check both
   sides before relying on the reported outcome.

Lead with findings by impact. For each give the guarantee, location,
counterexample, evidence, smallest corrective check and any decision
needed. List remaining gaps even when no defect is found. Do not approve
a reduction on the maintainer's behalf. Apply the repository's separate
rules for original input and architectural decisions when relevant.
