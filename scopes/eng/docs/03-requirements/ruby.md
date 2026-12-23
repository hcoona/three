# Ruby suite execution

Basis: [Full verification](../../../../repo/docs/03-requirements/ci.md#ci-001), [registration](../../../../repo/docs/03-requirements/groups.md#group-005) and [native observations](../../../../repo/docs/02-architecture/engineering-platform.md#where-to-add-behavior).

## ENG-016

For each [supported gem](../04-contracts/project-inspection.md#ruby-gems),
a caller must be able to tell that the current job tool supervised the
selected RSpec suite in the prepared checkout. Start at most once, with
the selected Ruby, Bundler and native listing. A dry run can report every
example as passed. Require separate evidence from execution, not elapsed
time, a count or just the JSON formatter's status.

Distinguish a refused order, incomplete observation and failed run.
Account for both streams, termination, results and current attendance.
Preserve known failures alongside gaps. At [assessment](assessment.md#eng-013)
check the agreement of the evaluated gem name with the declared ID,
the locked runtime context, the full work and its witnesses. The
[contract](../04-contracts/ruby.md) defines a bounded implementation
profile, not a general Ruby interpreter or a release gate.
