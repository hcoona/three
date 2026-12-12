# Migrate from nbgv-python 2.x to 3.0

Upgrade the dependency and the consumer configuration in one change. If you
need time to migrate a build, keep its `nbgv-python` requirement below 3.
The commands below assume a clean Git checkout and a restored NBGV tool.

## Update Hatch configuration

For 3.0 final, use this build configuration. To test the candidate, use
`nbgv-python==3.0.0rc1` in place of the final requirement. In a clean
virtual environment, install Hatchling and the candidate wheel, then build
from the consumer directory with that environment's backend:

```sh
python -m pip install "hatchling>=1.33.0" /path/to/nbgv_python-3.0.0rc1-py3-none-any.whl
python -m pip wheel --no-build-isolation --no-deps .
```

```toml
[build-system]
requires = ["hatchling>=1.33.0", "nbgv-python>=3,<4"]
build-backend = "hatchling.build"

[project]
name = "example"
dynamic = ["version"]

[tool.hatch.version]
source = "nbgv"

[tool.hatch.version.nbgv]
version-field = "SemVer2"
```

If the project generated a version file through
`[tool.hatch.version.nbgv.write]`, move its `file`, `template` and `encoding`
settings to the global build hook. Remove the old table and any matching
static artifact or force-include entry.

```toml
[tool.hatch.build.hooks.nbgv]
file = "src/example/_version.py"
template = '__version__ = "{normalized_version}"'
```

Build a wheel or install the project editable to generate the file. A version
or metadata query leaves the source tree alone. Configure the editable layout
to expose the source file and reinstall after a version change to refresh
installed metadata. Use a trusted sdist when building without Git or NBGV.
The sdist carries the generated file and canonical version.

## Check version recipes and ordering

- Use one numbered phase such as `1.2.3-beta.{height}`. The default maps
  `alpha.N`, `beta.N` and `rc.N` to `aN`, `bN` and `rcN`. It rejects
  unknown or compound labels and numeric-only prereleases. If 2.x accepted
  labels such as `ci`, choose a numbered phase or an explicit supported
  replacement. Replace a phase label with a single lower-case ASCII word
  and keep the configured labels in ascending order.
- If your existing recipe uses `preview.N` as beta, set
  `beta = "preview"` under `[tool.hatch.version.nbgv.prerelease]`.
  Use `allow-implicit-zero = true` in that table only to support bare
  labels. With that setting the bare label consumes zero and explicit
  `.0` is rejected.
- For local builds, a non-public version sorts below its public
  counterpart. For example, `1.2.3b7.dev0+g012abcd` sorts below
  `1.2.3b7`. Replace a `dev.{height}` recipe that needs non-public
  builds with a numbered phase, such as `alpha.{height}`. Use
  `channel = "public-index"` only for checkouts that NBGV identifies
  as public and whose version carries no build metadata.
- Check the proposed public version against your latest published version
  in PEP 440 order, particularly if the 2.x mapping produced a post-release
  or a later prerelease phase. If the new mapping sorts earlier, choose a
  higher release core or a later admissible phase and number.
- Use the default `SemVer2` field for prereleases and mixed public/local
  builds. If you selected a different field, check the
  [supported selectors](design/version-3.md#selecting-a-package-version)
  and their constraints. A missing or incompatible selection now fails.
  Keep producer-specific fields in templates or read them through the raw
  Python API.

## Check templates and command paths

- Use `{normalized_version}` to match wheel metadata, `{version}` for
  the exact selected producer value and `{Version}` for the .NET value.
  Update consumers of generated tuples to handle original JSON types. For
  example, a commit string such as `"0481029"` stays a string. Convert a
  numeric-looking string explicitly if your consumer needs an integer.
  Tuple prerelease normalization uses the configured phase vocabulary.
- Use `normalize_version_field(value, field="pep440")` for an already
  Python-shaped version string. Use the Hatch version source to apply
  channel and source-fact validation to a complete NBGV result.
- Typed `get_version(project_dir)` runs in the target directory. With
  `dotnet tool run nbgv`, restore the intended SDK/tool manifest for that
  directory. A relative Hatch `command` resolves from the Hatch project
  root. A path in the environment override or direct Python API resolves
  from the caller. If the caller needs to select its own tool manifest
  when querying another checkout, forward the CLI with an explicit
  `--project` argument.

Build and install from a fresh checkout after the migration. Compare the
public and local versions your project uses, and compare generated values
and installed metadata if you use the build hook.
