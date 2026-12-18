# Publication acceptance

## PRINT-001

Refines [PRINT-001](../03-requirements/publication.md#print-001) via [includes](../../src/scholarly-publication/apm.yml): the inclusion list defines the shipped resource boundary for all three skills.

Predicate: Check file closure and byte identity at a fixed lock revision. Model the separate publication operation under PRINT-002.

A frozen consumer must have all 29 declared runtime files and no extra
test or evaluation code in the skills. [Deployment checks](../../tests/test_validate_package.py)
must reject differing schema copies and unexpected files.

## PRINT-002

Refines [PRINT-002](../03-requirements/publication.md#print-002) via [publish_review](../../src/scholarly-publication/skills/scholarly-render-qa/scripts/audit_publication.py): preparing evidence is invisible to readers of the final path; one rename publishes the completed decision.

TLA+: [Publish](../../specs/ReviewPublication.tla) → [ReleaseGated](../../verification/ReviewOracle.cfg)

Only the final directory is visible in this model. Start absent, observe
two renders and stage a decision privately. A completed blocking decision
can publish evidence but never a release; an operational failure before
rename leaves the path absent. Assume an exclusive writer, one atomic
rename and no crash. The [browser cases](../../tests/test_audit_publication.py)
include a [seven-case comparison](../04-contracts/review.md) with the
[observer](../../verification/ReviewOracle.tla) (29 states). The model
assumes accurate findings and cannot establish render fidelity.
Keep `test_seeded_pdf_observations_publish_failure_without_release` for
the detailed PDF findings in addition to this protocol check.

The [finite tests](../../tests/test_model.py) require 10 distinct states and
the [negative control](../../verification/ReleaseOnFailure.cfg) must violate
`ReleaseGated`. Completion assumes weak fairness of the finite steps;
it is not a timing guarantee about the environment.

Run [reconstruction](../../tests/test_reconstruct_pdf.py),
[assembly](../../tests/test_assemble_print.py) and [render QA](../../tests/test_audit_publication.py)
on synthetic inputs. A clean publication produces two observed renders
and complete page evidence. A blocking finding retains review evidence
without a release manifest. Human review is always required. Check
[platform and browser prerequisites](../../tests/README.md) separately.
