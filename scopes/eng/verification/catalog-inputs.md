# Catalog input probes

These are observations from an isolated .NET 11 console prototype on
WSL with SDK 11.0.101, runtime 11.0.1 and Pkl 0.33.1. They inform
[catalog evaluation](../docs/04-contracts/catalog-evaluation.md) and
[file observations](../docs/04-contracts/project-inspection.md), not the
outcome of [CLI acceptance](../docs/06-acceptance/first-version.md#catalog-evaluation).

## Reader behavior

Start a child process for the [typed export](../../../repo/verification/catalog/README.md#typed-export)
using the arguments in [hk.pkl](../../../hk.pkl). Set its working directory
to the sample checkout, including a space in the path. Capture stdout
and stderr separately and wait for completion.

The original prototype used positional records for the catalog, group
and component. For a replay with the current schema, also include the
required `jointContracts` map and a joint contract record with
`participants` and `projects` lists. A strict reader for only two maps
would reject even the unmodified sample.
Map paths and contracts with string-keyed dictionaries and paths in lists
with `List<string>`. Use non-nullable constructor parameters. Compare
two `System.Text.Json` configurations on the same inputs.

- Baseline uses camel-case property names and otherwise default settings.
- Strict adds `AllowDuplicateProperties = false`,
  `RespectNullableAnnotations = true`,
  [`RespectRequiredConstructorParameters = true`](https://learn.microsoft.com/en-us/dotnet/standard/serialization/system-text-json/required-properties)
  and [`UnmappedMemberHandling = Disallow`](https://learn.microsoft.com/en-us/dotnet/standard/serialization/system-text-json/missing-members).

For each checkout variation, start from the [sample](../../../repo/verification/catalog/example.pkl)
installed as `repo/repoCatalog.pkl` with its schema path adjusted. To isolate decoding behavior,
hold the prototype reader fixed while changing one input.

| Checkout variation | Baseline | Strict |
| --- | --- | --- |
| Sample at the time of the prototype | One standalone component and one group | Same |
| Add a string property with a default to the component class | Ignored the new field | Rejected |

For the current sample, expect both readers with the updated records
to retain the additional joint contract. Compare with the [typed
export test](../../../repo/tests/test_catalog.py).

For a second control, vary a JSON document containing one component
with `package.json` as its primary project, empty lists and empty maps.

| Document variation | Baseline | Strict |
| --- | --- | --- |
| Empty catalog | Decoded | Decoded |
| Duplicate root property, component key or primary project property | Decoded | Rejected |
| Rename `primaryProject` or replace the groups map with null | Decoded | Rejected |
| Null root, null component value or null additional path | Returned null or retained null data | Same |
| Unknown contract kind or `../package.json` | Decoded | Decoded |
| Truncated JSON or two consecutive documents | Rejected | Rejected |

After decoding, check collection elements and allowed values explicitly. The observations
do not establish a particular C# representation for the shipped tool.

## File observations

In a disposable directory as an unprivileged user, compare
[`File.Exists`](https://learn.microsoft.com/en-us/dotnet/api/system.io.file.exists)
with `File.OpenRead` followed by `JsonDocument.Parse`. Start each case
with a file containing `{"name":"local"}`. Restore permissions before
removing the temporary directory.

| Variation | Exists | Open and parse |
| --- | --- | --- |
| Unchanged | True | Succeeded |
| File absent | False | `FileNotFoundException` |
| Enclosing directory has mode 000 | False | `UnauthorizedAccessException` |
| File has mode 000 | True | `UnauthorizedAccessException` |
| File contains only `{` | True | `JsonReaderException` |

An existence flag loses the distinction between a missing file and
inaccessible storage. Test the [observable command outcomes](../docs/06-acceptance/first-version.md#local-answer-and-checkout-verdict)
on each supported host independently of its exact exception types.

## File format parsers

To exercise the [project split](../docs/05-design/first-version.md#projects-and-dependencies),
use an isolated copy of the tool and its MSTest project.
Restore the test project with `--locked-mode` using the committed
[application](../src/packages.lock.json) and [test](../tests/Eng.Tests/packages.lock.json) locks.
Changing only the Tomlyn reference from `2.*` to `1.*` failed with
NU1004 for both projects. Restore the reference before building.

| Input | Observation |
| --- | --- |
| [Script environment](../../../pyproject.toml) | Tomlyn's `SyntaxParser.ParseStrict(text, validate: true)` followed by `TomlSerializer.Deserialize<TomlTable>(text)` returned the project name `repository-automation`. |
| A `[project]` table with two `name` keys | Deserializing directly to `TomlTable` accepted the last value even with `DuplicateKeyHandling.Error`. A nested dictionary rejected the input. Strict validation rejected it before materialization. See [Tomlyn #149](https://github.com/xoofx/Tomlyn/issues/149). |
| A second `[project]` header with a different key | Strict validation rejected the repeated table. |
| Two top-level `name` values in a YAML mapping | Loading a `YamlStream` rejected the duplicate. |
| [Deployment records](../../../apm.lock.yaml) after frozen installation | The original probe matched the four skill files. [Deployment tests](../tests/test_eng_cli.py) now check those files and the Copilot hook. Directory records have no digest. |

Repeat the [MSBuild controls](native-discovery.md#msbuild) with a
direct build and a local package installation. The [delivery test](../tests/test_eng_delivery.py)
compares each library at its full path inside the package with its
installed bytes. Platform-specific libraries can share a filename.

## Process completion

Use a child process with redirected streams. Join the output and error
reads with `WaitForExitAsync`. In the same MSTest probe, use explicit
signals to control two [evaluation cases](../docs/06-acceptance/first-version.md#catalog-evaluation).

- Write a valid empty catalog to stdout, then a 256 KiB line with an end
  marker to stderr. Wait for a line on stdin. The parent read the marker
  while the combined task was still pending. After the parent released
  the child, the document parsed and the child returned exit 23.
- Write an empty catalog followed by a second JSON object and exit zero.
  For this small input, hold the stdout reader until the exit is observed.
  The combined task remained pending. After releasing the reader, parsing
  the complete bytes as one document failed.

These observations test the process and parser primitives. The
[CLI tests](../tests/README.md) control completion order at the stream
boundary and check [output and exit](../docs/06-acceptance/first-version.md#command-results)
in separate process tests.
