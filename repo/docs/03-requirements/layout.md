# Physical scope boundaries

Basis: [Maintainer's two layout choices](../02-architecture/adr/0015-use-recursive-scope-slots.md#human-inputs).

## LAYOUT-001

From a checkout, a contributor must be able to distinguish repository
assets, host entry points and independent children without inferring
ownership from a language or publishing convention. Put repository
engineering assets under `repo/` and each independent child directly
inside its parent's `scopes/`. Reject unexpected top-level paths,
missing registrations in a child slot and misplaced registrations,
including synchronized edits of the catalog and the files.

Allow [legitimate nesting](groups.md#group-004) and multiple supported
uses without relocation. Preserve explicit [joint participation](joint-contracts.md#joint-001).
Unknown files must not be claimed merely because they lie inside the
checkout. A missing or incomplete inventory cannot certify placement.
