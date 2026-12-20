# CI verification

This proposed design covers [CI-001 to CI-003](../03-requirements/ci.md).
Suppose the model suite is split in two. Both workers return success,
but each ran the first half. A reviewer should see the missing cases.
If the second worker ran the right cases for an earlier attempt,
the same gap remains.

## Responsibilities

These are responsibilities within a run. They can share a job. The
[check contracts](../04-contracts/ci.md) describe their handoffs.

| Responsibility | What it supplies | Boundary |
| --- | --- | --- |
| Select the candidate | Fixed source and target revisions, the revision to test and the extent of known history | An unavailable history leaves message coverage open. File checks can still run. |
| Establish scope | The [required checks](../03-requirements/ci.md#ci-001), their inputs, expected work and current attempts | Derive the selection before using results. A worker can report what it ran, never what the whole run was meant to cover. |
| Run existing checks | Native observations of work completed, outcomes and exits on the candidate | Keep the rules in [hk and the test suites](../01-governance/repository-checks.md#before-a-commit). No publication or update of a developer's tools is needed. |
| Assess evidence | One result per required check and a verdict for the selected request | Admit only matching observations. Preserve failures and gaps together. |
| Use the verdict | The request and the result it supports | A result for an earlier request stays attached to it. Reviewers assess [changes in verification strength](../01-governance/repository-checks.md#reviewing-changes-to-checks) independently. |

Use a whole suite as the retry boundary in the first version. A single
run of that suite needs no plan for distributing tests. Splitting it
can reduce elapsed time but requires a coverage comparison. Retrying
the whole suite costs more than rerunning a failed part. It avoids
combining parts collected under different attempts. Other suites keep
their own attempts.

## From observations to a verdict

The [protocol](../../specs/CIProtocol.tla) models one use of a result.
The selected request can change between any two steps. For example,
a model retry can start after the result was computed.

1. Collect observations in any order. Missing reports remain absent
   when collection ends. A timeout can end collection with gaps.
2. For each check, select observations for its current subject. Compare
   the results of each [expected item](../04-contracts/ci.md#coverage)
   separately. Two different cases can legitimately have different
   outcomes. A conflict on the same case leaves its outcome unsettled.
3. In [eng assess](../../../scopes/eng/docs/05-design/assessment.md), pass the check summaries to [`Assess`](../../specs/CIEvidence.tla)
   and retain the exact request alongside the verdict.
4. [Use the verdict](../05-design/assessment.md#using-the-result) only for that request. If the request changed,
   reassess against the new selection, retaining observations that
   still match. A result displayed as historical evidence cannot
   settle the new request.

The [refinement check](../../verification/README.md#ci-protocol) compares
these steps with a single assessment at the time of use. It assumes an
authoritative end to collection and a way to bind a result to its
request. The host integration must demonstrate both. The model makes
no claim about when a remote worker will respond or who may merge.
The [GitHub implementation design](../05-design/ci.md) maps one
assessment to a pull request run and describes what to check at review.
