# Project declaration probes

These observations inform [ENG-002](../docs/03-requirements/first-version.md#project-declarations).
They exercise native tools, not the [CLI acceptance cases](../docs/06-acceptance/first-version.md#candidate-evidence).
Start with the [repository tools](../../../README.md#local-checks)
on the path and run each probe in a fresh temporary directory. Use only
the example inputs below. Discovery itself must leave candidate projects
unexecuted.

## Test collection

[Manual skill checks](../../review-docs/tests/README.md) have an owner
without a runnable test file. The root [pytest settings](../../../pyproject.toml)
also select repository verification outside any component's `tests/`.
[pytest search paths](https://docs.pytest.org/en/stable/reference/reference.html#confval-testpaths)
describe where to collect cases.

In a disposable tree, give `Unowned/tests/test_example.py` a module-level
call that creates an empty marker beside the file. Define one test that
fails if invoked. Copy those bytes to
`Orders/tests/fixtures/tests/test_example.py`. Give `Orders/tests/` one
ordinary test and a `conftest.py` setting `collect_ignore = ["fixtures"]`.
Run `pytest --collect-only -q` with each argument separately.

| Argument | Observation with pytest 9.2.0 |
| --- | --- |
| `Orders/tests` | Only the ordinary case. No marker. |
| `Unowned/tests` | One case. Importing the module created its marker. |
| `Orders/tests/fixtures/tests` | The identical fixture was also collected and created its own marker. |

None of the test bodies ran. Collection alone changed the checkout.
The [placement check](../docs/03-requirements/first-version.md#test-locations)
therefore uses static observations.

## MSBuild

Copy the repository's [global.json](../../../global.json). Put a minimal
`Microsoft.NET.Sdk` project targeting `net11.0` at `Orders/src/Orders.csproj`.
Copy it unchanged to `Orders/tests/fixtures/Orders.csproj`. In two other
directories give the same filename the contents `<Project />` and
`<NotAProject/>`. From each directory run the following command.

```sh
dotnet msbuild Orders.csproj -getProperty:MSBuildProjectName
```

With .NET SDK 11.0.101 the first three returned `Orders`. The final file
failed with MSB4068. The [MSBuild root element](https://learn.microsoft.com/en-us/visualstudio/msbuild/project-element-msbuild)
distinguished the invalid document. Name resolution gave no indication
that one file was a test input.

For [read-only inspection](../docs/05-design/first-version.md#reading-the-checkout),
pass an XML reader over each document to `ProjectRootElement.Create`.
Microsoft.Build 18.13.1 retained a missing import as a declaration and
exposed the literal condition on a property group. It rejected
`<Project><NotAProject /></Project>` with MSB4067 and a property with
`xmlns="other"` with MSB4066. Both inputs are well-formed XML. The
[reader tests](../tests/Eng.Tests/ReaderTests.cs) cover both rejections.

In a test project, add an unconditional `EmbeddedResource` item with
`Include="fixtures/Orders.csproj"`. Query
`dotnet msbuild Tests.csproj -getItem:EmbeddedResource,ProjectReference`.
Add a `ProjectReference` with the same `Include` and repeat. SDK 11.0.101
listed the file first as a resource only, then in both item lists.
Evidence that a test consumes data cannot rule out a build dependency.

## Python

Run `uv version --offline --output-format json` in each directory using
uv 0.13.15. The [Python metadata specification](https://packaging.python.org/en/latest/specifications/pyproject-toml/)
distinguishes project metadata and tool settings. The [uv packaging
setting](https://docs.astral.sh/uv/concepts/projects/config/)
controls installation in the environment.

| Input | Result |
| --- | --- |
| A `pyproject.toml` with only `[tool.ruff]` and `line-length = 88` | Exit 2, no `[project]` table. |
| A `[project]` table with name `sample` and version `1.0.0` | Reported `sample` and `1.0.0`. |
| Add `[tool.uv]` with `package = false` | Same name and version. |
| Copy that file to an application with a `main.py` that prints a message | Same name and version. `uv run --offline --no-sync python main.py` printed the message. |

The [root environment](../../../pyproject.toml) also reports a name.
Its [shared use](../../../repo/docs/01-governance/repository-checks.md#repository-scripts)
explains its purpose. The version query alone cannot distinguish that
use from an application run from source.

In a copy of the root configuration and lockfile, run
[`uv workspace metadata`](https://docs.astral.sh/uv/reference/cli/#uv-workspace-metadata)
with `--locked --offline --no-python-downloads --no-build --output-version 1`.
The result lists `repository-automation` as a virtual workspace member.
That observation requires a lockfile. Discovery also covers declarations
without a lockfile.

Copy the root configuration to `Tools/pyproject.toml` in an empty
checkout. Add `sample.py` with a callable `main` and a script entry
`sample = "sample:main"` under `[project.scripts]`. Both version queries
returned `repository-automation` and `0.0.0`. The sample ran from source
and the [schema](../../../repo/verification/catalog/Catalog.pkl) accepted
the registration at `Tools`.

To check whether removing that metadata would preserve the constraints,
copy the root configuration without `[project]` and `tool.uv.package`.
Set `.python-version` to `3.15` and run `uv lock --offline` with the
packages cached. Python 3.15.3 was selected, but the lock defaulted to
`>=3.15`. The [repository lock](../../../uv.lock) retains `==3.15.*`.

## Node.js

With Node.js 26.13.1 and pnpm 12.29.0, create a workspace whose
`pnpm-workspace.yaml` selects `members/*`. Name the root `lab` and the
member in `members/client` `@example/client`. Give both package manifests
version `1.0.0` and `"private": true`. Under `members/client/esm/`, put
`console.log(typeof require)` in `check.js` and only `{"type":"module"}`
in `package.json`.

Running `node check.js` there printed `undefined`. Changing `type` to
`commonjs` produced `function`, consistent with [Node.js module scope](https://nodejs.org/api/packages.html#type).
From the root, [`pnpm list -r --depth -1 --json`](https://pnpm.io/cli/list)
listed the root and client. The nested file affected module loading
without adding a workspace member. The two listed packages shared the
same private flag despite different uses.

## APM

The [workspace test](../../../repo/tests/test_apm.py) installs the local
packages from the [frozen lock](../../../apm.lock.yaml). Each standalone
skill manifest matches its source byte for byte. The hook packages
deploy configuration without additional project manifests.

With APM 1.0.0 in a disposable installation, run
`apm view --file .agents/skills/review-adr/SKILL.md`. Append a line to
that deployed file and repeat. The text changed from a matching digest
to a modified file. Both calls exited 0. The command rejected
`--format json`. [`apm audit --ci --format json`](https://microsoft.github.io/apm/reference/cli/audit/)
reported the modified path and exited 1 after checking the installation.
For [a local query](../docs/02-architecture/ownership.md#where-the-commands-diverge)
that can run without an installation, compare the queried bytes with
the digest at their exact path in the lockfile.

In a disposable workspace with no Git remote, run
`apm audit --ci --format json` after each change.

| Change | Observation |
| --- | --- |
| Append a comment to `.agents/skills/review-adr/apm.yml` | Audit failed with hash drift at that path. |
| Restore the file and copy the two bundle files into a new `copy/` below that deployment | Audit passed. No deployment record covered the new files. |
| Force-add that nested copy to the disposable Git index | Audit still passed. `git ls-files --cached --others --exclude-standard` now included its manifest. |

Lock integrity and [native discovery](../docs/03-requirements/first-version.md#discovery)
answer different questions. The latter must inspect tracked additions
even when their directory normally holds ignored deployments.

For a separate control, start with a fresh frozen install. In the
[deployment record](https://microsoft.github.io/apm/reference/lockfile-spec/)
for `.agents/skills/review-adr/apm.yml`, keep `active_owner` set to
`./scopes/review-adr/src/review-adr`. Change only the list of claims on
that path. Leave the file, its digest and the dependencies' copies of
the hashes unchanged.

| Change to `owners` | Result of `apm audit --ci` |
| --- | --- |
| Prepend `./scopes/review-docs/src/review-docs` to the existing list | The owner check passed but `lockfile-mirror-consistent` failed: the added owner's `deployed_file_hashes` lacked the file. |
| Then remove `./scopes/review-adr/src/review-adr` from that list | APM rejected the record as having invalid owners. |

For a dual-use case, put copies of the two [HYBRID bundles](https://microsoft.github.io/apm/reference/package-types/)
in sibling directories named `review-adr` and `review-docs`. Add
`targets: [agent-skills]` and a local dependency on `../review-docs`
to the first manifest. Create a third sibling consumer targeting
`agent-skills` with a single local dependency on `../review-adr`.
Use a separate Git repository for each directory and a temporary
`APM_HOME`. Run `apm install --no-frozen` first in `review-adr`, then in
the consumer. The first installation deployed `review-docs`. The consumer
received both bundles. Consuming dependencies can coexist with supplying
a project.
