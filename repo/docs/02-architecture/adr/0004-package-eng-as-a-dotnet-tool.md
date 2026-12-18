# ADR-0004 — Package eng as a .NET 11 tool

## Status

Accepted

Accepted by the repository maintainer in the [2026-12-15 CLI review](#cli-review).
The decision covers the language, target platform and tool format.
The experiments below leave the local update procedure open.

## Scope

The implementation platform and packaging of the repository's engineering
CLI, `eng`.

## Sources

### Human inputs

[Initial idea, Wave 1](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_initial-idea.md#2026-12-14-wave-1),
item 1, requires a governed, installable software project.
[Tool choices, Wave 1](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_02_initial-tools-choices.md#2026-12-14-wave-1)
identifies three initial ecosystems and their native tool managers.

#### CLI review

Agent summary of the 2026-12-15 chat review. The maintainer approved C#
on .NET 11, packaging and installing `eng` as a .NET tool, and an initial
scope of `eng context` and `eng verify projects`. They pointed to
`hcoona/three` for SDK selection and asked how edits could be installed
locally. The local installation tests below address that question.

### Prior decisions and constraints

`eng` is a [private application](../../01-governance/component-classification.md#delivery-contract).
Apply the [dependency version policy](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_03_dependency-version-management.md)
to its SDK and package dependencies.

### Agent proposals and research

In the [workflow discussion](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_tla-to-csharp-workflow.json),
user message `7b5e3696-310a-4b7a-a526-459c86504b36` names C# and .NET 11
for the example backend. The recommendation to use C# for the CLI comes
from final assistant response `9a09e9e8-9c75-5ff8-b220-8851a753db17`,
section 6.

In `hcoona/three`, [global.json](https://github.com/hcoona/three/blob/698854df46d41f900597392a538e16c412d1f927/global.json)
selects the SDK and [mise.toml](https://github.com/hcoona/three/blob/698854df46d41f900597392a538e16c412d1f927/mise.toml)
enables [mise's .NET version reader](https://mise.jdx.dev/lang/dotnet.html).
This lets both tools read one declaration from a fresh checkout.

## Context

Contributors need an installable tool they can develop alongside the
projects it checks. A change under review can also change the checks
themselves. Running an earlier binary can make the result misleading.

## Decision drivers

Use an ecosystem's native tooling and make dependency resolution
reproducible. Compare how each option handles a local package and a
rebuild with the same version.

## Options considered

All three prototypes read the same APM manifest from an installed command.
The difference that matters here is what the installation needs after
the build.

| Candidate | Local installation tested | Cost |
| --- | --- | --- |
| C# and [.NET tools](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-tool-install) | The tool package included its YAML parser. An empty tool directory and the local package were sufficient with the runtime installed. | Requires the SDK to build and a compatible runtime to execute. Reusing an installation path can retain an earlier build. |
| Python and [uv](https://docs.astral.sh/uv/concepts/projects/sync/) | A locked project sync and a separate wheel install both provided an executable. | The wheel needed PyYAML in its environment. Reusing the synced environment missed a source edit in the probe. |
| JavaScript and [pnpm](https://pnpm.io/cli/pack) | Installed a local tarball into a consumer using a frozen lockfile. | The consumer resolved the YAML parser separately and needed a new lock for a changed tarball. |

## Decision

Implement `eng` in C# on .NET 11. Package and install it as a .NET tool.

## Consequences

Contributors building the CLI need the SDK selected by [global.json](../../../../global.json).
The root SDK selection also applies to other .NET projects in its scope.
The package format permits local installation without publishing to
NuGet.org. It leaves the package version and update policy open.

## Confirmation

Check that the C# project targets .NET 11 and run the
[installation scenario](../../../../scopes/eng/docs/06-acceptance/first-version.md#eng-003)
against its packaged executable. The [installation test](../../../../scopes/eng/tests/test_eng_delivery.py)
runs two builds of the CLI with the same version from separate local
installations.

**Prototype observations**

In an isolated Linux x64 prototype with SDK 11.0.101, reinstalling or
updating version 0.1.0 in place kept the installed build. Installing the
rebuilt package into an empty tool directory or uninstalling first ran the
changed build. Distinguish the builds by their output, even when the
installer reports success.

## Related artifacts

- [Engineering CLI scope and requirements](../../../../scopes/eng/docs/README.md)
- [SDK selection](../../01-governance/repository-checks.md)

## Supersession

This decision has no predecessor or replacement.
