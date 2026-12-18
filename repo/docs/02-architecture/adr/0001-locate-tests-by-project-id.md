# ADR-0001 — Locate tests by native Project ID

## Status

Superseded

[ADR-0005](0005-keep-tests-with-their-owner.md) replaced this layout
on 2026-12-15. The following decision describes the original rule.

Accepted by the repository maintainer on 2026-12-15 in the
[project layout review](#project-layout-review). The decision covers how
to identify the owner of a test suite and where to place it.

## Scope

Repository-wide, including independently governed projects in nested
collections.

## Sources

### Human inputs

[Initial idea, Wave 2](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_initial-idea.md#2026-12-14-wave-2)
identifies source and test roles, visibility and project kind as dimensions
of governance. It leaves the physical test path open.

#### Project layout review

Agent summary of the maintainer's 2026-12-15 chat review. The maintainer
questioned whether tests needed the same visibility and kind directories as
source. They accepted grouping tests by Project ID and specified that each
ecosystem should define and manage the ID. They also distinguished projects
from the releases and publications they contribute to.

### Prior decisions and constraints

[Tool choices, Wave 1](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_02_initial-tools-choices.md#2026-12-14-wave-1)
calls for native toolchains across C#, Python and JavaScript or TypeScript.
Test placement must work across those ecosystems.

### Agent proposals and research

The [workflow export](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_tla-to-csharp-workflow.json)
contains two earlier designs. Final assistant response
`c703d10f-a3e2-52d2-9c2f-6390b17f9144`, section 18, groups tests by method.
Final assistant response `9a09e9e8-9c75-5ff8-b220-8851a753db17`, section 3, places
them beside each component. The initial layout proposal in the later chat
review mirrored the source classification under `tests/`.

## Context

A library can be tested through an executable consumer. The consumer has
its own native name and dependencies. The library owns the behavior under
test. Making the library public changes its support commitments while the
suite continues to exercise the same project.

## Decision drivers

- Find all tests owned by a project, including suites in another language.
- Keep the source and test trees distinct and make ownership unambiguous.
- Allow changes to audience, project kind and publishing targets without
  moving unrelated test files.

## Options considered

| Layout | Advantage | Cost |
| --- | --- | --- |
| Group by test method | Easy to find all suites of one kind | A project's tests are spread across directories. |
| Place tests inside each source project | Nearby context for project work | Repository-wide source and test selection must distinguish nested roles. |
| Mirror source categories under `tests/` | Ownership follows a path substitution | Reclassifying a project also moves its suites. |
| Group by native Project ID under `tests/` | One location per owner survives reclassification | Discovery must resolve native IDs and check uniqueness. |

## Decision

Place suites under `tests/<project-id>/` in the same collection as the
source project. Use the Project ID of the behavior's owner. For a suite
spanning several projects, identify the other participants in its
documentation or configuration.

## Consequences

Test projects keep their own native names and can group suites by method
inside the owner's directory. A real ID change requires moving the suite
and updating references. Duplicate IDs or an ambiguous source owner prevent
reliable discovery.

## Confirmation

Check the [placement examples](../repository-layout.md#registration)
against the native ID rules. A move of `eng` from private to public must
preserve `tests/eng/`. A scoped name such as `@example/clock` must retain
its scope in both paths. A duplicate ID or a suite with no source owner
should produce a discovery error. Automated discovery is planned work.

## Related artifacts

- [Source classification](0002-group-source-by-visibility-and-kind.md)
- [Native project identities](0003-use-native-project-identities.md)
- [Project identity rules](../../01-governance/component-classification.md#component-identity)
- [Test ownership](../../01-governance/component-classification.md#tests)
- [Repository layout](../repository-layout.md#component-paths)

## Supersession

[ADR-0005](0005-keep-tests-with-their-owner.md) keeps the distinction
between ownership and coverage and places suites with their owner.
