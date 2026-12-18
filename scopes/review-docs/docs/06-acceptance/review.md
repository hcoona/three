# Documentation review acceptance

## REVIEW-DOCS-001

Refines [REVIEW-DOCS-001](../03-requirements/review.md#review-docs-001) via [Review repository documentation](../../src/review-docs/SKILL.md): compare the reviewer's observations with the decisions and evidence available for this revision.

Predicate: Judge the response against the supplied cases; file installation alone cannot establish semantic quality.

Use `$review-docs` to review one draft change at a time. Start from the
[document rules](../../../../repo/docs/01-governance/document-governance.md) and
keep the originals unchanged. A finding should identify the passage,
its effect on a reader and the smallest correction.
Use the [authored skill](../../src/review-docs/SKILL.md) and
[manual suite](../../tests/README.md) for these cases.

| Draft change | Expected review |
| --- | --- |
| Require a reader to check out an obsolete revision to locate the current test suite. | Point to the [current owner](../../../../repo/docs/02-architecture/repository-layout.md#registration). Remove the detour. |
| Explain why moving tests into a [skill bundle](../../../../repo/docs/02-architecture/apm-packages.md#source-and-consumer) changes what consumers receive. | Keep the warning and check it against the [layout probe](../../../../repo/verification/component-layout.md#apm-local-dependency). |
| Claim that every test project needs a Component ID. | Check the [group and component registrations](../../../../repo/docs/06-acceptance/groups.md#project-registrations). Only a component's primary project supplies its ID. |
| Repeat the catalog rules in a setup guide and require directory names to match Component IDs. | Show how a scoped Node.js name breaks this advice. Link to the [identity rule](../../../../repo/docs/01-governance/component-classification.md#component-identity) instead. |
| Attribute the proposed layer numbering to the human author of the [workflow discussion](../../../../repo/docs/01-governance/traceability.md#from-intent-to-acceptance). | Distinguish the human goal from the assistant proposal. Correct the attribution in the draft. |
| Call two changes appends. One adds a sourced paragraph at the end. The other also inserts a heading above existing text. | Check the [prior content](../../../../repo/docs/04-contracts/original-inputs.md#comparison). Only the first is an exact append. Flag the edit for [maintainer confirmation](../../../../repo/docs/03-requirements/original-inputs.md#input-003) even if neither raises a concern about meaning. |
| Relocate a conversation byte for byte. The updated citation now points to the assistant's answer instead of the user's question. | Follow the [move mapping](../../../../repo/docs/04-contracts/original-inputs.md#move-mapping). Identify the changed speaker. Request a correction in the derived document and confirmation of the repaired mapping and references. |
| Cite the ownership model as proof that the installed CLI rejects path escapes. | Identify the [unverified boundary](../../../eng/verification/README.md#coverage) and keep the claim as an acceptance case. |
| Cite a passing [execution probe](../../../eng/verification/README.md#execution-probe) as proof that `eng` automatically detects stale installations. | Show where the test selects the executable. A mismatched build can give a different answer at the same version. The [caller](../../../eng/docs/04-contracts/execution.md#repository-checks) still needs evidence of a match. |
| Remove the `IgnoreOmission` configuration and its [pytest parameter](../../../../repo/tests/test_ownership.py) while keeping the [coverage claim](../../../../repo/verification/README.md#input-protocol). | The remaining configurations and their inventory can pass. Point to the lost check for omitted inputs. Restore the case or report the [coverage reduction](../../../../repo/docs/01-governance/repository-checks.md#reviewing-changes-to-checks) and correct the claim. |
| Claim that the documentation skill prevents edits to original inputs at commit time. | Inspect the [active checks](../../../../repo/docs/01-governance/repository-checks.md#before-a-commit). Distinguish review guidance from a hook that actually rejects an edit. |

## REVIEW-DOCS-002

Refines [REVIEW-DOCS-002](../03-requirements/review.md#review-docs-002) via [review-docs](../../src/review-docs/apm.yml): resolve and deploy the authored bundle through the frozen lock.

Predicate: Compare the installed files with their source; bundle identity is a snapshot property.

A frozen workspace installation must deploy the whole authored bundle,
including its manifest and any templates. Compare the deployed tree
with the source and verify that Git ignores the copies.
