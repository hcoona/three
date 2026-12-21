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
   methods. Reject each independently. Include nested block comments in
   both the module and configuration. Keep unrelated live names; a block
   opener inside a string or line comment must not hide later code.
   A constraint after an invariant on the same line is not an assertion.
4. Leave a test file present but rename the mapped test. A passing sibling
   must not satisfy the route. The [report](../05-design/ci.md#case-evidence)
   must distinguish selected observations and manual work from missing ones.
5. For a behavioral change, have a reviewer start from the human request
   and trace an actual bad execution to the property and the test. A
   green check on an irrelevant predicate is a finding, not approval.

## DEV-002

Refines [DEV-002](../03-requirements/development.md#dev-002) via [check](../../scripts/adr_index.py): each accepted record needs a confirmation and two live links in its own index. An index entry is a route, not a verdict.
Predicate: compare current records, index entries and local link targets in one checkout. No ordering of these files changes the answer.

1. Keep the title and status but remove the confirmation or the route.
   Reject each omission, including in a component, group or joint contract. Leave a
   proposal unbound and do not advertise it as accepted. A `Test:` link
   to a manual-only route must fail even with the right heading.
2. Remove the target heading while leaving the document in place. The
   check must name the broken reference. Restore it to pass.
3. Starting with a build change rather than an ADR number, find the
   [two import chains](../02-architecture/repository-layout.md#msbuild-imports)
   and the check for unintended inheritance. Reviewing only the catalog
   or the existence of an XML element misses this risk.
4. During independent review, compare the previous obligations with the
   candidate, especially when a decision is replaced. A passing example
   in a temporary tree is not proof about the actual projects. A valid
   link to an unrelated test does not meet the requirement.
