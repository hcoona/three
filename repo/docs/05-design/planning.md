# Verification plan and native expansion

[PLATFORM-004](../03-requirements/engineering-platform.md#platform-004)
applies the [full CI baseline](../03-requirements/ci.md#ci-001).
The [CLI plan](../../../scopes/eng/docs/04-contracts/planning.md)
answers what must be discovered. The existing runners supply the
effective target sets. Neither a change hint nor a returned result
establishes the required scope.

## Binding an attempt

Keep the independent [declarations and trace](ci.md#case-evidence).
In a full job, recheck the same selected executable before requesting a
candidate plan. Match the base, proposed head, actual merge and attempt,
the full trace and the Git input sets. An absent, stale, partial or
different plan leaves a gap. The host retains the report, not authority
to substitute a plan. Continue collecting independent observations even
if no plan qualifies. A new attempt starts empty.

The receiver checks the supplied projection against the independently
inventoried declarations, exact change paths and the endpoints in the observed
scope view. Match the cited rules, file references and relationship
reasons even when dropping one would not shorten execution. Do not
repair the reply by walking a checkout, resolving new owners or issuing
a new plan. These joins check consistency, not the truth or completeness
of a coherent producer. The model and real CLI checks exercise the
actual graph expansion. Only the full discovery inputs and native
selections determine execution.

## Where finer selection becomes known

- Keep the complete incoming message set before checking messages.
  File checks, history, plan, trace, execution and independent review
  remain distinct. A review obligation is never an automated success.
- Collect the shared Python suites and each isolated pytest project.
  Keep their required collection and execution steps. Before running
  each suite, bind the selected cases and phases. Preserve separate TLC
  input and dynamic subtest comparisons.
- For each .NET test-tree project, retain **all** restored frameworks
  before dispatch. For each inner build distinguish a build-only helper
  from a test executable. Require the build even without a test exit.
  Discover case IDs before execution. Never let a union of compiled
  inputs stand in for one framework's work. Match [both exits and
  the TRX](dotnet.md#transfer-and-closure) to that target.
- For [Ruby](ruby.md), start from all gemspecs and conventional spec files.
  Keep the whole native listing and one order per gem; a dry run may
  select examples but cannot supply their execution evidence.
- For Node, compare the selected runtime list with the job tool inventory.
  Each version needs a frozen workspace and pnpm's own member list.
  Record every member's applicable command set before dispatch, including
  delivery. Select actual Vitest cases independently of the result file.
  Bind the [member command](node.md) before dispatch, and require both
  the supervisor and native process receipts.

[PlanHandoff](../../specs/PlanHandoff.tla) abstracts each such boundary:
seal a request before work, collect completions and reconcile the
expected items at closure. A selection cannot be changed by the results.
Recording outcomes cannot create or replace a missing selection.
[Assessment](assessment.md) compares process identities in both directions. An unexpected build or
process exit leaves a gap. Keep conflicting codes in `conflictingExits`;
a later success cannot cancel a prior failure. An auxiliary failure
such as an unsuccessful restore remains visible even when the process
was not a planned case runner; it does not supply a missing target.
The [case protocol](../../specs/CIProtocol.tla) still judges each
case and exit. An incomplete discovery or missing process cannot be
replaced by a report with the right number of rows. A verified failure
remains a failure even if another obligation is missing. This assumes
finite terminating tools and a stable checkout. It is not a proof of
runner completeness or of test semantics.
