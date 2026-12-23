# RSpec execution and closure

[ENG-016](../03-requirements/ruby.md#eng-016) uses `eng execute ruby`
internally. Use the [job driver](../../../../repo/docs/05-design/ruby.md)
on a trusted, stable Linux checkout. Never use this operation to inspect
an untrusted gemspec. Evaluation and tests can execute arbitrary project
and dependency code. No deployment credentials or private data.

## One order

After native preparation and discovery, supply the same UTF-8 JSON bytes
in the fresh private directory's `selection.json` and on stdin, from
the project directory in its `checkout-INVOCATION` clone. Require:

- `checkout`, `candidate`, `attempt` and a fresh compact UUID `invocation`.
  Use the actual absolute clone root and exact Git commit.
- The job CLI's absolute `tool` path and `assemblyHash`. Use the
  [same build](execution.md#repository-checks) throughout.
- Root-relative `project`, `projectHash`, adjacent lock's `lockHash`,
  active `ruby` and `bundle` (absolute `path`, `version`, `digest`).
  Digests are lowercase SHA-256 of complete file bytes.
- `rspec` (the actual RSpec 3 version), `listingHash` for the successful
  dry-run `listing.json` with no failures, pending examples or outside
  errors, and the ordered
  `examples`: native `id`, `file` relative to the member with leading
  `./tests/`, positive `line`, leaf `description` and full `title`.
  Use the entire nonempty native selection. Do not select individual IDs.

The supervisor checks the inputs, reserves `rspec.started` exclusively
and runs the fixed whole-suite command with the native
[attendance support](../../../../repo/tests/ci_rspec.rb). A refused
order supplies no test result. Never retry a possibly sent order.

## Receipt and use

On dispatch return `rubyExecution` in the [command result](command-results.md#execution):
the exact order, argument vector including the executable, native exit
when observed, drain result and, when available, SHA-256 of
`examples.json`, one NUL byte and `session.json` in that order. The two
outputs must be fresh. This receipt identifies bytes, not passing examples.

[Assessment](assessment.md) requires the bound order and admitted
delivery, the observed exits and payload, a matching name from RubyGems,
frozen Bundler and its lock version, actual toolchain, unfiltered session
for the same invocation, and each selected ID once. Match files and
representative examples against the plan and trace separately. Match the reported IDs, files, lines and descriptions to
selection and use the same RSpec version in both reports and the session.
No witness from a different session or contradictory execution. A hook
can attest attendance, not the strength of an assertion. A missing,
skipped or ambiguous observation cannot supply a passing witness.
