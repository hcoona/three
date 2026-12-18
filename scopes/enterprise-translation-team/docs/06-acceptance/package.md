# Translation package acceptance

## TRANS-001

Refines [TRANS-001](../03-requirements/package.md#trans-001) via [main](../../src/enterprise-translation-team/skills/enterprise-translation-team/scripts/run_copilot_evals.py): prepare the same offline evaluation cases from the authored and frozen layouts.

Predicate: Compare role and case inventories for a fixed plugin snapshot. This cannot show that an agent produced a correct translation.

Run the [offline package suite](../../tests/test_package.py).
Resolve the documented Copilot installation argument from the checkout
root. It must identify the authored package with both manifests.
All seven agent roles and the shared skill must be discoverable; a
missing role or input must not pass. Prepare the evaluation inputs from
both the authored and frozen layouts. A dry run establishes preparation,
not translation quality, model behavior or user approval.
