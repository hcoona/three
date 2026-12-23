# CI verification evidence

Basis: [Shared checks and local tools](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_02_initial-tools-choices.md#2026-12-14-wave-1), Wave 1. The evidence protocol below is an engineering interpretation.

A contributor sees that the files passed their checks. Did the first
commit message pass too? Did the tests run against the proposed merge
or only the branch tip? A reviewer needs to answer both questions
before relying on the result.

## Intent and constraints

[Tool choices, Wave 1](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_02_initial-tools-choices.md#2026-12-14-wave-1)
requires the same hk checks locally and in CI, including Conventional
Commits and APA title case. [Initial idea, Wave 1](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_initial-idea.md#2026-12-14-wave-1),
items 1–2, includes `eng` in the development and acceptance process.
[Traceability](../01-governance/traceability.md#following-a-change)
requires evidence for the inputs covered.

In the [workflow export](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_tla-to-csharp-workflow.json),
user message `04177807-d15f-4750-838d-92e44720bd23` asks where to enforce
constraints. Final assistant response `9a09e9e8-9c75-5ff8-b220-8851a753db17`,
sections 9 and 12, proposes checking coverage and invalidating stale
results. These ideas inform the [behavioral checks](../../verification/README.md#ci-evidence).

Agent summary recorded on 2026-12-16. The maintainer reserves Windows
verification for high-risk changes. One example is [path traversal](../../../scopes/eng/docs/06-acceptance/first-version.md#path-boundaries).

**Proposed baseline for this repository**

Run the full automated suite on Linux for each candidate. This costs
more than selecting tests by change and avoids relying on an unverified
mapping from changed files to affected tests. The proposed
[responsibilities](../02-architecture/ci.md) and [contracts](../04-contracts/ci.md)
support the requirements below. The [GitHub implementation](../05-design/ci.md)
has separate [host acceptance cases](../06-acceptance/ci.md#github-integration).

## CI-001

Establish the [required checks](../06-acceptance/ci.md#ci-001) independently
of the reports that arrive. Use the candidate's own checks. A single
run may supply evidence for several checks.

| Subject | Required coverage |
| --- | --- |
| Files in a fresh checkout of the candidate | All [shared hk file checks](../01-governance/repository-checks.md#before-a-commit). |
| Each commit introduced by the change | Run the same [message hook](../01-governance/repository-checks.md#commit-messages) on its complete message, with the same exemptions. |
| [Decision and requirement trace](engineering-platform.md#platform-003) | The same selected CLI must qualify the complete declaration inventory. A file-only check is insufficient. |
| [Full verification plan](engineering-platform.md#platform-004) | Match the complete request and discovery inputs, then check each native expansion independently of the results. |
| Repository tests | The [non-TLC suite](../../../README.md#local-checks), including frozen APM deployment, [catalog verification](../../verification/catalog/README.md#checking-the-current-repository) and the [installed CLI](../../../scopes/eng/verification/README.md#execution-probe). |
| Behavioral models | The [TLC suite](../../verification/README.md#run-from-the-repository-root), including the expected violations in deliberately faulty variants. |
| Isolated Python tests | Each [owner-local pytest project](../../tests/README.md#isolated-python-projects) needs a separate locked run. A result from the shared environment cannot fill a missing case. |
| Native Node.js checks (when applicable) | Verify the [pnpm workspace](../../tests/README.md#nodejs-workspaces), its member checks and every selected Vitest case. Unselected test files leave a gap even when no workspace remains. |
| Native Ruby checks (when applicable) | [Frozen bundle, StandardRB and RSpec](../../tests/README.md#ruby-gems) for each gem. Require actual example attendance. |
| Native .NET tests | The [locked builds and selected native suites](../../tests/README.md#native-net-suites), including the [CLI suite](../../../scopes/eng/tests/README.md). Account for every selected test target separately. |

For a PR, check the messages of commits reachable from the proposed head
and absent from the target history. A temporary merge created for testing
supplies the candidate revision. Its generated message adds no obligation.
Distinguish an empty range from incomplete history.

Establish the full, nonempty selection for each required suite before
using its results. A new pytest module under a test root must not
disappear simply because the root was omitted from the runner configuration.
Check both case outcomes and process completion.
Check tracked inputs against what tools actually consume. A passing
assembly does not cover a test source outside its compile items; a green
model suite does not cover an unused configuration. Exercise the supported
[consumer path](../02-architecture/repository-layout.md#developing-a-component)
and retain a distinguishing check when behavior changes.
A successful subset cannot speak for the whole suite. When checking in
parts, account for each expected case. Duplicates cannot fill omissions.

Check changes to the criteria in [independent review](../01-governance/repository-checks.md#reviewing-changes-to-checks).
A passing run can still have weaker assertions.

## CI-002

For each result identify the check, exact candidate revision, effective
inputs, attempt and run or artifact reference. Include the source commit
for a message check. Record the
[actual executable and checkout](../../../scopes/eng/docs/04-contracts/execution.md#building-on-demand)
for `eng`. Within one job, the shared repository and model workers
must use one selected verification executable. Two processes completing
their checks against different builds do not meet this obligation.

[Reassess each result](../06-acceptance/ci.md#ci-002) against the current
request. A different candidate requires fresh CI results even if a
matching tool can be reused. At the same revision, a change to an input
of a check invalidates that check's evidence. Include configuration,
toolchain, dependencies and model assumptions where applicable. An
unknown match cannot establish coverage.

Retrying one [required check](#ci-001) replaces the attempt that counts
for the entire check. Even the first attempts of two separate runs
must be distinguishable. A late report cannot reverse that choice.
Other checks with unchanged subjects and inputs retain their results.
Reassess if the request changes before the verdict is used.

## CI-003

Report [success](../06-acceptance/ci.md#ci-003) exactly when the required
scope is known and every required check has a conclusive current pass.
Identify failures and gaps separately, even when both occur. A missing,
skipped, cancelled, inconclusive or conflicting result leaves a gap.
This also applies within a suite. A failed subtest fails the enclosing
phase. A different subtest passing does not contradict that failure.
Missing parent completion or a skipped subtest still leaves a gap.
Keep verified failures when coverage is partial. An untraceable report
for the current attempt leaves a gap even alongside a pass.
An expected counterexample counts as a pass only when its test observes
the specified violation.

This verdict covers the automated baseline. Keep risk-specific checks,
[PR review](../01-governance/repository-checks.md#where-a-rule-belongs) and
permission to merge separate. Host enforcement and scheduling remain open. The
[run report](../05-design/ci.md#case-evidence) is scoped to one attempt.
