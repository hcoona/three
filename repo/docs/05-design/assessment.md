# Delivering one automated decision

[PLATFORM-009](../03-requirements/engineering-platform.md#platform-009)
applies the [CI contract](../04-contracts/ci.md) to the existing
single-job host. The sole full automated verdict is
[eng assess](../../../scopes/eng/docs/04-contracts/assessment.md).
Standalone Python, Node and .NET checks still diagnose their own work.
They do not close an attempt. The host does not add a second verdict.

## Collection

Keep the live merge request and attempt separate from mutable results.
Record the confirmed incoming commit IDs and completeness before message
dispatch. Retain the admission of trace, plan, reviewed inputs and
declarations before tests. Each suite binds its selection before
dispatch; record projected outcomes when observed and process codes
independently. Retain the original per-field restore and build
fingerprints through assessment, including helper compiler inputs.
Seal each Node clone and its tools when selected,
each Vitest list when read, and each Node and .NET receipt upon
admission. During [native overlap](ci.md#native-overlap) close each
native stage separately, not the pending Python projection. Bind the
pytest workers at receipt validation after session closure, and
child counts at projection, before the next environment runs. At
stage closure protect the entire normalized projection.
A stage snapshot alone would not catch a changed command or a shared
runtime object modified between receipt validation and closure.

Native adapters establish case identity, physical completeness, child
projection and source attribution. Keep every repeated TLC observation
in its worker record. Seal configuration and native source references
at projection, even when no requirement names them. Count each
distinct configuration, suite and parent call once when binding
the route. Seal the resulting links before returning to the caller.
The driver records witness links
and negative findings even when verification cannot finish. The
[assessment](../../../scopes/eng/docs/05-design/assessment.md) joins
the work to these observations. No positive answer comes from counting
labels, a previous attempt, or an empty pair of findings lists.

## Using the result

[AssessmentHandoff](../../specs/AssessmentHandoff.tla) models one
closed order. Preparation and input checks precede dispatch. Send
the frozen evidence once using the same job tool, not an installation
or a second build. Wait for a complete result and process exit. Match
the invocation, request, both input digests and the private decision.
Check that each supplied process and suite has a summary, not just
that the unions of failures and gaps agree. At use, recheck the checkout, selected tool, request and confirmed
history. A change in completeness or incoming obligations invalidates
the answer even with unchanged HEAD. Do not adopt an old answer or
automatically retry. A new CI run starts a new whole attempt.

Publish the judged evidence, order and receipt to a fresh external
report together. Compare the stored bytes before returning the job
exit. A missing response, changed subject, malformed handoff, missing
tool or publication failure cannot pass. Preserve the caller's
independent findings and distinguish unavailable assessment from an
admitted negative verdict. A failed assessment process is not an
extra failed test. An interrupted write or lost artifact cannot
supply a usable verdict.

## Reading evidence

Start with the [case record](ci.md#case-evidence). In a full report,
`assessment` records the order, whether the response was admitted,
the observed assessment process exit if any and the bound decision
when usable. Keep this exit outside the leaf `exits` table: assessment
cannot observe its own return. Inspect `scopeKnown`, `passed` and
`checks` on the decision. Compare the live request and successful
job publication before relying on a positive result. Top-level
`failures` and `gaps` include any handoff problems. `findings` holds
the earlier adapter observations.

Use only trusted and stable checkouts, native observations and private
job directories. The seals distinguish accidental loss, substitution
and stale deliveries, not a producer that rewrites the evidence and its
authority together. Assume eventual scheduling, termination, EOF and
responsive storage. The independent reviewer still checks the whole
change. Hosted artifact transport and permission to merge are separate.
