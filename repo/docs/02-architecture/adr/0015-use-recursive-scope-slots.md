# ADR-0015 — Use recursive scope slots and a repository asset directory

## Status

Accepted

The repository maintainer selected both placements in the
[2026-12-18 layout review](#human-inputs). This does not approve any
particular relocation of original material or waive review.

## Scope

The checkout, its repository assets and every registered scope.
Applies equally to additions, moves, imports, promotions and maintenance.

## Sources

### Human inputs

Agent summary of the maintainer's answers in the 2026-12-18 layout
review. For child placement the maintainer chose `scopes/` at every
level. For repository storage the maintainer chose `repo/` for the
catalog, documents, models, verification, tests and transitional scripts.
Keep native host entry points at the checkout root. The maintainer
did not select the agent's recommendation to leave engineering assets
at the root.

### Prior decisions and constraints

[ADR-0005](0005-keep-tests-with-their-owner.md) keeps suites local.
[ADR-0009](0009-distinguish-groups-components-and-projects.md)
separates native declarations from membership, identity and use. [ADR-0013](0013-separate-joint-contracts-from-groups.md)
keeps joint scopes independent. [ADR-0010](0010-evolve-the-catalog-and-eng-together.md)
requires a matching reader. [ADR-0014](0014-engineering-authority.md)
places engineering decisions in the CLI. [INPUT-005](../../03-requirements/original-inputs.md#input-005)
governs moves, including the change in repository document location.

### Agent proposals and research

The agent compared flat placement, a top-level container and recursive
slots. The [move cases](../../06-acceptance/layout.md#layout-001)
are derived from those probes. The check name and host entry list
are implementation choices, not additional human instructions.

## Context

A valid catalog can describe a directory between an owner and its child
that exists only to select build settings. A metadata change can then
force a move, change inherited guidance or silently exclude source files.

## Decision drivers

Allow one navigation rule at every depth. Separate repository material
from products. Keep native discovery, ownership, membership and
participation independent of build profiles.

## Options considered

- Direct children mixed with assets keep paths short but compete with
  names such as `tests` and `shared`.
- One container only at the root reduces clutter but changes the child
  rule at the next level.
- A child slot at each level costs a path segment but removes both
  ambiguities. Putting repository assets beside the slot avoids moving
  originals; grouping those assets in `repo/` makes the host boundary
  explicit at the cost of a separate asset path.

## Decision

Use the [physical layout](../repository-layout.md#physical-layout).
Peers occupy one flat list under their parent's `scopes/` slot, never
a hierarchy by audience, language or delivery type. Use `repo/` for
the repository's own engineering assets. Neither name is an owner.

## Consequences

Keep the repository identity `.`; separate its asset path from its
child slot. A group member's enclosing component need not be its group.
Import build settings deliberately. Recheck agent instructions, package
inputs, lockfiles, tool discovery, Git version inputs and old references
on moves. A valid topology alone establishes none of those facts.

## Confirmation

Test [LAYOUT-001](../../06-acceptance/layout.md#layout-001) against the
whole checkout. Reject an extra `libraries/` level even when every
catalog entry follows the move. Exercise nested members, independent
contracts and an unregistered child. Verify that repository assets
resolve without assigning every loose file to the repository.
Review [actual consumers](../repository-layout.md#developing-a-component)
and the [full change](../../01-governance/repository-checks.md#reviewing-changes-to-checks);
the candidate cannot grant approval for changed coverage or original inputs.

## Related artifacts

[Scope model](../engineering-scopes.md) and
[command contract](../../../../scopes/eng/docs/04-contracts/layout.md).

## Supersession

No accepted record is superseded. This chooses the previously open
physical placement without replacing owner-local tests, typed identity,
native inputs, existing nesting rules or independent review.
