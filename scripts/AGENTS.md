# Repository checks

When changing a selector, compare the inputs before and after the change.
Run both a passing control and an omission or failure with the same inputs
otherwise. Test the public command or hook, not just the parser. Keep
[fixture checks](../tests/README.md) outside the command package and
[review changes to the checks](../docs/01-governance/repository-checks.md#reviewing-changes-to-checks)
independently. Never infer the required scope from the reports that arrived.
