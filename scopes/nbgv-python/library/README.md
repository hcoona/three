# nbgv-python Package Overview

## Overview

- `nbgv-python` wraps the Nerdbank.GitVersioning CLI so Python projects can reuse the same versioning semantics.
- The package discovers the CLI via `NBGV_PYTHON_COMMAND`, a direct `nbgv` executable, or `dotnet tool run nbgv` as a fallback.
- A Hatch version source plugin is provided, allowing projects to declare `dynamic = ["version"]` and resolve their version at build time.

## Installation

Moving from 2.x? See the
[3.0 migration guide](https://github.com/hcoona/three/blob/main/src/public/lib/nbgv-python/docs/migration-3.md).

- Install from PyPI for programmatic use or CLI forwarding:

    ```bash
    pip install nbgv-python
    ```

    Or with `uv`:

    ```bash
    uv add --dev nbgv-python
    # or install the CLI wrapper globally:
    uv tool install nbgv-python
    ```

- For Hatch-managed projects, declare `nbgv-python` in `[build-system].requires` alongside `hatchling` (see [Hatch Integration](#hatch-integration)).
- Ensure the `nbgv` CLI is available either as a global .NET tool (`dotnet tool install -g nbgv`) or via a local `.config/dotnet-tools.json` manifest.
- Optionally set `NBGV_PYTHON_COMMAND` when the executable lives outside of `PATH` or requires custom arguments.

## Hatch Integration

Add the plugin to your project configuration:

```toml
[build-system]
requires = ["hatchling", "nbgv-python"]
build-backend = "hatchling.build"

[project]
dynamic = ["version"]

[tool.hatch.version]
source = "nbgv"

[tool.hatch.version.nbgv]
version-field = "SemVer2"
```

During version resolution Hatch invokes `nbgv get-version --format json --project <absolute-project-path>` and uses the selected field for the package version. The subprocess runs in the target project directory. Relative Hatch commands resolve from the Hatch project root.
Additional configuration keys include:

- `command` (override CLI invocation)
- `working-directory` (project path passed to `--project`; relative paths resolve against the Hatch project root, and absolute paths are accepted)
- `epoch` _(default: unset)_ – when provided, this non-negative integer is prepended to the normalized version to emit a PEP 440 epoch (for example `2!1.2.3`). Omit the key in TOML to skip the epoch; the Python configuration parser also accepts `None`. TOML has no `null` value.

For `SemVer2`, `NpmPackageVersion` and their aliases, the plugin accepts a final version, a single numbered phase (`alpha.N`, `beta.N`, `rc.N`) or `dev.N`. For example, `1.2.3-beta.1` becomes `1.2.3b1`. The strict mapping rejects ambiguous labels, numeric-only prereleases and extra prerelease components.

If an existing project uses `preview.N`, configure it as the sole label for the beta stage.

```toml
[tool.hatch.version.nbgv.prerelease]
beta = "preview"
```

The resolved `alpha`, `beta` and `rc` source labels must use lowercase ASCII letters in ascending order. Each setting replaces its previous label. With `allow-implicit-zero = true`, a bare configured label takes number zero and its explicit `.0` form is rejected. If a previously published `preview.N` mapped to `rcN`, compare the new version with the index before publishing. A higher release core or release candidate number may be necessary.

For SemVer2-family fields, the default `channel = "local"` preserves the version commit and explicit metadata in a local segment. Non-public builds of those fields sort below their public counterpart, for example `1.2.3b1.dev0+g012abcd` below `1.2.3b1`. A non-public `dev.N` recipe must migrate to a numbered phase such as `alpha.{height}`. Choose `channel = "public-index"` under `[tool.hatch.version.nbgv]` to require a public NBGV build without explicit or local metadata. Both settings operate on the same checked-in version recipe.

The package selector defaults to `SemVer2`. `NpmPackageVersion` must match
`SemVer2` exactly. `NuGetPackageVersion` must also match exactly and use
NuGet SemVer 2 with Build precision. For public final releases without build
metadata, `SimpleVersion` can select the same three-component core and
`Version` can select a four-part fixed or Revision-height version. The
supported names accept case variants and snake_case or hyphenated aliases.
Use `SemVer2` for projects that need prerelease mapping or both public and
non-public builds. Other producer fields remain available through the raw API
and templates. See the [selector and migration table](https://github.com/hcoona/three/blob/main/src/public/lib/nbgv-python/docs/design/version-3.md#selecting-a-package-version).

For programmatic use, `normalize_version_field(value, field="SemVer2")` applies
the default strict vocabulary without build context. Use
`normalize_version_field(value, field="pep440")` for a Python version string.
For full NBGV payloads use the Hatch source. Other helper dispatch names raise
`NbgvVersionNormalizationError`.

### Template Fields

- Extend the available template variables via the optional `template-fields` table. Supported options and defaults are:
    - `version-tuple.mode` _(default: `"nbgv"`)_ – choose how to build the tuple. Use `"nbgv"` (default) to assemble components from the Nerdbank.GitVersioning JSON payload, or `"pep440"` to parse the normalized version string.
    - `version-tuple.fields` _(default: `["VersionMajor", "VersionMinor", "BuildNumber", "PrereleaseVersionNoLeadingHyphen"]`)_ – when `mode = "nbgv"`, this ordered list determines which NBGV variables populate the tuple. Empty strings and `null` values are skipped at the top level. JSON values keep their types, so a commit string such as `"0481029"` remains a string.
    - `version-tuple.normalized-prerelease` _(default: `false`)_ – when `mode = "nbgv"`, convert the `PrereleaseVersionNoLeadingHyphen` entry from the source using the configured prerelease vocabulary (for example `beta.1` → `b1` or `dev.2` → `dev2`). Unsupported or compound forms fail when normalization is enabled.
    - `version-tuple.epoch` _(default: unset)_ – only applies when `mode = "pep440"`. Omit it to emit the epoch only when the source string already includes a non-zero epoch (e.g., `2!1.0.0`), set `true` to force inclusion, or `false` to suppress it. The parser represents the unset value as `None`.
    - `version-tuple.double-quote` _(default: `true`)_ – controls whether string parts in the tuple use double quotes (`""`) or single quotes (`''`).

    ```toml
    [tool.hatch.version.nbgv.template-fields.version-tuple]
    fields = [
      "VersionMajor",
      "VersionMinor",
      "BuildNumber",
      "PrereleaseVersionNoLeadingHyphen",
    ]
    double-quote = false
    ```

    ```toml
    [tool.hatch.version.nbgv.template-fields.version-tuple]
    mode = "pep440"
    epoch = true
    ```

    ```toml
    [tool.hatch.version.nbgv.template-fields.version-tuple]
    normalized-prerelease = true
    ```

    ```toml
    [tool.hatch.version.nbgv]
    epoch = 2
    ```

- The generated mapping includes `version`, `normalized_version`, `version_tuple`, and every key exposed by `nbgv get-version`.
    - `version` relays the raw value selected by `version-field` (defaults to `SemVer2`). Use this if you need the exact string returned by NBGV (e.g. `1.2.3-beta.1`). Use `{Version}` for the original .NET value.
    - `normalized_version` contains the canonical PEP 440 result returned to Hatch so `1.2.3-beta.1` becomes `1.2.3b1`. Use this for Python `__version__` strings.
    - `version_tuple` expands into a Python tuple using either the selected NBGV variables (`mode = "nbgv"`, respecting `normalized-prerelease` when enabled) or the parsed PEP 440 segments (`mode = "pep440"`).

For the standalone `build_template_fields()` API, pass original producer keys
as `version_info`, for example `get_version().raw`. The helper derives aliases
and checks for conflicting spellings before binding the synthetic template fields.

### Writing Version Files

Use Hatchling 1.33.0 or later and add a global build hook alongside the
dynamic version source.

```toml
[tool.hatch.build.hooks.nbgv]
file = "src/pkg/_version.py"
template = "__version__ = '{normalized_version}'"
```

Use a dedicated project-relative path. `template` and `encoding` are optional.
The default encoding is UTF-8. Python files default to the canonical version,
and text or extension-less files use the selected raw value. Other suffixes
require a template.

Version and metadata queries leave the project files untouched. Builds refresh
and include the file. Wheels rebuilt from a trusted sdist use its existing
file and `PKG-INFO` without NBGV. For editable installs expose the source file
through the package layout and remove any force-include entries that copy it.
Reinstall after a version change to refresh installed metadata.

When upgrading from 2.x, move the old `[tool.hatch.version.nbgv.write]` settings
to the new table and remove duplicate inclusion rules. Run a build or an
editable installation to generate the file.

## Python API

Retrieve version metadata directly from Python code:

```python
from nbgv_python import get_version

version = get_version()
print(version["semver2"])  # -> 1.2.3+gabcdef
```

Forward arbitrary commands to the CLI:

```python
from nbgv_python import forward

forward(["cloud", "--ci"])
```

The runner binds the executable before setting the child directory. Explicit API
and environment paths resolve from the caller. `get_version(project_dir)` runs
in the target directory and sends its absolute path as `--project`. That
directory determines the .NET SDK and tool manifest when using `dotnet tool run`.
Use a trusted target with the intended SDK and restored tool or specify an
absolute standalone executable. Use `forward` with an explicit `--project`
argument to keep the caller's local tool when querying an external repository.

Missing launchers raise `NbgvNotFoundError`, invalid directories raise
`NbgvDirectoryError` and launch failures raise `NbgvLaunchError`. A child
exit failure raises `NbgvCommandError` with captured streams for version
queries. Invalid JSON and non-object payloads raise `NbgvJsonError`.

## Command-Line Usage

The console script `nbgv-python` proxies all arguments to the real CLI:

```bash
nbgv-python get-version --format json
```

The console script inherits the caller directory and forwards the child exit status. It reports invalid overrides with status 2, missing launchers with 127, and other launch failures with 126.

## Project Records

- [Architecture overview](https://github.com/hcoona/three/blob/main/src/public/lib/nbgv-python/docs/architecture/overview.md): CLI delegation, component boundaries, and unresolved differences from the original design.
- [Hatch integration design](https://github.com/hcoona/three/blob/main/src/public/lib/nbgv-python/docs/architecture/hatch-integration.md): configuration rationale, error handling, and the existing validation basis.
- [Changelog](https://github.com/hcoona/three/blob/main/src/public/lib/nbgv-python/CHANGELOG.md): package history and compatibility changes.
- [Separate Hatch sample](https://github.com/hcoona/three/blob/main/src/sample/nbgv-hatch-demo/README.md): sample-specific configuration and limitations.
