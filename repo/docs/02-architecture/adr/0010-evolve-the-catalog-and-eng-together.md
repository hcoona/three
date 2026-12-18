# ADR-0010 — Evolve the catalog and eng together

## Status

Accepted

The maintainer approved [atomic catalog and reader changes](#human-inputs)
on 2026-12-16. The hook and the CLI use the typed export. The
[caller selects the executable](../../../../scopes/eng/docs/04-contracts/execution.md#repository-checks).

## Scope

Changes to the repository catalog, its Pkl schema and export, and
the `eng` commands that interpret them in this repository.

## Sources

### Human inputs

[Tool choices, Wave 2](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_02_initial-tools-choices.md#2026-12-14-wave-2)
calls for Pkl to generate consistent outputs from one configuration.
[Initial idea, Wave 1](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_initial-idea.md#2026-12-14-wave-1)
requires an installable engineering tool.

Agent summary of the 2026-12-16 catalog review. The maintainer proposed
changing the catalog and its reader atomically in the same repository.
They accepted the agent's recommendation to keep the typed Pkl CLI
export, drop independent format versioning and handle stale executables
through build selection.

### Prior decisions and constraints

[ADR-0004](0004-package-eng-as-a-dotnet-tool.md) chooses .NET tool
delivery. [ADR-0009](0009-distinguish-groups-components-and-projects.md)
defines the catalog's ownership and registration semantics.

### Agent proposals and research

The agent compared the [Pkl CLI](https://pkl-lang.org/main/current/pkl-cli/index.html)
and [binding interfaces](https://pkl-lang.org/main/current/bindings-specification/index.html).
[Producer tests](../../../verification/catalog/README.md#typed-export)
and a [.NET prototype](../../../../scopes/eng/verification/catalog-inputs.md)
exercised custom output, type mismatches and reader behavior.

## Context

A catalog field can keep its name and type while its path base changes.
A validation rule can also change without any change to the catalog.
An old executable can therefore accept every field and return a wrong
owner. The repository can build and test both sides of the interface
in a single change.

## Decision drivers

Keep the reader and validation rules current, preserve every declaration,
reuse the checkout's Pkl toolchain and avoid duplicate configuration.

## Options considered

| Option | What it establishes | Cost or gap |
| --- | --- | --- |
| Independently version the export | Readers can reject an explicitly marked incompatible format. | Requires tracking which changes need a new version. A marker cannot detect stale validation logic. |
| Build the reader from the checkout and evaluate its typed export | Changes to rules and data travel together. Pkl checks the imported type. | Requires a current build and Pkl at execution time. |
| Render the author's module directly | Uses one Pkl invocation with no export module. | Custom output can omit declarations. An unrelated module can render identical fields. |
| Commit generated JSON | Readers can operate without Pkl. | Each local edit requires regeneration and a freshness check. |

## Decision

Commit a catalog contract change together with all affected declarations,
schema, export, `eng` logic, checks and guidance. An ordinary registration
that uses the existing contract needs no corresponding reader change.

Use the [typed export](../../../verification/catalog/Export.pkl) through
`pkl eval` once per invocation. The JSON is internal to one checkout.
Support the matching reader and catalog together. No cross-revision
compatibility or separate format version is required.

Select the [reader inputs](../../../../scopes/eng/docs/04-contracts/execution.md#repository-checks)
from the current worktree for development, including uncommitted edits,
and from the exact revision being validated for CI.
Keep packaging and publication independent of routine repository checks.

## Consequences

The producer and consumer can change in one commit. Review changes to
both sides and check the resulting behavior independently. A successful
decode cannot establish which build ran. An installed tool selected by
another repository needs that repository's own compatibility policy.

## Confirmation

Run the [producer checks](../../../verification/catalog/README.md#typed-export)
and [input model](../../../../scopes/eng/verification/README.md#catalog-inputs).
Exercise [catalog evaluation](../../../../scopes/eng/docs/06-acceptance/first-version.md#catalog-evaluation)
and [build selection](../../../../scopes/eng/docs/06-acceptance/first-version.md#eng-004)
on the same checkout, including a rule-only change.

## Related artifacts

- [Evaluation contract](../../../../scopes/eng/docs/04-contracts/catalog-evaluation.md)
- [Repository hook](../../01-governance/repository-checks.md#before-a-commit)

## Supersession

This decision has no predecessor or replacement.
