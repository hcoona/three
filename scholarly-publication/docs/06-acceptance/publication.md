# Publication acceptance

## PRINT-001

A frozen consumer must have all 29 declared runtime files and no extra
test or evaluation code in the skills. [Deployment checks](../../tests/test_validate_package.py)
must reject differing schema copies and unexpected files.

## PRINT-002

Run [reconstruction](../../tests/test_reconstruct_pdf.py),
[assembly](../../tests/test_assemble_print.py) and [render QA](../../tests/test_audit_publication.py)
on synthetic inputs. A clean publication produces two observed renders
and complete page evidence. A blocking finding retains review evidence
without a release manifest. Human review is always required. Check
[platform and browser prerequisites](../../tests/README.md) separately.
