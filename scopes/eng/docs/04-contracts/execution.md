# Running the engineering CLI

Keep using an installed `eng` across branch switches when its build inputs
still match. Commands that interpret the catalog require Git and Pkl in the
caller's environment. [Pytest execution](pytest.md) consumes a sealed
native selection, not the catalog. It needs the selected Python
environment and, for isolated projects, uv. [Node commands](node.md)
consume the selected member step and environment. [.NET targets](dotnet.md)
use the selected SDK, inner build and native discovery. Neither
interprets the catalog.
See [local setup](../../../../README.md#local-checks).

## Repository checks

[ADR-0010](../../../../repo/docs/02-architecture/adr/0010-evolve-the-catalog-and-eng-together.md#decision)
uses the selected checkout to determine which rules and data apply.

| Question | Inputs | When to act |
| --- | --- | --- |
| Which executable can run? | The CLI's source, effective build configuration and dependencies, including shared inputs outside its directory | Reuse a matching installation or direct build. Select another artifact or build only when a match is unavailable. |
| Which files does the command read? | The caller's current catalog, schema, export, project files and guidance | Evaluate the [typed export](catalog-evaluation.md) and inspect the relevant files on every invocation that reads the catalog. |

For [ENG-004](../03-requirements/first-version.md#eng-004), the caller
selects the tool. For example, a known installation still matches after
a change limited to project registrations. A change to the meaning of
a catalog field must include any necessary reader changes. A local
edit to a compiled validation rule alone can make the installation stale.

A commit ID and a clean or dirty flag can conceal different local
edits. A shared package version and successful decoding can conceal
different validation logic.
If the caller cannot establish a match, report that uncertainty or
explicitly obtain a matching build before relying on the result.
The [model](../../verification/README.md#checkout-execution) assumes
this evidence. In a trusted checkout the [repository task](../../../../repo/docs/04-contracts/bootstrap.md)
can make the selection. It reuses only [known direct builds](../../../../repo/docs/05-design/bootstrap.md#reuse-profile).
It does not inspect or change installed copies.

Run the selected executable from the original working directory with
the original arguments. Keep the checkout stable during the command.
Switching checkouts triggers no build or installation. Report launch
failures without retrying a different executable on the search path.

## Building on demand

When developing `eng` or preparing a check without a matching artifact,
build the explicit CLI project from the root with the [selected SDK](../../../../global.json).
The project path must be available even when catalog evaluation fails.
The [repository builder](../../../../repo/docs/05-design/bootstrap.md#reuse-profile)
controls the restore and compilation locations independently of the
final output. For a manual build use the default SDK output settings:
clear path overrides such as `BaseIntermediateOutputPath` first.
`--artifacts-path` alone cannot displace all inherited settings.

Give [`dotnet build`](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-build)
a fresh private directory outside the checkout for `--artifacts-path`
and a new subdirectory for `--output` to isolate this build from stale
intermediates. Require a successful exit and the expected assembly.
Pass the selected assembly path to `dotnet`. Keep build logs separate and stop
on failure. Reuse the output for matching checks before removing it.
The installed tool stays intact.

For example, from the repository root, choose an unused directory in place
of `../eng-build`. The following commands build once and reuse the output.

```sh
mise exec -- dotnet build scopes/eng/src/eng.csproj -c Release -p:RestoreLockedMode=true --artifacts-path ../eng-build --output ../eng-build/app
mise exec -- dotnet ../eng-build/app/eng.dll context scopes/eng/tests/Eng.Tests/Eng.Tests.csproj
mise exec -- dotnet ../eng-build/app/eng.dll verify catalog
```

Use the absolute assembly path when running from another directory.
The context argument stays relative to the caller.

In CI, validate the exact candidate, including a merge revision when
applicable. Use a known matching artifact or build once for the job.
For the direct verification CLI, the repository and model workers are
two consumers in one job, not two build jobs. The same selection
also supervises [pytest execution](pytest.md) for each project,
[Node execution](node.md) for each selected member check and
[.NET execution](dotnet.md) for each test target. Use it once more for
[whole-attempt assessment](assessment.md). Establish one selection
outside their runner-specific environments. Before using it, each
worker must match the entry path and the complete recorded payload.
A failed or missing selection cannot be repaired by rebuilding in a
worker. Continue independent checks. Deliberately different test packages
and builds of the native test project do not provide this selection.

Record the revision under test, launch path and digests of the tool
files used, including the entry assembly, runtime configuration and
dependencies. [Two installations](../../verification/README.md#execution-probe)
can have identical launchers and run different assemblies.
Include changes to the checks themselves in the [independent review](../../../../repo/docs/01-governance/repository-checks.md#reviewing-changes-to-checks).

## Installation

To test [ENG-003](../03-requirements/first-version.md#eng-003) explicitly, use
[`dotnet pack`](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-pack)
with fresh artifacts and a local feed containing only the requested
package. [Install](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-tool-install)
from that source into a fresh `--tool-path` and run its explicit executable.
Repeat in separate directories for a second build at the same version.
Observe the change on a fixed example and confirm the original installation
still runs its own build. This procedure needs no publication or in-place
update. It exercises package delivery separately from repository checks.

For the version in [eng.csproj](../../src/eng.csproj), use a fresh directory
in place of `../eng-install`. On Windows the launcher is `eng.exe`.

```sh
mise exec -- dotnet pack scopes/eng/src/eng.csproj -c Release -p:RestoreLockedMode=true --artifacts-path ../eng-install/build --output ../eng-install/feed
mise exec -- dotnet tool install eng --version 0.1.0 --source ../eng-install/feed --tool-path ../eng-install/tools
mise exec -- ../eng-install/tools/eng verify catalog
```

The [delivery test](../../tests/test_eng_delivery.py) isolates
the installation cache as well. It compares installed libraries with the
package and checks both versions of a validation rule.
