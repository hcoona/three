# Development acceptance

## DEV-001

Refines [DEV-001](../03-requirements/development.md#dev-001) via [check](../../scripts/acceptance.py): join owner-local declarations, not unrelated files with the same names.
Predicate: this is a relation between finite inventories at one revision; require complete, unique routes in both directions.

1. Remove an indexed requirement while leaving its test and acceptance
   heading intact. The file check must name the broken route.
2. Add an unindexed requirement or a duplicate ID in the same scope.
   Reject both. The same ID in two owners is not a duplicate.
3. Remove the basis, rename the implementation symbol, cite an operator
   only in a comment, disable the named property or drop both verification
   methods. Reject each independently.
4. Leave a test file present but rename the mapped test. A passing sibling
   must not satisfy the route. The [report](../05-design/ci.md#case-evidence)
   must distinguish selected observations and manual work from missing ones.
5. For a behavioral change, have a reviewer start from the human request
   and trace an actual bad execution to the property and the test. A
   green check on an irrelevant predicate is a finding, not approval.
