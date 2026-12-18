# Physical scope acceptance

## LAYOUT-001

Refines [LAYOUT-001](../03-requirements/layout.md#layout-001) via [Topology](../../../scopes/eng/src/Topology.cs): visit declared roots and Git paths independently, including registered owners with no projects, and require exact child slots.
TLA+: [Fits](../../specs/PhysicalLayout.tla) → [ExactLayout](../../verification/LayoutOracle.cfg)

[Exercise the real checkout](../../tests/test_layout.py) with the
matching CLI. Check the successful root view, local repository assets
and registered owners in both directions. The [model comparison](../../../scopes/eng/tests/test_layout.py)
must reject inserting a classification layer even with a consistent
catalog. Also reject a missing intermediate parent, stray file in a
child slot and child under `tests/`. A neutral container alone is
not a scope. Reject case variants of the reserved slot at a scope
boundary. Keep non-boundary paths such as `src/scopes/data` legal.
Register a helper inside an unclaimed child slot, then change only the
ignore rule: neither version can pass. Missing registered files still
need their own diagnostic.

For a move, compare with the [prior obligations](../01-governance/repository-checks.md#reviewing-changes-to-checks):

- Compare registered project sets, component IDs, direct memberships,
  uses, participants and each owner-local acceptance link after mapping
  paths. Preserve guidance at its intended use, not on all siblings.
- Scope ignored outputs to their native projects. Check that a Node
  package and a test under `bin/` remain visible while a .NET project's
  generated files do not appear as authored inputs.
- Compare native workspace membership, build imports, sources and
  selection by target. A library can compile without shared sources:
  drop a shared glob match and check a real dependent consumer.
- Change one shared input and observe the Git version calculation from
  each consuming project, not a parent directory. Review a reset of
  history or version height separately from compilation.
- Confirm relative references, deployments, license and delivery
  inputs, and every [input move](original-inputs.md#input-005).
  Passing these mechanical checks is not independent review.
