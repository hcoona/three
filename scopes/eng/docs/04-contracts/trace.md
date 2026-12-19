# Decision and requirement trace

[ENG-008](../03-requirements/trace.md#eng-008) applies to one trusted
checkout. `eng verify trace` publishes the full trace. `eng trace <path>`
projects it for an existing owned path relative to the caller. These
commands require the checkout's [declaration readers](../../../../repo/scripts/acceptance.py)
and the selected Python 3.15 on PATH in addition to Git and Pkl. Only
run them where it is safe to run that checkout's code. They do not run
tests, import test modules, build a product or confer approval. Older
commands retain their original prerequisites and outputs.

## Publication

Use the [process contract](command-results.md#process-boundary).
Require complete [layout verification](layout.md) and the same verified
[scope view](scopes.md) for both requests. Any rejected input withholds
the entire trace; a narrow request cannot hide a failure in another
scope. An unowned configuration or deployment cannot be the focus.
Use `eng context` for a local answer independent of these checks.

- Keep the existing checkout and ownership diagnostics. Report a rejected
  document or scoped link as `invalid-trace`. Report an unavailable
  reader, failed process or malformed observation as `trace-unavailable`
  (`incomplete`). Do not publish an empty result on failure.
- On success include `trace.guides`, `trace.decisions` and
  `trace.requirements`. The full response has one guide per scope. A
  focused response also includes the ordinary `context` with its
  instruction paths. Its guides follow `parentRoot` from repository to
  focus, including each typed `owner` and documentation `index`.
  Do not use participant or group links as shortcuts.
- In the full trace only, `observations.scopes` holds the unprojected
  verified view and `observations.files` the checkout's path-to-owner
  observations used to qualify the graph. Compare each projected
  guide, parent, implementation, witness, record, rule and harness with
  those **same-request** observations before admission.
- A decision includes its `declaration` (owner root, local ADR ID, title,
  record path, status, rule heading and label, harness heading, mode and
  example), `ruleOwner`, `harnessOwner` and `requirementId`. Return
  only accepted decisions from the listed scopes. A current rule must
  point into an owner's documentation, not an original, ADR template
  or decision record. A proposal's existing heading is not an active rule.
  The harness joins
  by the exact acceptance file and anchor. `Test` requires an automated
  witness there; `Review` does not assert a test or completed review.
- A requirement includes its original [declaration](../../../../repo/docs/02-architecture/documentation-layout.md#acceptance-index)
  qualified by `owner` and `id`, the `implementationOwner` and, only
  for an automated route, the `testOwner`. All owner references are
  root paths in this checkout. The implementation may supply a different
  owner's promise. The test must belong to a [verified eligible suite](scopes.md).
- The full trace includes every declared obligation exactly once, including
  manual work. For a focus return the union of local obligations, targets
  of the listed harnesses and explicit file references from any scope.
  Give all matching `reasons`: `local`, `harness`, `reference`.
  Keep the representative `declaration.basis` and all links from the
  requirement's `Basis:` line in `bases` in source order, including
  additional local sources and pinned external references.
  A reference matches the exact selected file in any local basis, requirement,
  criterion, implementation, test, specification or configuration.
  Include additional local files explicitly linked in the refinement
  sentence as `references` when present. These are not more witnesses.
  A cross-reference does not extend the guide chain.

The links are starting points. A reviewer still needs to interpret
applicability, check the source and [assess execution evidence](../../../../repo/docs/05-design/ci.md#case-evidence).
No missing link authorizes reducing a suite.
