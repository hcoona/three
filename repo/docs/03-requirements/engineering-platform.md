# Engineering responsibility

Basis: [Engineering CLI review](../02-architecture/adr/0014-engineering-authority.md#human-inputs).

## PLATFORM-001

A developer or agent must be able to tell who sets a requirement, which
tool establishes the facts, which operation judges it and which checks
still require review. Changing the caller must not change ownership or
turn a narrower observation into a broader verdict.

During transition reject additional top-level commands and aliases in
the repository script runner. Keep the existing entry points until their
consumers and failure cases have moved. A change to the reader itself
must be visible to verification review, even without catalog edits.
Surface changes to the standard locks used by the checks even when
no manifest changes. These hints do not select tests or replace review.
A declared test must be in the owner's suite or a real enclosing
scope's suite, not just in a directory named `tests`.

Keep [input protection](original-inputs.md#input-001), message checks,
declaration reading, review hints and [checkout launch](#platform-002)
available when a suite driver cannot be imported. Each still needs its
own inputs. A successful narrow operation cannot excuse a broken driver:
the package check must still load the command implementations.

Use the [boundary cases](../06-acceptance/engineering-platform.md#platform-001)
and [cutover criteria](../02-architecture/engineering-platform.md#cutover).
A candidate may produce evidence but cannot approve its own change.

## PLATFORM-002

The repository provides a way to start the checked-out CLI in a trusted,
stable worktree without first installing it or resolving its catalog.
This applies [ADR-0014](../02-architecture/adr/0014-engineering-authority.md#decision)
and [ENG-004](../../../scopes/eng/docs/03-requirements/first-version.md#eng-004)
to the caller. The launch mechanism is a design choice.

Use a known matching build across ordinary edits and linked worktrees.
Read the current files on every request. Build privately with locked
dependencies if no match is known. Never publish a partial or failed
build. Stop on damaged evidence or a failed launch. Do not try another
executable on the search path. Preserve the caller's directory, arguments,
output streams and normal exit code. CI must still select one fresh
verification tool per job independently of developer state.

See the [launch contract](../04-contracts/bootstrap.md) and
[acceptance cases](../06-acceptance/engineering-platform.md#platform-002).

## PLATFORM-003

For [DEV-001 and DEV-002](development.md) a reviewer must be able to
distinguish a declared link, the [qualified trace](../../../scopes/eng/docs/03-requirements/trace.md#eng-008)
and the checks that actually ran. A fast file check still needs no CLI
build. It cannot authorize a full trace or treat a proposed decision as
a current constraint.

Before tests in a full attempt, compare the same job tool's trace with
the independently inventoried requirements and accepted decisions. A
missing manual obligation or review link, a substituted owner, duplicate,
stale payload, incomplete answer or failed process must prevent a pass.
Keep independent results and the original declarations when qualification
fails. Do not fill the gap from a precheck, rebuild or installation.
See the [cutover cases](../06-acceptance/engineering-platform.md#platform-003).

## PLATFORM-004

A developer or CI reviewer must be able to distinguish potential
[impact](../../../scopes/eng/docs/03-requirements/planning.md#eng-009),
the complete [required work](ci.md#ci-001), actual native selections
and reported results. This refines [ADR-0014](../02-architecture/adr/0014-engineering-authority.md#decision);
the CLI spelling and handoff are engineering choices.

Bind the full plan to the exact request and selected job tool before
using results. A missing or rejected plan cannot pass. Retain independent
checks and failures. Where native discovery supplies more detail, record
the selection before dispatch and account for every selected item.
Dropping a runtime, framework, helper build or isolated suite is still
a gap when the same files or names passed elsewhere. A retry cannot
repair the earlier attempt. See [acceptance cases](../06-acceptance/engineering-platform.md#platform-004).

## PLATFORM-005

For each [pytest execution](../../../scopes/eng/docs/03-requirements/pytest.md#eng-010)
the job must retain the complete preselected logical work and account
for every physical process. This applies [CI-001 through CI-003](ci.md)
to the first native execution transfer under [ADR-0014](../02-architecture/adr/0014-engineering-authority.md#decision).
A worker that reports all phases but exits before session completion,
a complete previous report with identical cases, or one successful
partition substituted for another must leave a gap.

A missing executable cannot suppress independent diagnostics or enable
another path to success. Unrelated failures remain findings. Keep all
previously required cases, automatic and manual obligations and model
configuration links. Measure elapsed cost separately from coverage.

If a shared run is interrupted, interleaved percentages alone do not
identify the worker. Provide [bounded hints](../05-design/pytest.md#worker-hints)
about selected phases without exposing case names in those messages.
This diagnostic is an engineering choice, not another source of results.
Even a complete set of hints cannot establish a pass or repair a gap.
See [acceptance](../06-acceptance/engineering-platform.md#platform-005).

## PLATFORM-006

A developer running the committed Node checks and a reviewer assessing
a merge must be able to account for each preselected member command
on each requested runtime. Apply [CI-001 through CI-003](ci.md) and
the [single job tool](../../../scopes/eng/docs/03-requirements/first-version.md#eng-004)
to the [Node handoff](../../../scopes/eng/docs/03-requirements/node.md#eng-011).
The execution boundary is an engineering choice under ADR-0014.

A missing command, a foreign report or an unavailable supervisor
cannot pass. One failed step must not erase its own evidence, a prior
failure or remaining independent work. Installation, discovery and a
build cannot substitute for testing or a delivery check. See the
[acceptance cases](../06-acceptance/engineering-platform.md#platform-006).

## PLATFORM-007

After scratch cleanup the [attempt record](../04-contracts/ci.md#observations)
must distinguish failed Node checks by runtime, member and step.
Preserve an available, bounded diagnostic for a failed Vitest assertion
or file and its exact identity. Distinguish unavailable, withheld and
shortened detail. Do not upload raw reports, unrelated environment
data or arbitrary log streams. Missing detail cannot cancel a failure
or repair a gap. See the [diagnostic cases](../06-acceptance/engineering-platform.md#platform-007).

## PLATFORM-008

The developer running .NET checks and the reviewer assessing a merge
need each selected target's own evidence. This applies
[CI-001 through CI-003](ci.md) and [the job tool rule](../../../scopes/eng/docs/03-requirements/first-version.md#eng-004)
to the [.NET execution handoff](../../../scopes/eng/docs/03-requirements/dotnet.md#eng-012).
The handoff is an engineering choice under ADR-0014.

Retain the locked restore, all inner builds including helpers, actual
compiler inputs, native discovery, test exits and attributable results.
Do not use a setup exit as a test exit, infer a selection from the TRX,
or credit another target's observations even if every case ID matches.
A missing handoff prevents success. Keep current failures and continue
independent work without replaying a sent request. Cover the
[local and CI callers](../06-acceptance/engineering-platform.md#platform-008)
without requiring a clean commit for a working-tree test.

## PLATFORM-009

A CI caller may report an automated pass only from the
[assessment](../../../scopes/eng/docs/03-requirements/assessment.md#eng-013)
of the current closed attempt by the selected job tool. This implements
[CI-001 through CI-003](ci.md) under [ADR-0014](../02-architecture/adr/0014-engineering-authority.md#decision).
Keep the original request and selections separate from projected
results. Verify the exact evidence, decision, process exit and live
request at use, including the confirmed incoming commits and whether
their history is complete. Publish that observation and verdict together.

Missing, stale, damaged or undelivered evidence cannot pass, even after
all native processes exit successfully. Do not retry an uncertain
dispatch or rebuild, fall back to an installation or use a second
whole-job verdict. Preserve independent negative findings and expose
an unavailable assessment when possible. The [handoff cases](../06-acceptance/engineering-platform.md#platform-009)
do not grant approval or extend a standalone check's scope.

## PLATFORM-010

An engineer reducing the cost of [full verification](ci.md#ci-001)
may change **when**, not **whether**, a selected test runs. Under the
existing [worker agreement](#platform-005), permit reviewed families
of independent TLC checks to overlap regular tests, or with separate
approval to overlap the ordered models [after the join](../../../scopes/eng/docs/03-requirements/pytest.md#eng-017).
Keep both CLI consumers ordered, at most two active worker sessions, and
each isolated project intact. This is an engineering choice; a shorter
local run is not evidence of meeting a hosted deadline.

Require explicit family enrollment as well as actual native fixture
eligibility. A parameterized name, the TLC marker or the absence of an
obvious CLI argument alone cannot justify overlap. Keep other models
in the ordered worker. Changing the wave moves work; it never copies
or cancels it. Preserve every original case, configuration
link, failure and gap under its own worker identity and the same
[logical coverage](#platform-009). See [acceptance](../06-acceptance/engineering-platform.md#platform-010).

## PLATFORM-011

**Agent summary, 2026-12-20.** The maintainer asked to continue with
the agent Stop hook and engineering feedback stage. The [workflow
discussion](../01-governance/traceability.md#a-mixed-conversation)
includes a question about constraint placement (user message
`04177807-d15f-4750-838d-92e44720bd23`). The suggestion to catch
premature stops, permit honest incomplete answers and invalidate old
evidence is the assistant's (`9a09e9e8-9c75-5ff8-b220-8851a753db17`,
sections 7 and 12). The trigger and formats are engineering choices.

Give a working agent a bounded opportunity to correct an unsupported
completion claim, including after it committed the change. A turn end
alone is not a claim. Preserve the original comparison on resume. Do
not repeatedly interrupt for an unchanged starting edit, the same
outstanding work or a forced continuation. Distinguish unknown scope
from no change. Do not use the message text to infer work or intent.

Use the [same local observation](../../../scopes/eng/docs/03-requirements/completion.md#eng-015)
with or without a hook. Give actionable feedback without starting
checks, expanding permissions, forcing a commit or retrying a lost
order. Keep [independent review](../01-governance/repository-checks.md#reviewing-changes-to-checks)
and [input confirmation](original-inputs.md#input-004) explicit.
An agent may stop with a clear account of incomplete work. Neither
silence nor a reminder establishes completion. Keep the existing fast
Git and pre-write paths independent of the CLI. See the
[host cases](../06-acceptance/engineering-platform.md#platform-011).

## PLATFORM-012

For [model coverage](ci.md#ci-001), a recorded configuration must be
the one TLC actually used. In a trusted, stable checkout a test giving
TLC fresh observations must not redirect lookup to a stale copy beside a
generated module. A missing or ambiguous input cannot earn a link. Keep
a genuine counterexample attributable to the current case even when the
test expected success. The case, not the presence of a link, determines
whether that outcome was expected.

This applies [CI-002](ci.md#ci-002) to the native test boundary. The
[replay convention and worker limit](../05-design/pytest.md#tlc-inputs)
are engineering choices informed by the [Three workspace checks](https://github.com/hcoona/three/blob/a13e978b7edc5e41c6ba9cd688ef5a8462c0fd7e/src/private/app/lite-agensh/docs/verification.md#workspace-trace-replay).
They do not change the [pytest partitions](#platform-010) or qualify
a product without [its own evidence](../06-acceptance/engineering-platform.md#platform-012).

## PLATFORM-013

To reduce the wait for [full verification](./ci.md#ci-001), overlap
independent checks in mixed workspaces without reducing the selection
or extending the workflow deadline. This schedule is an engineering
choice under the [worker](#platform-005) and [assessment](#platform-009)
contracts, not a new coverage rule.

In a full attempt with a root pnpm workspace file, run the .NET,
Node and [Ruby](#platform-014) stages in that order while awaiting the
shared pytest batch. The batch may finish first. Without that file or
if the exchange cannot start, finish Python checks first. In both
paths attempt the same native stages once, including checking for
Node tests without a workspace and discovering gems even if the plan fails.
Never resend a possibly delivered order. Preserve [pytest limits](#platform-010)
and run each isolated project alone.

Keep failures and gaps from every stage, including a failed test
beside a lost reply. Finish collecting all stages before linking
evidence for the one automated decision. Compare [actual coverage
and cost](../06-acceptance/engineering-platform.md#platform-013)
before attributing savings to a schedule.

## PLATFORM-014

For a checkout adopting Ruby gems, a reviewer needs the actual
[unfiltered suite and toolchain](../../../scopes/eng/docs/03-requirements/ruby.md#eng-016)
for each gem. This applies [full CI evidence](ci.md#ci-001) and
[project registration](groups.md#group-005) to a new native profile.
The constructor convention, StandardRB and RSpec handoff are engineering
choices, not broader support or publishing commitments.

Require a frozen bundle, complete style check and preselected examples
in fresh state. A passing native list cannot prove execution. Keep
each project's real consumer obligations distinct from file coverage.
Reject a lost witness even when every remaining example passes. Do not
require Ruby to inspect a declaration or to verify a checkout without
Ruby work. See [the controls](../06-acceptance/engineering-platform.md#platform-014).
