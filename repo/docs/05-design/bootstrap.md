# Checkout bootstrap

[PLATFORM-002](../03-requirements/engineering-platform.md#platform-002) is
a [host operation](../02-architecture/engineering-platform.md#bootstrap).
The test drivers run whole suites. The file checks interpret declarations.
Neither operation can start the CLI for a local query. The caller without
a known match should not have to install a tool or attempt a check to
find the project that can diagnose a broken catalog.

## Refinement

[Acquire](../../specs/Bootstrap.tla) applies the component's
[SelectBuild](../../../scopes/eng/specs/CheckoutExecution.tla) to one
stable request. `saved` is the set of published input identities, not
Git revisions, installations, cached answers or successful checks.

- Resolve the invocation directory and require its Git root to match
  the launcher. Computing the input key, inspecting a hit and writing a
  private build leave the published set unchanged. A key represents the
  effective tool inputs. An unsupported recipe uses a private build.
- An intact hit or a successful complete build authorizes one launch.
  Publication of a new immutable record by directory rename is the
  commit visible to later callers. Discard private work on error. A
  failed build, missing file or broken receipt cannot authorize launch.
  No in-place repair or last-known-good pointer is involved.
- For concurrent misses duplication is allowed. Only one complete entry
  can win. A loser must validate the winner before use or fail. This is
  not a lock on the checkout. A stable checkout, trusted local storage,
  stable toolchain and terminating host processes are assumptions.
- `run` names the executable authorized to start, not a successful exit.
  Use its absolute path and the caller's arguments and directory. A
  failure to start is terminal. Once started, the [command protocol](../../../scopes/eng/docs/02-architecture/command-protocol.md)
  determines the result. A later catalog or launch failure cannot undo a
  complete publication.

[BootstrapOracle](../../verification/BootstrapOracle.tla) explores repeated
requests for two reusable identities and one private build. It assumes
correct input evidence and atomic publication. It does not prove that a
fingerprint covers arbitrary build logic, that a child will terminate or
that the operating system implements atomic rename. Exercise those
boundaries in [process tests](../../tests/test_bootstrap.py).

## Reuse profile

Use a narrow positive boundary, not a second MSBuild interpreter.
This optimization covers the reviewed SDK project and package lock,
with editable C# sources. A new project recipe, package graph or
non-SDK import can introduce arbitrary targets. Do not generalize the
old key to those builds. Build them once per invocation without caching
until their inputs have been reviewed. In particular, do not derive
a list of dependencies from a Git path prefix or `MSBuildAllProjects`.

Load the launcher's source before observing a reusable identity.
The [task](../../../mise.toml) disables bytecode writes and directs the
cache prefix at a regular file in the task directory, so no cached
module can be read there. Disabling writes alone still permits reads.
For direct CPython delimiter calls, [package initialization](../../scripts/__init__.py)
sets a non-directory prefix before loading the [entry module](../../scripts/__main__.py)
or build recipe. Refuse reuse and publication without that initialization.
Include the package initializer, entry and recipe bytes in the key. This excludes records from the previous
import policy without modifying a user's cache.

In [bootstrap.py](../../scripts/bootstrap.py):

1. `input_key` limits reuse to `RECIPE`: SHA-256 of the project and
   lock bytes with CRLF normalized to LF. These values gate caching,
   not dependency resolution. A change requires reviewing the native
   inputs and running the [failure cases](../06-acceptance/engineering-platform.md#platform-002)
   before updating the digests. Unknown recipes still build.
2. Ask MSBuild for evaluated compiler files, configuration and
   [imports](https://github.com/dotnet/msbuild/blob/main/documentation/Built-in-Properties.md#synthesized-import-items)
   **without restore or targets**. Extra imports outside the SDK,
   embedded resources, response files or a redirect of compiler, restore
   or runtime inputs take the private path. A stable property can name
   a changing file. In particular check `CompilerResponseFile`,
   `UserRuntimeConfig`, `AppHostSourcePath` and `NuGetLockFilePath`;
   NuGet can also select
   `packages.eng.lock.json` even with an empty lock property. Require the
   reviewed auxiliary file set and SDK-default assets path. Include
   ignored sources, SDK identity, import bytes, analyzer configuration,
   runtime template and launcher recipe. On every lookup ask NuGet for
   the ordered configuration paths at the absolute project directory,
   including applicable user and machine files. Hash their paths and
   contents, not a hand-maintained set of names. Include the absolute
   package store NuGet resolves from the project directory: equal relative
   settings in linked worktrees can select different sibling directories.
   Constrain reuse to a single store. Compare discovery with
   the locked restore in the [native test](../../tests/test_bootstrap.py).
   Use logical paths inside the checkout. Hash the
   [build environment](#direct-build-environment) except launcher
   path details. Do not persist its values. Changes can cause extra misses.
3. `build` invokes the explicit Build target. Both evaluation and
   construction give the SDK launcher-owned paths for restore, generated
   files, compilation and final output. Never use an inherited intermediate
   directory, even for a non-reusable or CI build. Reject unsupported
   per-file overrides such as `ProjectDepsFilePath` rather than writing
   outside the selected directory. A new output directory
   can otherwise receive an old assembly from an incremental build.
   Queries alone can exit zero without producing an assembly. Direct
   builds exclude Git revision stamping and source control queries.
   Packaging is unchanged. Require the assembly, runtime and dependency
   manifests and compare resolved runtime copies with their sources.
   Retain the resolved apphost template with external input evidence.
4. `acquire` publishes the output and a receipt together. `seal` binds
   the input key, resolved external SDK and package file digests and
   every relative output path and digest. Recompute on each hit, even
   after losing a publication race. Reject nonregular receipts before
   opening them. `launch` runs only the fixed
   assembly path in that selection. A registration edit changes the
   reader's data, not the executable.

## Direct build environment

MSBuild can import an environment variable as a property. A list of
forbidden names is not a closed set of inputs: the next SDK setting
can redirect a file, including an output. Both the job and local builder
use the same explicit build environment. This is not a general wrapper
for a caller's customized `dotnet build`.

- Keep platform, SDK, locale, package and transport settings needed
  to run the tools. Only pass supported build settings, defined in
  [bootstrap.py](../../scripts/bootstrap.py). Preserve their effective
  values for a fresh build too. A build depending on a new ambient
  switch must declare it here and test it before relying on it.
- File-valued input overrides such as a runtime identifier graph
  require a private build. Include the default graph bytes in the
  ordinary key. Force the reference assembly into private storage.
  A clean directory is insufficient when a persistent build server
  can retain the previous graph. Use isolated SDK processes.
- This projection does not apply to the final CLI process, installed
  tools, package builds or native test projects. Do not filter the
  caller's environment for Git or Pkl when the selected CLI runs.

This is not a shared build service. Trust the user, SDK, NuGet store
and checkout as for a direct build. A custom build must respect the
SDK's global output properties. The launcher cannot sandbox arbitrary
targets, compiler plugins or nonstandard SDKs. Do not accept executable paths from
a cache record or use it as validation evidence for a CI attempt.
