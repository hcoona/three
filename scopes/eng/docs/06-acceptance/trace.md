# Trace acceptance

## ENG-008

Refines [ENG-008](../03-requirements/trace.md#eng-008) via [Resolve](../../src/Traceability.cs): join verified owners and declaration links before projecting the enclosing decisions, local promises and reverse references.
TLA+: [TraceView](../../specs/Traceability.tla) → [ExactTrace](../../verification/TraceOracle.cfg)

- Compare the [full and focused requests](../04-contracts/trace.md) with
  the finite oracle. Repeat the same local IDs under every owner type.
  Include matching and borrowed suites, an automated link to a manual
  route beside a valid namesake, and a valid cross-owner target.
- A nested member needs both its parent and direct group's decisions.
  A participant is not an ancestor. A shared test must lead back to
  multiple owners without acquiring their decisions.
- Redirect an accepted current rule to a deferred proposal's existing
  heading. Reject this in both views. Keep a valid `Review` link
  explicit, regardless of test availability.
- Put a non-Markdown file under an unknown documentation section in
  another scope. Both the file check and a focused trace must name
  the misplaced file. Move it to a valid section and require both
  requests to succeed (see [test_hidden_section](../../tests/test_trace.py)).
- Reject stale anchors, malformed facts and wrong owners. Count one
  inventory and export. Exercise an unavailable reader, a Git warning
  and a producer that exits unsuccessfully after writing good JSON.
  No partial trace can appear. An ordinary local lookup must still work.
- Compare a matching installed tool with the direct build, including
  relative arguments and a checkout without the new reader.
