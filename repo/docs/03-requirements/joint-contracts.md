# Joint contracts

Basis: [Maintainer correction and follow-up answers](../02-architecture/adr/0013-separate-joint-contracts-from-groups.md#human-inputs).

## JOINT-001

A joint contract owns only the shared guarantee and its supporting
documentation, specifications, verification and tests. It must reference
at least two distinct, uniquely resolved registered components. A missing,
ambiguous or repeated participant must not pass. External dependencies
can be documented but cannot replace either registered participant.

A participant keeps its own owner, identity, projects and direct group,
if any, even when several contracts reference it. A joint contract
cannot declare members, contain other owners, ship a product or supply
a primary project. Only its own tests and necessary test helpers may
have native projects, under its direct `tests/` tree.

A group must have at least one direct component. A shared test or a
participant reference cannot supply one. A group can still have no
native projects of its own. See [membership](groups.md#group-001) and
the [distinguishing cases](../06-acceptance/joint-contracts.md#joint-001).
