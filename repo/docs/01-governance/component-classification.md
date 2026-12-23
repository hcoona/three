# Component classification

Use the [scope model](../02-architecture/engineering-scopes.md)
and [catalog](../../repoCatalog.pkl) to distinguish ownership from participation.

| Term | Question | Example |
| --- | --- | --- |
| Repository | Which rules and checks apply to the checkout as a whole? | The repository sets the CI evidence requirements. |
| Group | Which components belong together? | `Checkout` has `Orders` and `Billing` as members. |
| [Joint contract](../03-requirements/joint-contracts.md#joint-001) | Who promises a specific interaction without owning its participants? | `Settlement` references `Orders` and `Billing`. Neither becomes its member. |
| Component | Who makes an independent support commitment? | `Orders` owns order validation and the tests for that guarantee. |
| Project | What does an ecosystem build, package or test? | `Orders.csproj`, `Orders.Rules.csproj` and `Orders.UnitTests.csproj` are three projects owned by `Orders`. |

A component can stand alone or belong to one group. Every project has
[one owner](../02-architecture/repository-layout.md#registration). A group
can own its shared test projects directly.

Check what the file declares. The root [apm.yml](../../../apm.yml) consumes
skills and [pyproject.toml](../../../pyproject.toml) configures the shared
script environment. Neither declares a project here. Each [skill manifest](../02-architecture/apm-packages.md#source-and-consumer)
defines an installable bundle. A name or publishing flag alone cannot
distinguish these cases.

## Component identity

Each component has one repository-wide Component ID connecting its
requirements, source and tests. Derive it from the ecosystem name of
its `primaryProject`. Other projects keep their own names without
introducing Component IDs. Locate a project by its [owner and Project Path](traceability.md#identifiers-and-references)
at the revision under review.

| Ecosystem | Source of the Component ID | Example |
| --- | --- | --- |
| C# / .NET | [`MSBuildProjectName`](https://learn.microsoft.com/en-us/visualstudio/msbuild/msbuild-reserved-and-well-known-properties) of the primary project, derived from the project filename without its extension | `Clock.Core.csproj` → `Clock.Core` |
| Python | [`[project].name`](https://packaging.python.org/en/latest/specifications/pyproject-toml/) in `pyproject.toml`, using the [normalized distribution name](https://packaging.python.org/en/latest/specifications/name-normalization/) | `Clock_Parser` → `clock-parser` |
| Node.js | [`name`](https://docs.npmjs.com/cli/v11/configuring-npm/package-json/#name) in `package.json`, including the scope | `@example/clock` |
| Ruby gem | Literal name in the [supported gemspec constructor](../../../scopes/eng/docs/04-contracts/project-inspection.md#ruby-gems); confirm with RubyGems in the native run | `Clock-Tools` |
| Microsoft APM | Top-level [`name`](https://microsoft.github.io/apm/specs/openapm-v01/) in the authored package's `apm.yml` | `contract-review` |

### Reviewing an identity

1. Read the [primary project](../02-architecture/repository-layout.md#registration).
   Require a native name even for unpublished Node.js projects.
2. Resolve the ID using the ecosystem's rules. Check uniqueness across the
   whole repository. Python's `Clock_Parser` and `clock.parser` both resolve
   to `clock-parser`. Check case-insensitive root and identity collisions.
3. When the primary project changes name, update [references](traceability.md#identifiers-and-references)
   and its registration if the path changed. A move alone preserves the
   Component ID. A directory can have a different name from the primary project.

## Audience

Each supported use can have its own audience.

- **Public** means a support commitment to consumers outside this
  repository. Document entry points and compatibility guarantees.
- **Private** means a commitment to the repository or its internal
  workflows. An internal tool can have installable artifacts.

## Delivery contract

| Kind | How consumers use it | What to verify |
| --- | --- | --- |
| `app` | Install and run a CLI or deploy a service. | Installation, execution and applicable upgrade or deployment paths. |
| `lib` | Depend on and integrate a supported API or module. | API compatibility, versioning, package contents and use from a consumer project. |
| `apm` | Install a Microsoft APM bundle for its agent instructions, skills or other resources. | Bundle contents, installation and the behavior of the resources it exposes. |

A package can expose both a public library and a private command.
Record these uses separately under `contracts`. A check requiring an
undeclared commitment should report the missing information. A publishing
flag cannot determine the audience.

A helper becomes a separate component when it gains an independent
contract, even if all consumers are internal. The [review skills](../02-architecture/apm-packages.md)
are private APM packages. The `eng` CLI is a private application.

## Tests

[Keep suites with their owner](../02-architecture/adr/0005-keep-tests-with-their-owner.md).
A component, group or joint contract can have several test projects. Identify other
participants in the suite's documentation or configuration. Two suites
can [exercise the same components](../06-acceptance/groups.md#group-003)
while checking guarantees owned by different scopes.

Use the suite configuration and native test tooling to identify what
runs. A library such as [Orders.TestUtilities](../06-acceptance/groups.md#project-registrations)
can share the suites' owner and test directory without defining any tests.
During review, compare the guarantee under test with the directory's
owner. A filename or test runner selection alone cannot establish that
the suite belongs there.

## Releases and publishing

Plan releases and distribution separately from component ownership. The
release workflow and its configuration format remain open.

| Scope | Question | What to record |
| --- | --- | --- |
| Component | Who owns the behavior? | Component ID, source and tests. |
| Release | What ships together? | Contributing Component IDs and source revisions, selected artifacts and their versions. |
| Publishing | Where does each artifact go? | The exact artifact, its distribution name, destination and channel. |

A component can have no releases or contribute several artifacts. One
artifact can combine multiple components, and a release can group independently
versioned artifacts. Publishing policy determines where each may be distributed.
Visibility and kind alone grant no publishing rights.

For example, the `Clock.Core` component can publish under the NuGet
[`PackageId`](https://learn.microsoft.com/en-us/nuget/reference/msbuild-targets#pack-target)
`Example.Clock`. Changing that package ID preserves the Component ID. When a
Node.js component uses a single `package.json` for source and distribution,
changing `name` changes both identities.

## Sources

- **Derived from** [Initial idea, Wave 1](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_initial-idea.md#2026-12-14-wave-1), item 1 on governing and installing `eng` as software, and [Tool choices, Wave 3](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_02_initial-tools-choices.md#2026-12-14-wave-3) on locally and externally consumed APM packages.
- **Derived from** [ADR-0009](../02-architecture/adr/0009-distinguish-groups-components-and-projects.md) on ownership, ecosystem names and commitments. [Initial idea, Wave 2](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_initial-idea.md#2026-12-14-wave-2) raised the dimensions for consideration.
- **Informed by** the [identity review](../02-architecture/adr/0003-use-native-project-identities.md#human-inputs) for the distinction between component identity and publishing. The native specifications linked above describe the available names and their semantics.
