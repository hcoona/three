# ADR-0013 — Separate joint contracts from membership groups

## Status

Accepted

The maintainer [confirmed the boundaries](#human-inputs) on 2026-12-18.

## Scope

Ownership of a joint guarantee, not the repository's top-level layout.

## Sources

### Human inputs

Agent summary of the maintainer's correction on 2026-12-18: the maintainer
withdrew the earlier permission to use a memberless group for joint
contracts. The new concept is only for joint contracts and cannot have
direct members. In follow-up answers the maintainer required a group
to have at least one direct component, allowed the new owner to register
verification projects under `tests/` and required at least two distinct
registered components as participants.

### Prior decisions and constraints

Keep [owner-local tests](0005-keep-tests-with-their-owner.md) and
[component identity](0009-distinguish-groups-components-and-projects.md).
Change the [catalog and reader together](0010-evolve-the-catalog-and-eng-together.md).

### Agent proposals and research

The name `JointContract`, the catalog field names and references by
native Component ID are engineering choices. They do not prescribe
directory names, a repository owner API or nested groups.

## Context

A service can combine independently supported components. A component
can take part in several such guarantees but have only one direct group.

## Decision drivers

Give each promise one owner. Avoid transferring participants, duplicating
their projects or accidentally gaining a right to register members later.

## Options considered

- An empty group reuses the membership interface, including the ability
  to acquire a member. It cannot express the prohibition.
- A repository-owned suite needs no new type but obscures the boundary
  between a product interaction and repository checks.
- A separate contract owner requires coordination across readers. It can
  reuse scope lookup and verification without exposing membership.

## Decision

Use a [joint contract](../../03-requirements/joint-contracts.md#joint-001)
for a joint-only scope. A group has members; a joint contract references
participants. Neither one is a component. Both may own verification
projects without owning a primary product project.

## Consequences

A Group Path with no members is no longer a valid declaration. Do not
convert it implicitly. Recheck participant references on identity changes.
A new path for the same ID need not change the reference. Existing groups
can keep their member guarantees. No existing guarantee changes owner
merely because it has multiple participants.

## Confirmation

[Exercise the joint contract](../../06-acceptance/joint-contracts.md#joint-001)
with a member of another group and a standalone component. Reject empty
groups, an unknown or repeated participant, a product registration and
direct or nested members. Verify that both participants retain their
own identities and suites. Review whether a declared helper actually
serves the named joint contract; location alone cannot prove its purpose.

## Related artifacts

[Registration](../repository-layout.md#registration), [typed catalog](../../../verification/catalog/Catalog.pkl)
and [eng lookup](../../../../scopes/eng/docs/04-contracts/command-results.md#context).

## Supersession

This extends ADR-0009 with a distinct owner and narrows group membership.
It replaces the withdrawn interpretation, not ADR-0009's component and
project rules. No successor.
