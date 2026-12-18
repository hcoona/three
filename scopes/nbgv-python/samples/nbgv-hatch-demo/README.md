# nbgv Hatch Demo

## Overview

- Illustrates how to configure Hatch to source package versions from [nbgv-python](../../library/README.md).
- Uses a local `version.json` compatible with Nerdbank.GitVersioning to describe the version recipe.
- Uses the library's command discovery for the external `nbgv` CLI.

This README owns sample usage. The library's [architecture](../../docs/02-architecture/overview.md) and [Hatch integration design](../../docs/02-architecture/hatch-integration.md) own its implementation rationale and evidence limits. The sample does not establish a library support or publication promise.

## Quickstart

Use a standalone clone with the sample version inputs committed. From
the repository root restore the [pinned .NET tool](../../../../.config/dotnet-tools.json)
with `mise exec -- dotnet tool restore`. NBGV 3.11.202-beta can fail in
repositories with Git relative worktrees ([#2548](https://github.com/hcoona/three/issues/2548)).
Do not change a shared repository's Git settings or substitute a version.
Use a separate clone for a fresh metadata resolution in that case.

Run these commands from `scopes/nbgv-python/samples/nbgv-hatch-demo` within the repository so Hatch selects this sample's configuration. Ensure the real NBGV CLI is available before synchronizing, since package metadata resolution can invoke it.

1. Synchronize the workspace environment: `uv sync --package nbgv-hatch-demo`.
2. Inspect the calculated version: `uv run --package nbgv-hatch-demo hatch version`.
3. Build the demo or reinstall it in editable mode to generate `src/nbgv_hatch_demo/_version.py`. The version query leaves the file untouched.
4. Import `nbgv_hatch_demo` to consume the dynamic version at runtime.
5. Access `nbgv_hatch_demo.VERSION_TUPLE` or call `nbgv_hatch_demo.pep440_version("2.0.0-rc.1")` to inspect the templated helpers.

## Project Layout

- `pyproject.toml`: Declares Hatch build metadata and the `nbgv` version source configuration.
- `version.json`: Defines the Nerdbank.GitVersioning recipe (`1.2.3-alpha.{height}` with inheritance). Non-public builds project to `1.2.3aN.dev0+g<version-commit>` so they sort below the corresponding public `1.2.3aN`.
- `src/nbgv_hatch_demo/_version.py`: Generated at build time using the custom template in `pyproject.toml`.
- `src/nbgv_hatch_demo/__init__.py`: Re-exports the generated constants and provides a convenience `pep440_version()` function. Without the generated module, it falls back to installed metadata or `0.0.0`, and `pep440_version()` returns its input unchanged.

## Notes

- Ensure `nbgv` (the Nerdbank.GitVersioning CLI) is installed; the plugin auto-discovers it from `PATH` or via `dotnet tool run`.
- The custom template renders raw Nerdbank fields (`{SimpleVersion}`, `{SemVer2}`, `{GitCommitId}`), the PEP 440-normalized value, and a tuple representation (`{version_tuple}`).
