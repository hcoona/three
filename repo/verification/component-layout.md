# Component layout probes

Check [GROUP-004](../docs/06-acceptance/groups.md#group-004)
with the [suggested starting layouts](../docs/02-architecture/repository-layout.md#native-build-and-test-inputs).
Use a temporary `Checkout/` group with a component at `Orders/`, a child
at `Orders/Rules/` and a `tests/` directory at each of the three scopes.
Check both the files entering the product and the cases selected for
each test run.

Run the [SDK, archive and collection checks](../tests/test_component_layout.py) and
the [APM installation test](../../scopes/review-adr/tests/test_install.py) from the
repository root after [setup](../../README.md#local-checks).

```sh
mise exec -- uv run --locked pytest repo/tests/test_component_layout.py scopes/review-adr/tests/test_install.py
```

The commands below describe additional experiments in disposable
workspaces. Use the [ecosystem tools](../docs/02-architecture/adr/0006-select-the-initial-ecosystem-toolchains.md#decision)
for the selected example.

## C# compile inputs

Use the [repository SDK](../../global.json) and plain `Microsoft.NET.Sdk`
projects targeting `net11.0`. Give each project one C# source file. Under `Orders/`, put a
unit test project in `tests/`, a child library in
`Rules/src/` and its tests in the child's `tests/`.
Add a group test outside `Orders/`. Query the application with
`dotnet msbuild <project> -getItem:Compile`.

| Application project and source | Application compile inputs |
| --- | --- |
| `Orders/` | `Orders.cs`, `Unit.cs`, `Rules.cs`, `RulesTest.cs` |
| `Orders/src/` | `Orders.cs` |

Expect the group test to be absent in both cases. The
[SDK include patterns](https://learn.microsoft.com/en-us/dotnet/core/project-sdk/overview#default-includes-and-excludes)
explain which files enter the compile list.

### Shared properties and package versions

The [MSBuild test](../tests/test_component_layout.py) copies [one template](../tests/fixtures/Project.csproj.in)
to six `.csproj` paths in a temporary directory. It evaluates each project
without restoring packages. All inherit nullable checking and central package
management. The library updates one package version and enables XML
documentation. Move both overrides together and inspect the result.

| Override location | Projects receiving both library settings |
| --- | --- |
| `Orders/src/` | Only `Orders.csproj` |
| `Orders/` | The library, its tests and their helper, the child and the child's tests |

[Build properties](https://learn.microsoft.com/en-us/visualstudio/msbuild/customize-by-directory)
and [central package versions](https://learn.microsoft.com/en-us/nuget/consume-packages/central-package-management)
have separate [import chains](../docs/02-architecture/repository-layout.md#msbuild-imports).
The fixture uses `GetPathOfFileAbove` for each enclosing file, then
`Update` for the inherited package. Inspect the actual scope with
`dotnet msbuild <project> -getProperty:GenerateDocumentationFile,ManagePackageVersionsCentrally -getItem:PackageVersion,Compile`.
For a multi-targeted project, repeat with `-p:TargetFramework=<framework>`
for each target.

For an execution check, use MSTest projects for the three suites. Let the
parent test reference both the parent and a helper library under
`Orders/tests/Helper/`. Let the group test reference both products.
With SDK 11.0.101, MSTest.Sdk 4.5.3 and the Microsoft.Testing.Platform
runner selected in the sample's `global.json`, each
`dotnet test --project <suite.csproj>` ran just its own case. The helper
compiled as a dependency.

## Python

Use a [uv workspace](https://docs.astral.sh/uv/concepts/projects/workspaces/)
with members `Orders` and `Orders/Rules`. Give each a `pyproject.toml`
and a module under `src/`. The [archive test](../tests/test_component_layout.py)
uses the [uv build backend](https://docs.astral.sh/uv/concepts/build-backend/)
bundled with the locked CLI. In these temporary manifests only, take
the exact `uv_build` version from [mise.lock](../../mise.lock). An incompatible
requirement forces separate resolution and must fail with `--offline --no-cache`.

Give the parent and child different module contents. Check that the
wheel and source distribution contain the parent's bytes at the
expected path and omit tests, private notes and the child. Substituting
the child's bytes under the correct name must fail. Repeat the archive
inspection when using a different backend.

For the suite experiment, put pytest 9 in the workspace's development
group. Use [importlib mode](https://docs.pytest.org/en/stable/explanation/goodpractices.html)
and give each test root one
`test_local.py` with a distinct case. From the locked workspace root
run each command separately.

```sh
uv run --locked --all-packages python -m pytest Orders/tests
uv run --locked --all-packages python -m pytest Orders/Rules/tests
uv run --locked --all-packages python -m pytest tests
```

With uv 0.13.15 and pytest 9.2.0 each command ran one case.
In a clean environment, selecting only
`--package orders` omitted the workspace's pytest dependency. Passing
`Orders` to pytest collected both parent and child cases.

The [nested suite check](../tests/test_component_layout.py) moves the independent
`Rules` component from `Orders/Rules/` to `Orders/tests/Rules/`. The same
explicit selection of `Orders/tests/` now collects both cases, even with
distinct package manifests. Keep independent components outside the
[owner's local test tree](../docs/03-requirements/groups.md#group-004).

The [collection test](../tests/test_component_layout.py) removes the parent's
`tests/`. With only `testpaths` configured, pytest warned and searched
recursively, collecting the child's case. An explicit missing path
failed without collecting that case. When there is no local suite,
report its absence and skip the invocation.

### Workspace dependencies

Two projects can share an owner without nesting their Python manifests.
For example, register `Parser/library/pyproject.toml` as the primary
project and `Parser/demo/pyproject.toml` as an additional project. Set
both as members of the root uv workspace. Keep tests in `Parser/tests/`.
Check the lock from the repository root **and** the consumer, and inspect
the library archives for sample files.

In the [offline probe](../tests/test_component_layout.py) the demo
depends on the library with `workspace = true`. With uv 0.13.15, moving
the library manifest to `Parser/` and adjusting workspace membership
hides the outer workspace from the demo. Locking fails even though both
paths are registered. The [archive check](#python) alone cannot detect
this: its two projects have no dependency on each other.

### Git-derived metadata

A workspace lock check can reuse metadata without exercising the build
backend. For a Git-derived version, run the actual version command from
the package directory and inspect the generated wheel against a known
commit. A fresh repository fixture can test the recipe, but does not
verify the caller's checkout or release history.

Some tools use an embedded Git reader. For example, [NBGV 3.11.202-beta
failed with relative worktrees](https://github.com/hcoona/three/issues/2548)
even though Git itself could read the same commit. If this happens, keep
the shared repository configuration intact. Retry in a standalone clone
with the intended history and committed version inputs. Check any resulting
lockfile with the original workspace's locked command. Report which
checkout each observation covers.

## TypeScript and JavaScript

In a pnpm workspace with the same two members, give each package a
`src/index.ts` and each scope a `tests/local.test.ts`. Add `Orders/docs/note.md`.
Use ESM packages with TypeScript's `NodeNext` module setting. Install
TypeScript, Node types and Vitest as workspace development dependencies.
Run the following commands from `Orders/`.

```sh
pnpm exec vitest run --dir tests
pnpm exec tsc -p tsconfig.json
pnpm exec tsc -p tsconfig.build.json
pnpm pack --pack-destination ../archives
```

With Node 26.15.0, pnpm 12.29.0, Vitest 5.1.2 and TypeScript 7.0.2,
the following pairs distinguish a scoped check from a misleading result.

| Check | Configuration and expected result | Control |
| --- | --- | --- |
| Suite | [`--dir tests`](https://vitest.dev/config/dir) selects one case from each scope when run there. | Omit the option in `Orders/` and the child case runs too. |
| Type checking | Set `noEmit` and [include](https://www.typescriptlang.org/tsconfig/include.html) both `src` and `tests`. Assign a string to a number in a test. Expect TS2322. | The production build below succeeds even with that mistake. |
| Build | Extend the check configuration, include only `src`, set `noEmit` to false, `rootDir` to `src` and `outDir` to `dist`. Start with a clean output directory. | Inspect the output. Only `dist/index.js` should appear. |
| Package | Export `./dist/index.js` and set `"files": ["dist"]`. The [tarball](https://pnpm.io/cli/pack) contains the manifest and built module. | Remove `files` without any ignore rules. Tests, documentation and the nested package enter the archive. |

For a JavaScript package shipping source, repeat with `.js` files,
`./src/index.js` as the export and `"files": ["src"]`. Skip the build.
The tarball held only the manifest and source module. With `allowJs`
and `checkJs`, a string assigned to a JSDoc `number` in the test
produced TS2322.

## APM local dependency

Use temporary copies of the [package](../../scopes/review-adr/src/review-adr/)
and [tests](../../scopes/review-adr/tests/). In one copy keep the current layout.
In the other, move the package's `apm.yml` and `SKILL.md` to the component
root. Give each copy a fresh [local consumer](../docs/02-architecture/apm-packages.md#second-workspace)
pointing to the package directory.

Run `apm install --no-frozen` and then `apm install --frozen`. Both
should pass. Append a comment to one file and retry the frozen install.
Restore the file before the next case. The lock should stay unchanged.

| Package directory | Consumer receives `tests/test_install.py` | Edit the test | Edit the authored `SKILL.md` |
| --- | --- | --- | --- |
| Component root | Yes | Snapshot mismatch | Snapshot mismatch |
| `src/review-adr/` | No | Pass | Snapshot mismatch |

The [consumer test](../../scopes/review-adr/tests/test_install.py) covers the
`src/review-adr/` case.
