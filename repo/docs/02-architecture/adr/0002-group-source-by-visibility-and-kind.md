# ADR-0002 — Group source projects by visibility and kind

## Status

Superseded

[ADR-0007](0007-register-governed-projects-in-pkl.md) replaced the
classification directories on 2026-12-15.

This record documents the source layout accepted by the repository
maintainer in the [2026-12-15 layout discussion](#layout-discussion).
It covers the two source categories and their order.

## Scope

The `src/` tree of each project collection, including nested collections.
[ADR-0001](0001-locate-tests-by-project-id.md) covers the test tree.

## Sources

### Human inputs

[Initial idea, Wave 2](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_initial-idea.md#2026-12-14-wave-2),
items 1–3, raises visibility, role and kind as possible dimensions for
shared governance and configuration.

#### Layout discussion

Agent summary of the maintainer's 2026-12-15 chat review. After adding
applications, libraries and APM packages to Wave 2, the maintainer agreed
to the proposed source hierarchy and asked for empty categories to survive
a Git checkout. The maintainer left the choice of placeholder open.

### Prior decisions and constraints

[Tool choices, Wave 3](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_02_initial-tools-choices.md#2026-12-14-wave-3)
places authored APM skills in governed source projects, including skills
that the repository consumes itself.

### Agent proposals and research

The layout proposals in the chat review first grouped source by visibility,
then added a level for the consumer contract after the Wave 2 amendment.

## Context

An internal CLI and a supported library can share a language and toolchain
while having different installation, compatibility and verification needs.

## Decision drivers

Make the intended audience and consumer contract visible when browsing.
Support shared rules without coupling project placement to the build system.

## Options considered

| Source layout | Benefit | Cost |
| --- | --- | --- |
| One directory per project directly under `src/` | Short paths | Readers need other information to identify both categories. |
| Group by visibility alone | Makes the support boundary visible | Applications, libraries and bundles with different obligations share one category. |
| Group by visibility, then kind | Exposes both dimensions consistently | A change in either classification moves the source directory. |

## Decision

Place source projects under `src/<visibility>/<kind>/<project-id>/`.
Choose visibility by the support commitment and kind by the supported use.

## Consequences

Projects can share category-specific rules across ecosystems. A change of
audience or kind requires updating source path references. The owner of
existing tests stays the same when the Project ID is stable.

## Confirmation

Review the [placement examples](../repository-layout.md#registration).
A repository-only CLI belongs under `src/private/app/` even if distributed
as a package. A skill supported for external consumers belongs under
`src/public/apm/` even if it is also installed locally.

## Related artifacts

- [Audience and delivery contract](../../01-governance/component-classification.md#audience)
- [Source and test paths](../repository-layout.md#component-paths)

## Supersession

[ADR-0007](0007-register-governed-projects-in-pkl.md) records commitments
in the catalog and retires the empty category directories.
