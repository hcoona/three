# Documentation review tests

Exercise [REVIEW-DOCS-001](../docs/06-acceptance/review.md#review-docs-001)
with the installed `$review-docs` skill. Use a draft for each case.
Record the revision, findings and evidence. Do not edit original inputs.

For [REVIEW-DOCS-002](../docs/06-acceptance/review.md#review-docs-002),
run the [workspace test](../../../repo/tests/test_apm.py) separately:

```sh
mise exec -- uv run --locked pytest repo/tests/test_apm.py
```
