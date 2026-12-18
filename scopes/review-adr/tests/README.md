# Review ADR tests

Run `mise exec -- uv run --locked pytest scopes/review-adr/tests` from the
repository root. The [second-consumer test](test_install.py) exercises
[REVIEW-ADR-002](../docs/06-acceptance/review.md#review-adr-002) in
temporary Git repositories with the [locked APM CLI](../../../mise.lock).

## Review behavior

Use the installed `$review-adr` to examine the two drafts in
[REVIEW-ADR-001](../docs/06-acceptance/review.md#review-adr-001).
Record the revision, findings and sources separately from installation.

The [second workspace notes](../../../repo/docs/02-architecture/apm-packages.md#second-workspace)
describe the scope of the path-based test and the separate Git transport
limitation.
