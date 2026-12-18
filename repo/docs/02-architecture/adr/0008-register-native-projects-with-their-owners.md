# ADR-0008 — Register native projects with their owners

## Status

Superseded

[ADR-0009](0009-distinguish-groups-components-and-projects.md) replaced the catalog
vocabulary and fields on 2026-12-16. The original decision follows.

In the [2026-12-16 registration review](../../03-requirements/groups.md#intent-and-constraints),
the maintainer adopted registration of all native projects, including
helpers and tests, with several registrations allowed under one Project.

## Scope

Repository ownership, identity and discovery of native projects.
The [catalog fields](../repository-layout.md#registration) implement
this choice. Automated checkout verification remains planned work.

## Sources

### Human inputs

[Directory structure, Wave 1](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_04_directory-structure-project-group.md#2026-12-14-wave-1)
describes several tests per project and tests spanning projects. The
[registration review](../../03-requirements/groups.md#intent-and-constraints)
extends the coverage requirement to internal helpers.

### Prior decisions and constraints

[ADR-0007](0007-register-governed-projects-in-pkl.md#decision) selects
one native entry for each Project ID. [ADR-0005](0005-keep-tests-with-their-owner.md#decision)
places a test with the project or group that promises the behavior.

### Agent proposals and research

The agent proposed distinguishing a native registration from independent
governance in the [Orders example](../../06-acceptance/groups.md#project-registrations).
The [checkout probes](../../../verification/catalog/README.md#probe-for-missed-registrations)
show which omissions catalog evaluation alone cannot reveal.

## Context

An application can reference two libraries, one an internal build detail
and one a supported product. Both have native project files. A reference
alone reveals neither the intended owner nor whether a registration is
missing. The same problem occurs with a test exercising several projects.

## Decision drivers

Make omissions detectable, keep native names authoritative and preserve
the owner of a requirement when implementation details change.

## Options considered

| Register | Detecting omissions | Effect on ownership |
| --- | --- | --- |
| Only primary entries | Each additional build file needs interpretation. | Few edits, but a parent can hide a missed child. |
| Every native project as a separate Project | Compare the two inventories directly. | Extracting a helper creates another governance boundary. A group test would need its own Project ID. |
| All native projects under their owners | Compare exact paths and check roles. | One registration per file. Helpers and tests can change without adding owners. |

## Decision

Register each authored native project once under its owner. The primary
entry provides the Project ID. Helpers and tests retain their native names
and resolve to their owner's scope. A group can register a test directly
without acquiring a primary entry. Record each native path relative to
its owner and keep the independent contracts on the Project.

## Consequences

Moving a helper or test project can require a catalog edit. A helper
gaining an independent contract changes role and owner in one change.
Registration makes that change visible even when the file stays in place.
Pure configuration and fixtures need no catalog entries. Identifying
which files actually declare projects still requires ecosystem knowledge
and review of ambiguous cases.

## Confirmation

Run the [schema tests](../../../tests/test_catalog.py) and
[ownership checks](../../../../scopes/eng/verification/README.md#declaration-discovery).
Try the [CLI cases](../../../../scopes/eng/docs/06-acceptance/first-version.md#project-ownership)
with the helper registration removed and with a group test claimed by
a participant. Both must fail verification without changing the primary ID.

## Related artifacts

- [Registration and discovery requirements](../../03-requirements/groups.md#group-005)
- [Worked catalog](../../../verification/catalog/example.pkl)

## Supersession

This extended [ADR-0007](0007-register-governed-projects-in-pkl.md) to
cover additional native projects.

[ADR-0009](0009-distinguish-groups-components-and-projects.md) supersedes this decision.
