---
name: develop-behavior
description: Use before implementing, replacing or changing behavior. Trace a user requirement through its behavioral model, refinement, native implementation and verification.
---

# Develop one observable guarantee

Start with the owner, the request and the existing contract. Check local
guidance, decision status and prior evidence before asking a question.
Keep a settled decision unless the maintainer reopens it, a rule conflicts
or a premise changes. Report the missing check, not a policy question, when
the decision is clear. Do not create human input on the author's behalf.

1. Name the guarantee with its owner and stable ID. Separate a human
   commitment from a proposal or inherited contract. Give the operation,
   assumptions, visible success, boundary and a forbidden result. For
   unchanged behavior reuse the existing guarantee and compare both versions.
2. Before production code, model the interface as a black box. Use TLA+
   for state, interference, retries, recovery and progress. Check reachable
   success, a bounded property and an expected violation. For a static
   relation state the predicate, verification method and why order cannot
   change the answer. Do not downgrade a temporal guarantee to a happy path.
3. Refine the model at the boundaries that matter. Map initial state,
   concrete steps, unchanged abstract steps, failure and the observation
   or commit point. State new assumptions and whether progress is preserved.
   Retain native names. Write the correspondence explicitly when names differ.
4. Derive an implementation check independently of the code under test.
   Prefer replaying model observations or comparing real outputs. Follow
   a distinction the caller needs through the actual inputs and results.
   A shared helper can erase it from both the input and the expectation.
   Where possible, map the observations at the caller's decision point
   back to the model without relying on case labels. Exercise a fault that leaves
   compilation or other tests green. Restore the working case. A model
   pass and a code pass alone are not a conformance comparison.
5. Update the owner's requirements, contracts, design, tests and acceptance
   links together. Run the repository's route check and the affected
   consumer and model checks. Inspect actual selected IDs and exits, not
   totals alone. Report the exact revision, what was modeled, what was
   observed, outstanding human review and any loss. Reassess on new inputs.

If interrupted, leave the ID, decisions and locators, last verified input
and next unverified obligation. Never infer independent approval from self-review.
