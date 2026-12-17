# ADR-0006 — Select the initial ecosystem toolchains

## Status

Accepted

The maintainer accepted the [initial selection](#toolchain-review) on
2026-12-15. This establishes defaults for planning project checks. Version
resolution, installation and enforcement are separate work.

## Scope

The first C#, Python and TypeScript or JavaScript projects in this template.

## Sources

### Human inputs

[Tool choices, Wave 1](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_02_initial-tools-choices.md#2026-12-14-wave-1)
calls for mise, per-ecosystem dependency management and shared hk checks.

#### Toolchain review

Agent summary of the 2026-12-15 chat review. The maintainer asked to
compare current tools, including Ruff and Pyrefly, and agreed to use the
agent's recommended combination for now. The agent recommended Pyrefly
first and kept ty as an alternative.

### Prior decisions and constraints

[ADR-0004](0004-package-eng-as-a-dotnet-tool.md) selects .NET 11 for
`eng`. Apply the [version policy](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_03_dependency-version-management.md)
when introducing dependencies.

### Agent proposals and research

The agent compared tools on temporary projects with different visibility,
kind and test roles. The [observations below](#confirmation) informed the
selection. They cover a small set of configuration and diagnostic cases.

## Context

The same rule may need to cover libraries in several groups while leaving
their tests and nested applications alone.

## Decision drivers

Keep role-specific rules expressible, retain full project type checks
and avoid requiring two tools for the same check.

## Options considered

- [Pyrefly](https://pyrefly.org/en/docs/configuration/) provides a strict
  preset for selected libraries. [ty](https://docs.astral.sh/ty/reference/configuration/#overrides)
  needed less care with overlapping paths in the sample. Ruff can supply
  annotation rules with either checker.
- Both Biome and Oxc applied the sample lint rules to the intended files.
  Oxc offered a [type-aware lint](https://oxc.rs/docs/guide/usage/linter/type-aware)
  for unhandled promises where the corresponding [Biome rule](https://biomejs.dev/linter/rules/no-floating-promises/javascript/)
  was experimental. A separate compiler check preserves coverage of files
  omitted from lint.

## Decision

Use these defaults when adding each ecosystem.

| Ecosystem | Project tooling | Formatting | Static analysis | Types | Tests |
| --- | --- | --- | --- | --- | --- |
| C# | .NET SDK, NuGet and .NET tools | `dotnet format` | Roslyn analyzers | C# compiler | MSTest |
| Python | uv | Ruff | Ruff | Pyrefly | pytest |
| TypeScript and JavaScript | pnpm | Oxfmt | Oxlint with type-aware rules | TypeScript 7 (`tsc`) | Vitest |

## Consequences

Each ecosystem owns its manifests and lockfiles. A project's actual
configuration determines the files covered and the rules enabled.
Strictness, JavaScript type-checking scope and hook selection remain open.

## Confirmation

For each ecosystem, run checks on a library, its tests and a nested
application. Plant one shared violation and one role-specific violation.
Verify both the expected diagnostics and their absence outside the role.

In temporary Linux samples on 2026-12-15, Ruff 0.17.7, Pyrefly 1.5.3 and
ty 1.4.0 distinguished the 11 Python cases after adjusting Pyrefly's
overlapping rules. Two child cases initially received the parent rule.
Oxlint 1.97.0 and Biome 2.6.11 distinguished the 22 JS and TS files.
Excluding one erroneous TS file from lint while keeping it in the compiler
project produced 10 type errors in Oxlint's type check and 11 in
TypeScript 7.0.2. These probes did not compare test runners or measure CI
performance.

## Related artifacts

[Repository checks](../../01-governance/repository-checks.md) lists the
checks contributors can run today.

## Supersession

This record has no predecessor or replacement.
