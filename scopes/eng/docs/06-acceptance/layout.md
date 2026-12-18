# Placement cases

## ENG-007

Refines [ENG-007](../03-requirements/layout.md#eng-007) via [Topology](../../src/Topology.cs): distinguish logical scope roots, asset locations, declared children and host entries on the same checkout.
Predicate: a finite path set and its scope boundaries determine placement regardless of enumeration order. The [repository model](../../../../repo/docs/06-acceptance/layout.md#layout-001) supplies independent placement expectations.

Compare [real invocations](../../tests/test_layout.py) on a valid
nested family, on an illegal registration moved together with its files
and on an additional unregistered file. Keep a loose root file, a project
under repository assets, a group member and an unrelated scope distinct.
Query the repository suite itself and require the repository owner back.
A malformed catalog and a partial scan must not publish a view.
An explicitly registered helper under an unclaimed child slot must
fail even if ignored. Verify that catalog and layout both reject its
placement and that deleting it preserves the missing-file diagnostic.
The installed tool must agree on repository ownership and reject a
misplaced checkout, not fall back to the older reader.
