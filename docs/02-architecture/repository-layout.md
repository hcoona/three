# Repository layout

## Component paths

Start with the [scope that owns the promise](engineering-scopes.md).
Use a directory per component, group or joint contract. Keep a group's
members together; a joint contract has no members.
[repoCatalog.pkl](../../repoCatalog.pkl) records ownership. Directory names
locate files. The primary project supplies the [Component ID](../01-governance/component-classification.md#component-identity).

```text
repoCatalog.pkl
scripts/
tests/
    fixtures/
    test_scripts.py
verification/
    catalog/
review-adr/
    src/review-adr/
        apm.yml
        SKILL.md
    tests/test_install.py
eng/
    docs/
    specs/
    src/eng.csproj
    tests/Eng.Tests/Eng.Tests.csproj
    verification/
```

At the repository root, [tests/](../../tests/README.md) holds the repository
suite, its fixtures and shared pytest plugins. [Verification inputs](../../verification/README.md)
stay in `verification/` beside `specs/`, as they do in `eng/`.

The [skill bundle](apm-packages.md#source-and-consumer) and the tests
of `review-adr` share an owner. Only the bundle goes to consumers.
The [engineering CLI](../../eng/docs/README.md) has two registered projects.
Its primary project supplies the Component ID `eng`. The additional
test project shares that owner.

## Registration

Register each project once in [the catalog](../../repoCatalog.pkl) when
adding it. Include internal helpers, private components' projects and
test projects. Update the registration when a file moves or changes owner.

1. Key standalone components under `components` and groups under `groups`
   by repository-relative directory. A group's key is its Group Path.
   List at least one direct member in the group's `components` map,
   keyed by directory relative to the group. Use `jointContracts`
   for [joint-only scopes](../03-requirements/joint-contracts.md#joint-001),
   keyed by repository-relative path. Their `participants` reference
   two or more distinct, canonical Component IDs, not paths or projects.
   No other owner may start inside a joint contract.
2. Set each component's `primaryProject` to the declaration that supplies
   its ID. Put the rest in `additionalProjects`. Groups and joint
   contracts have no primary project. Use their `projects` lists only
   for verification projects under their own `tests/`. Each Project
   Path is relative to its owner's root.
   Omit empty lists.
3. Record [support commitments](../01-governance/component-classification.md#delivery-contract)
   on the component in `contracts` where applicable. When a helper becomes
   independent, move its declaration from `additionalProjects` to the
   new component's `primaryProject` in the same change.
4. Create local `docs/`, `specs/`, `verification/` and `tests/` when they
   have content. Follow the [documentation guide](documentation-layout.md)
   and check the [native build and test inputs](#native-build-and-test-inputs).

In the [worked catalog](../../verification/catalog/example.pkl),
`Orders` selects `src/Orders.csproj` as its primary project. It lists the rules
library, both test projects and their shared utilities together.
`Checkout` registers the end-to-end project directly. `OrderAudit` references
`eng` and `Orders` but owns only its verification project. Keep the primary
project outside `tests/` and [test suites](../01-governance/component-classification.md#tests)
inside the owner's `tests/`.

A test file such as `review-adr/tests/test_install.py`
has no project declaration of its own. It belongs to the local
suite without a separate registration. The [discovery rule](../03-requirements/groups.md#discovery)
also distinguishes projects from configuration and fixtures.
For a sample manifest, keep a [template](../../tests/fixtures/Project.csproj.in)
in the suite and give it the native filename in a temporary directory.
The [discovery check](../../eng/docs/03-requirements/first-version.md#copies-and-fixtures)
checks native filenames even under `tests/fixtures/`.

## Native build and test inputs

Start with the owner's `tests/` beside the source tree. A nested component
can use the same layout. In the [nested scenario](../06-acceptance/groups.md#group-004),
`Rules` has its own contract. Its directory sits beside `Orders/src/` and
`Orders/tests/` and has its own `src/` and `tests/`.

| Ecosystem | Starting point | How to keep the parent independent |
| --- | --- | --- |
| [C#](../../verification/component-layout.md#c-compile-inputs) | Put the main project file in `src/`. Give each test project and helper its own directory. | Share build and package defaults at the repository root. Scope library-only overrides to the library project or its `src/` subtree. Check [both import chains](#msbuild-imports). |
| [Python](../../verification/component-layout.md#python) | For one project use a component-level `pyproject.toml` and `src/`. For a workspace library and dependent example, put the [projects side by side](../../verification/component-layout.md#workspace-dependencies). | Select the suite by path. Inspect both the wheel and source distribution. |
| [TypeScript and JavaScript](../../verification/component-layout.md#typescript-and-javascript) | Keep `package.json` at the component root. Use `src/` for implementation and a separate output directory for compiled packages. | Select local tests explicitly. Check test types as well as source types. Limit package contents to delivery inputs. |
| [APM](apm-packages.md#source-and-consumer) | Put a skill bundle in `src/<skill-name>/`. | Keep the owner's tests and child components outside the directory locked by consumers. |

When adding a suite, check its selection in CI separately from its
registration. See [adding a pytest suite](../../tests/README.md#adding-a-pytest-suite)
and the native [.NET](../../tests/README.md#native-net-suites) and
[Node.js](../../tests/README.md#nodejs-workspaces) checks.

A Python test project with incompatible interpreter or dependency requirements
can use [its own lock and pytest selection](../../tests/README.md#isolated-python-projects).
Keep application builds and the shared script environment independent of it.

For a single suite, run the native test command against its test project
or directory. A group test can reference several members while keeping
its own inputs in the group's `tests/`. If the owner has no suite, leave
that selection empty. A recursive search can pick up its children's tests.

### MSBuild imports

When adding or moving a C# project, do not choose a component's
location to obtain build settings. Apply each exception only to the
native projects that need it.
`Directory.Build.props` and `Directory.Packages.props` are separate
chains. When extending either, explicitly `Import` its enclosing file
before applying the local override. Use `PackageVersion Update` for an
inherited version.

Compare the evaluated properties, package versions and compile items of
the affected projects, tests, helpers and nested components. The
[six-project fixture](../../verification/component-layout.md#shared-properties-and-package-versions)
demonstrates both correct scoping and leakage. Repeat the check for the
real projects and target frameworks; a passing fixture does not validate
their imports.

## Nested components

A dependency alone creates no ownership or membership. If a component
contains an independently governed child, register the child separately
under the same direct group, if any. For example, register `Orders` and
`Orders/Rules` in the same group's `components` map. A standalone registration
for `Checkout/Orders/Rules` would lose that membership.

Reserve the [entire local test tree](../03-requirements/groups.md#group-004)
for its owner. Put an independent child beside `Orders/tests/`. Placing
it inside that directory can make [pytest collect both suites](../../verification/component-layout.md#python)
even when selecting the parent's test directory explicitly. [Register](#registration)
helpers and test projects with the owner of that suite. The catalog
supports one level of groups.

Nested components [inherit enclosing rules](../01-governance/document-governance.md#scope-and-inheritance).
An invalid child registration leaves its ownership unresolved. Do not assign its
tests to a parent.

## Developing a component

Use the same workflow for new behavior, maintenance, a move, a replacement
or a change to the checks themselves. The unit of review is a guarantee,
not a file or a test count.

1. Resolve the owner, inherited guidance and affected consumers with
   [eng context](../../eng/docs/README.md) and the catalog. Identify the
   requirement, observable success and a failure that must be distinguishable.
   For existing behavior pin the prior revision and compare its *checks*
   as well as its code. Reproduce an existing defect there and track it
   with the product. For new behavior use the stated acceptance cases.
2. Before implementation, [model and refine the behavior](../01-governance/traceability.md#what-is-required).
   Name the concrete step and the abstract guarantee it implements.
   Update the [owner's documentation](documentation-layout.md#components-and-tests),
   registration, dependency locks and test selection in the same change.
   Check [Git-derived metadata](../../verification/component-layout.md#git-derived-metadata)
   with the intended history. Keep helpers with their owner.
3. Exercise each [declared use](../01-governance/component-classification.md#delivery-contract)
   through its real boundary. Run a built command, install a distribution
   outside the source tree, rebuild a reviewer archive or load a frozen
   deployment as appropriate. Test a representative failure too. Keep the
   distinguishing check in the suite; a one-time experiment is not regression
   protection. Keep live, billable and manual checks separate.
4. Compare expected inputs with actual selection and results, including
   target variants and counterexamples. If the check misses the failure,
   stop and fix it, repeat the failure, then confirm the working case.
   For each changed guarantee identify the previous check, its replacement,
   what would now pass incorrectly and any remaining gap. Report every
   [coverage reduction](../01-governance/repository-checks.md#reviewing-changes-to-checks)
   for independent review and a maintainer decision. A change of tooling
   does not authorize dropping a guarantee.

## Checking the catalog

The [current hook](../01-governance/repository-checks.md#before-a-commit)
checks the shape of declarations. Run [`eng verify catalog`](../../eng/docs/03-requirements/first-version.md#eng-002)
separately to check the declarations against the checkout, including
unregistered projects. During review, check added or repurposed
manifests against the [discovery rules](../03-requirements/groups.md#discovery)
and [compare owners](../03-requirements/groups.md#comparing-revisions)
when moving or removing components.

## Sources

- [ADR-0013](adr/0013-separate-joint-contracts-from-groups.md) separates membership from joint contracts.
- [ADR-0005](adr/0005-keep-tests-with-their-owner.md) places tests with
  the scope promising the behavior.
- [ADR-0009](adr/0009-distinguish-groups-components-and-projects.md) defines
  membership, identity, support commitments and project registration.
