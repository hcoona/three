# ADR-0003 — Use native project identities

## Status

Superseded

[ADR-0007](0007-register-governed-projects-in-pkl.md) retained unique
native identities and removed the path requirement on 2026-12-15.

Accepted by the repository maintainer in the [2026-12-15 identity review](#human-inputs).
This record covers the source of identity and its uniqueness.

## Scope

Independently governed source projects throughout the repository. A project
may have several build targets, test runners and distribution artifacts.

## Sources

### Human inputs

Agent summary of the 2026-12-15 identity review in chat. The maintainer agreed to
repository-wide uniqueness with the qualification that each ecosystem
defines and manages its Project IDs. They cited C#, Python and Node.js
as examples and raised the distinction between projects and publishing.

### Prior decisions and constraints

[Tool choices, Wave 1](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_02_initial-tools-choices.md#2026-12-14-wave-1)
calls for ecosystem-native toolchains. [ADR-0001](0001-locate-tests-by-project-id.md)
requires an unambiguous owner for each project's tests.

### Agent proposals and research

The agent proposed using a directory name as the ID or declaring a separate
identifier in repository metadata. The [native identity mappings](../../01-governance/component-classification.md#component-identity)
document the conventions chosen for the initial ecosystems and link to the
native specifications.

## Context

A project can change audience, move between source categories or ship
several packages. Its requirements and tests still need a stable owner.

## Decision drivers

Keep one authoritative name per governed project. Resolve references across
categories and ecosystems, including projects with no published artifacts.

## Options considered

| Identity source | Benefit | Cost |
| --- | --- | --- |
| Source path | Directly visible in a checkout | Reclassification changes the path, and a directory name can drift from the native project. |
| Separate repository identifier | Can survive a native rename | Each project must maintain an additional mapping. |
| Published artifact name | Familiar to package consumers | A project may have zero or several distribution names. |
| Native source project | Reuses the name the owning toolchain understands | Requires ecosystem-specific resolution and repository-wide collision checks. |

## Decision

Derive the Project ID from the native source project. Require the resolved
ID to be unique across the repository. Use it in paths and references.

## Consequences

Moving a project between categories preserves its ID. Changing a separate
distribution name also preserves it. When one declaration serves both
purposes, a rename can require migrating project references and paths.

## Confirmation

Compare the source declaration, project directory and test owner. Two
Python projects named `Clock_Parser` and `clock.parser` must be reported
as a collision. Changing only the NuGet package ID for `Clock.Core.csproj`
must preserve the `Clock.Core` Project ID.

## Related artifacts

- [Project identity rules](../../01-governance/component-classification.md#component-identity)
- [Releases and publishing](../../01-governance/component-classification.md#releases-and-publishing)
- [Project placement](../repository-layout.md#registration)

## Supersession

[ADR-0007](0007-register-governed-projects-in-pkl.md) selects the native
entry explicitly. Its Project ID can differ from its directory name.
