# Trace refinement

[TraceView](../../specs/Traceability.tla) is a relation on a stable
snapshot. [Command publication](../02-architecture/command-protocol.md)
and [job handoff](../../verification/README.md#one-job-build) are separate
boundaries. Do not construct a second catalog or parse Markdown twice
in different languages to implement the [trace contract](../04-contracts/trace.md).

1. Start with no publishable result. Reuse the invocation's Pkl export,
   Git names, inspection, verified scopes and eligible suites. Resolve
   a requested focus through the existing local lookup using the same
   claims. No truncated inventory, layout failure or partial lookup can
   supply a trace.
2. Send the verified root/kind roster and complete Git names on stdin
   to the checkout's structural reader. Drain both streams and require
   input completion, EOF, zero exit and strict JSON. A failure discards
   the document. The private mode of the existing runner uses the same
   syntax, header, fragment, model and Python AST observations as the
   fast checks. It receives no focus, does not invoke Git, Pkl, hk or
   the CLI, and does not decide inheritance, eligibility or activation.
3. `Traceability` joins requirement and criterion declarations to routes
   within each verified owner. Reconcile the scope and ADR record sets.
   A requirement is not identified by its implementation or the owner of
   a shared witness. Resolve real path roles at the checkout boundary;
   `AllowedTest` uses the verified suites, not the appearance of `tests`
   in a path. `Bound` joins an accepted decision to its current rule and
   qualified criterion, including the manual/automated distinction.
4. Only after all checks, compute `Guides` from the verified enclosing
   links. Project decisions and requirements for the requested focus.
   Hidden reads and joins stutter. Publishing one complete result and
   matching exit is the observation. No trace is published after a
   failed child exit, even with syntactically valid output.

The [oracle](../../verification/TraceOracle.tla) abstracts roots as
sequences of owner segments without the physical slots. It assumes
complete, truthful observations. It checks neither arbitrary Markdown
semantics nor process termination. Real producer failures, traversal
and checkout-specific role checks need [native controls](../06-acceptance/trace.md#eng-008).
The reader is part of the trusted revision, not a proof against a
dishonest producer. Compare the independent declarations again at
the [CI boundary](../../../../repo/docs/06-acceptance/engineering-platform.md#platform-003).
