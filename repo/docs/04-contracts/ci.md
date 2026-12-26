# CI checks and results

These proposed handoffs support the [CI responsibilities](../02-architecture/ci.md#responsibilities).
Existing runner records and native test reports can supply the evidence.

## Request

Pin the target and proposed head before determining which messages
belong to the change. Use the exact candidate for file contents,
check definitions and tests. In a merge check this can give three
distinct revisions. A moving branch name cannot identify any of them.

Determine the [message set](../03-requirements/ci.md#ci-001) from complete
history or equivalent evidence for those revisions. Missing ancestry
on either side can change the set. Keep confirmed obligations and mark
an uncertain range incomplete. Read each message from its source
commit without changing its bytes.

For each required check, identify its effective inputs and the current
attempt. Use a distinct identity across runs, for example the run ID
and attempt within that run. A batch may cover multiple checks.
Starting another attempt replaces only the checks assigned to it.
Bind its selection before accepting reports. Arrival order cannot
select the attempt.

## Coverage

Identify expected work independently of the results. Account for the
runner finishing as well as the work it performed. A failed build can
establish a failure and leave the tests it prevented uncovered.

| Check | Evidence to compare with the request |
| --- | --- |
| Files | The candidate checkout, [shared checks](../01-governance/repository-checks.md#before-a-commit) applicable to its files and the result of `hk check --all`. |
| [Qualified trace](../../../scopes/eng/docs/04-contracts/trace.md) | The declared obligations and active ADR links, the job selection at use, all verified links and the process exit. Preserve manual and review obligations as such. |
| [Plan](../../../scopes/eng/docs/04-contracts/planning.md) | Match the exact request, selected executable, admitted trace, change paths and full discovery inputs. Keep the [actual native expansions](../05-design/planning.md) with the report. |
| Message | The source commit ID, its complete message and the candidate's [`commit-msg` result](../01-governance/repository-checks.md#commit-messages). A hook exemption requires the hook to have evaluated that message. |
| Repository tests and models | The full pytest selection for each suite and its completed cases, qualified by project and interpreter environment. Include [physical assignments and session closure](../05-design/pytest.md), as well as parameter identities, especially the [TLC configurations](../../tests/test_ownership.py). |
| Ruby gems | [Native suite](../05-design/ruby.md) for each project, including the evaluated name, toolchain, frozen dependencies, style coverage, preselected examples, actual attendance and outcomes. |
| Native tests | [Locked .NET builds](../../tests/README.md#native-net-suites) with [target receipts](../05-design/dotnet.md#transfer-and-closure) and any [pnpm workspace](../../tests/README.md#nodejs-workspaces), including each project, its selected cases, outcomes, process exits and [Node failure evidence](../05-design/node.md#diagnostic-projection). |

A whole-suite runner can establish coverage directly when its evidence
accounts for the selected cases and process completion. For a split run,
compare the union of completed case identities against the full selection.
Include each required process outcome separately. Use the native identities
at this revision. A count alone cannot distinguish a missing case from
a duplicate. An empty or unknown selection for a required suite leaves
a gap even when the runner exits successfully.

When [native stages overlap shared pytest](../05-design/ci.md#native-overlap),
keep each producer's selection and completion separate. No isolated
project may overlap that work. An uncertain delivery leaves a gap;
it cannot authorize another dispatch or cancel independent checks.

## Observations

The durable report for a completed merge check must bind the revision
tuple and attempt to the selected items, their outcomes, process exits,
failures and gaps. A deleted scratch path is not a reusable reference.
Keep [requirement routes](../03-requirements/development.md#dev-001)
with the report so an observation can be traced to its owner, model or
predicate and implementation. Distinguish manual review from a missing
automated observation. Do not feed old reports into a new attempt.

Each observation identifies its [subject](../03-requirements/ci.md#ci-002),
the item it covers, the outcome and a reference to the run or artifact.
Include the effective selection in the check inputs. Record unavailable
observations explicitly when known. The order of reports has no meaning.

[Worker hints](../05-design/pytest.md#worker-hints) in the log are not
reports. They can be lost, mixed with other output or imitated. Never
use them to complete a selection, infer a result or authorize a retry.

- Exclude observations from other subjects. An unidentified current
  attempt cannot borrow a result from another run.
- For the current subject, keep a verifiable failure even when another
  observation conflicts or lacks a reference. Repeated identical outcomes
  for one item count once. An item outside the selected work and process
  exits for this subject indicates a coverage gap, even if every expected
  item passed. Retain any verifiable failure on the extra item too.
- A dynamic subtest belongs to its collected parent phase. Distinct
  siblings may differ. Their failures and incomplete observations
  contribute to the result but cannot supply a missing parent report.
  Conflicting reports for the parent itself remain a gap.
- A part that did not report by the end of collection leaves a gap.
  Reassess if new evidence changes a previously closed observation set.

## Result

The [full-job assessment](../../../scopes/eng/docs/04-contracts/assessment.md)
and the [delivery check](../05-design/assessment.md#using-the-result)
must agree before a pass can be used. Supply the request, whether its scope is known, the failed checks,
the checks with gaps and the [overall verdict](../03-requirements/ci.md#ci-003).
Keep the affected items and supporting references available so a reviewer
can distinguish a failed test from a missing run. An earlier result
remains evidence only for the request and observations it covered.
