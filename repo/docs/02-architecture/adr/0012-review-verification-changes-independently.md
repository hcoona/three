# ADR-0012 — Review verification changes independently

## Status

Accepted

The maintainer [confirmed the stopping rule](#human-inputs) on 2026-12-18.

## Scope

Every change to the criteria or machinery used to judge a change, including
a PR that changes both. This concerns engineering judgment, not who may
publish, merge or change host permissions.

## Sources

### Human inputs

Agent summary of the maintainer's 2026-12-18 clarification: independent
review should catch an agent changing both acceptance criteria and the
checker. Do not introduce an endless chain of checks on the checkers.
Retain this decision across sessions. This confirms the
[2026-12-16 direction](../../01-governance/repository-checks.md#sources)
to run the candidate's checks and independently review the full PR diff.

### Prior decisions and constraints

[CI-001](../../03-requirements/ci.md#ci-001) uses the candidate's checks.
[ADR-0011](0011-compare-original-inputs-from-a-trusted-revision.md) is a
deferred proposal about comparing original inputs, not a general instruction
to introduce a second verification system.

### Agent proposals and research

The [discussion on rule placement](../../01-governance/repository-checks.md#sources)
includes an assistant proposal in section 9.2 of response
`9a09e9e8-9c75-5ff8-b220-8851a753db17` to protect the grading rules.
That proposal does not override the maintainer's decision here.

## Context

An author can remove an invariant and its counterexample, or test a
function instead of the installed command. All remaining tests may pass.
Changing the check can also be necessary to implement a new requirement.

## Decision drivers

Keep rules and implementations evolvable together, prevent self-approval
and give the reviewer the prior commitment, not just the proposed rubric.

## Options considered

- Rely on a green candidate: cheap, but the lost obligation is invisible.
- Recursively add a checker for each checker: moves the same judgment
  elsewhere and still cannot decide whether a replacement is equivalent.
- Review the full diff and evidence independently: requires reviewer time
  and prior context, but can assess both justified changes and omissions.

## Decision

Use independent review as the stopping point. Run the candidate's checks;
compare both sides of the change with the prior requirements and decisions.
Do not require another verifier to certify the verifier. A self-check is
not independent review. The maintainer decides whether to accept a loss.

## Consequences

Reviewers can miss changes. Keep concrete controls and reports available.
Missing evidence means the review is incomplete, not that the policy is
undecided. Do not reopen it solely because the checker and criteria changed
together or the host does not automate review.

## Confirmation

Use the [combined-change case](../../06-acceptance/ci.md#ci-001). Remove a
negative case and its check together. Even with passing CI, expect a finding
that identifies the lost guarantee. Preserve a demonstrably equivalent
replacement without requiring a second checker.

## Related artifacts

[Review procedure](../../01-governance/repository-checks.md#reviewing-changes-to-checks)
and [verification review skill](../../../../scopes/review-verification/src/review-verification/SKILL.md).

## Supersession

No predecessor or successor. The original-input rules are unchanged.
