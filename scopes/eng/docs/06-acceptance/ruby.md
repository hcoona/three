# Ruby acceptance

## ENG-016

Refines [ENG-016](../03-requirements/ruby.md#eng-016) via [RunSuiteAsync](../../src/RubyExecution.cs): reserve before dispatch, join the streams and preserve exit and output observations; [closure](../../src/RubyEvidence.cs) matches attendance separately from the [planned work](../../src/AttemptPlan.cs).
TLA+: [Close](../../specs/RubySuite.tla) → [Exact](../../verification/RubyOracle.cfg)

[Compare the real supervisor and assessment](../../tests/test_ruby_execution.py)
with each [finite profile](../../verification/RubyOracle.tla). One project,
two examples and one command suffice to distinguish a missing or repeated
ID from reordered attendance. Treat checkout, launch and storage failures
as bounded inputs. Check reachable success, complete failure, temporal
completion and the four faulty variants.

- In [ValidateAsync](../../src/RubyExecution.cs), the input checks and
  reservation implement `Reserve`. A changed executable, candidate, listing,
  lock or occupied slot cannot start an example. Occupy the slot after
  the caller's check with a marker and failing rows. Require no native
  exit or case result when the supervisor refuses the order.
- The actual launch implements `Start`. Stream and exit observations may
  arrive in any order. File inspection after both drains refines `Close`;
  other reads stutter. Check both interruption and a missing report with
  nonzero exit. A lost response must not erase a current failed example.
- Only the [consuming job](../../../../repo/docs/06-acceptance/engineering-platform.md#platform-014)
  sees completeness: require the session even when dry-run rows look
  successful. Reject late or duplicate attendance, a filter, a different
  name, pending or outside errors, and lost delivery. A failed example
  with full evidence is not itself a coverage gap.

Assume the trusted processes eventually return, pipes close and storage
responds. The process fixture controls runner observations; compare a real
bundle and installed product separately. No proof of hook honesty or
unbounded progress is implied.
