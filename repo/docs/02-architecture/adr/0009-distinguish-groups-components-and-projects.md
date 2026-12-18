# ADR-0009 — Distinguish groups, components and projects

## Status

Accepted

The maintainer approved the terminology and catalog migration in the
[2026-12-16 naming review](#human-inputs).

## Scope

Repository ownership, registration and the vocabulary used by `eng`,
review guidance and behavioral models.

## Sources

### Human inputs

[Directory structure, Wave 1](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_04_directory-structure-project-group.md#2026-12-14-wave-1)
describes shared specifications and overlapping tests. The
[registration review](../../03-requirements/groups.md#intent-and-constraints)
covers helpers, test projects and independent contracts.

Agent summary of the naming review, 2026-12-16. The maintainer
reported that the three uses of “project” were difficult to distinguish,
asked for clearer names and approved the agent's proposed vocabulary
and its application throughout the repository.

### Prior decisions and constraints

[ADR-0005](0005-keep-tests-with-their-owner.md) places a suite with the
owner of the guarantee. [ADR-0007](0007-register-governed-projects-in-pkl.md)
separated directory placement, identity and support commitments.
[ADR-0008](0008-register-native-projects-with-their-owners.md) required an
explicit owner for every project, including helpers.

### Agent proposals and research

The agent proposed reserving “project” for the ecosystem declaration
and naming the other two concepts by their role. The
[Orders example](../../06-acceptance/groups.md#project-registrations)
tests the distinction with a library, two suites and a shared helper.

## Context

Adding a test project requires registration. It need not create another
owner of requirements or another support commitment. Calling both
things projects made “register the project” ambiguous. Using the same
catalog field for membership and for file declarations would repeat
the ambiguity in tooling.

## Decision drivers

A reader should know which object owns a guarantee, which identifier
to use and which file to register. Names must work for applications,
libraries, APM bundles and tests across ecosystems.

## Options considered

| Terms | Effect on registration and identity |
| --- | --- |
| Project Group, Project, Native Project | Preserves the previous schema. Omitting one qualifier changes whether a new ID is required. |
| Group, Project, Build Target | Distinguishes the owner from a build input. A package can have several targets and an APM bundle needs no build. |
| Group, Component, Project | Gives each object a distinct noun and keeps ecosystem terminology. Requires a coordinated catalog and documentation change. |

## Decision

Use a typed Pkl catalog with three distinct concepts.

- A **group** collects related components and can own shared guarantees
  and test projects. Its **Group Path** identifies its root.
- A **component** owns an independent contract. Its **Component ID**
  comes from the ecosystem name of its one primary project. Register
  any other projects with that component. Record supported uses and
  audiences separately from membership and publishing.
- A **project** is declared by its ecosystem. Locate it by its owner's
  type and identifier plus the owner-relative **Project Path**.

Use `components` for both standalone components and members of a group.
A component declares `primaryProject` and optionally `additionalProjects`.
A group's own `projects` list contains only its directly owned projects.

## Consequences

A group and a component can share the same spelling. Callers preserve
the owner type. Promoting a helper to its own component changes the
registration even when the project file stays in place. A component
move can preserve its ID. Catalog consumers must adopt the new fields
together. The schema cannot discover a missing file or infer an owner.

## Confirmation

Run the [catalog checks](../../../verification/catalog/README.md)
and [ownership models](../../../verification/README.md). Reject a
component without a primary project and a group with one. Check the
[same-name case](../../06-acceptance/groups.md#group-004) and ensure that
registering a second suite leaves Component IDs unchanged. Checkout
reconciliation still requires the [CLI acceptance cases](../../../../scopes/eng/docs/06-acceptance/first-version.md#project-ownership).

## Related artifacts

- [Component identity and support commitments](../../01-governance/component-classification.md)
- [Registration](../repository-layout.md#registration)
- [Identifiers and references](../../01-governance/traceability.md#identifiers-and-references)

## Supersession

This supersedes [ADR-0007](0007-register-governed-projects-in-pkl.md)
and [ADR-0008](0008-register-native-projects-with-their-owners.md).
The owner-local placement decision remains in force.
[ADR-0013](0013-separate-joint-contracts-from-groups.md) adds joint
contracts and requires at least one direct member per group.
