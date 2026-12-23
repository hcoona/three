# Native Ruby evidence

[PLATFORM-014](../03-requirements/engineering-platform.md#platform-014)
adds a conditional stage after the [existing suites](ci.md#native-overlap)
and before witness binding. The project supplies its
[declaration](../../../scopes/eng/docs/04-contracts/project-inspection.md#ruby-gems),
test configuration, actual examples and consumer checks. Only the full
job performs the [handoff](../../../scopes/eng/docs/04-contracts/ruby.md).

1. The [plan](../../../scopes/eng/src/Planning.cs) and
   [driver](../../scripts/ci.py) independently inventory gemspecs and
   conventional RSpec files. Do not assume a missing project means
   there are no obligations. A loose spec must remain visible.
2. For each project, [prepare](../../scripts/ruby.py) a fresh clone of
   the candidate and a private home and gem directory. Use the
   selected Ruby to run Bundler with the active version, frozen install,
   StandardRB JSON and whole-suite RSpec JSON discovery. Preserve
   native configuration. Compare StandardRB files with tracked Ruby
   source and test files, the gemspec, Gemfile and Rakefile when present,
   excluding child scopes. Check the clone for generated files, including
   ignored ones. Leave setup failures visible and continue independent work.
3. Refuse a different Ruby before installation. Require a complete
   zero-error RSpec 3 discovery with passing rows before dispatch.
   Bind the listing, source locations and example IDs before sending
   the order once. Reject occupied markers and outputs (including links)
   before sending. The supervisor can still refuse an occupied slot.
   Apply the [reservation rule](../../../scopes/eng/docs/04-contracts/command-results.md#execution)
   before attributing failures. Check the [receipt](../../scripts/process_receipt.py)
   against the actual CLI exit, expected command and both original outputs.
   Compare the RSpec rows with discovery by ID, location and description,
   independent of order. A duplicate cannot replace one missing row.
   Preserve the failed IDs, process failures and summary discrepancies
   separately. A duplicate summary field invalidates the report, not
   an identifiable failure in an unambiguous row. Do not include raw
   stdout, exception content or stack
   traces in the normalized report.
4. The [RSpec hooks](../../tests/ci_rspec.rb) observe example IDs and
   close the suite with the current ticket, filter state, Ruby, bundle
   and evaluated name. A dry run invokes no hooks. Matching two filtered
   reports may still lose an example from a covered file. Check attendance
   and filters as well as conventional file coverage.
5. At [assessment](assessment.md), join the verified scope and independent
   source commitments with `rubyExecutions`, pre-dispatch order seals in
   `inputs`, selections, outcomes and process exits. A representative
   witness identifies a single example by owner-local file and exact leaf
   description. Compare actual and selected metadata, including the
   version in both reports and the current session. A sibling example
   cannot cover removal of a witness.

Treat preparation as discovery of the work for [PlanHandoff](../../specs/PlanHandoff.tla).
The Git set precedes setup; `Seal` fixes native selection, `Observe`
records the independent exits and current outcomes, and `Close` is the
join, not the last process exit. The [suite model](../../../scopes/eng/specs/RubySuite.tla)
refines the execution step. Neither model detects arbitrary conditional
omissions within trusted project code. Compare the actual old and new
example sets, settings and assertions at independent review. Tool,
configuration and external dependency stability remain job assumptions.
