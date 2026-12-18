# Catalog probes

These examples exercise [GROUP-005](../../docs/06-acceptance/groups.md#group-005)
for [ADR-0009](../../docs/02-architecture/adr/0009-distinguish-groups-components-and-projects.md).
The [repository catalog](../../repoCatalog.pkl) and the fictional example share the
same type declarations.

## Typed export

Run the [hook](../../../hk.pkl) on the checkout and the [regression cases](../../tests/test_catalog.py)
in temporary checkouts from the repository root.

```sh
mise exec -- hk check --all --step catalog-schema
mise exec -- uv run --locked pytest repo/tests/test_catalog.py
```

[Export.pkl](Export.pkl) imports the whole catalog with the
[schema's module type](Catalog.pkl). It renders the catalog itself as one
JSON object for the [matching reader](../../docs/02-architecture/adr/0010-evolve-the-catalog-and-eng-together.md#decision).
Authors declare groups, components and joint contracts once in
[repoCatalog.pkl](../../repoCatalog.pkl). A group has at least one member.
A [joint contract](../../docs/06-acceptance/joint-contracts.md#joint-001)
has only participant references and optional verification projects.

The [Pkl CLI options](https://pkl-lang.org/main/current/pkl-cli/index.html)
in the hook disable `PklProject` discovery, limit modules to the standard
library and files under the checkout, and exclude resource reads.
The export supplies its own JSON renderer. Changes to the schema or
export itself still need review.

| Input | Direct JSON rendering of the input | Typed export |
| --- | --- | --- |
| Worked example | All registrations | Same registrations |
| Untyped module with empty maps | Looks like an empty catalog | Fails the module type check |
| Invalid audience and a custom [`output.text`](https://pkl-lang.org/main/current/language-reference/index.html) that returns empty maps | Looks like an empty catalog | Fails at the invalid declaration, including through hk |
| Project path supplied by a resource read or a module outside the checkout | Resolves the example path | Fails at the input |

The tests also place an invalid `PklProject` beside a valid catalog.
The configured export still succeeds.

## Reproduce the declaration check

Render the whole [sample](example.pkl), including all declarations typed by
[Catalog.pkl](Catalog.pkl).

```sh
mise exec -- pkl eval -f json repo/verification/catalog/example.pkl
```

Expect one standalone component and four members of `Checkout`. The five
primary projects designate the files to inspect for Component IDs.
The [schema tests](../../tests/test_catalog.py) check the four additional projects
owned by `Orders` and the group project owned by `Checkout` in the
[registration example](../../docs/06-acceptance/groups.md#project-registrations).
Only the client has both a public library and an internal application.
An empty contract map means no commitments were supplied.

In a temporary copy, try each of these variations separately. Expect
rendering to fail.

- Add an undeclared property, omit `primaryProject` or give it a blank value.
- Repeat a component key, a `primaryProject` property or a contract key in one object.
- Misspell `lib` or `private`, or use `../Other/eng.csproj` as the primary project.
- Repeat a path in `additionalProjects` or include the owner's `primaryProject`.
- Place the primary project under `tests/` or give a group a file outside
  its own `tests/`.

For a component, change an additional path from `tests/Unit.csproj` to
`src/Unit.csproj`. Both are valid paths. Check [suite placement](../../docs/01-governance/component-classification.md#tests)
separately when the file defines a test suite.

Add a top-level component at `scopes/Checkout/scopes/Client` while retaining the group
member. This **passes** the sample type checks. The two keys occur in
different maps. Final root and identity checks need the combined inventory.
The relative path constraint alone cannot establish filesystem containment.

## Evaluation and inspection

The [Pkl tests](../../tests/test_catalog.py) exercise the
[catalog contract](../../../scopes/eng/docs/04-contracts/catalog-evaluation.md)
with temporary modules that amend the schema.

| Input | Observed with the repository's Pkl CLI |
| --- | --- |
| Only `amends "Catalog.pkl"` | Full rendering succeeds with empty `components`, `groups` and `jointContracts` maps. |
| Valid `Orders` followed by `Client` with an invalid audience | Reading `components["Orders"].primaryProject` succeeds. Rendering the whole module fails. |
| `Client` registered with `package.json` absent, present with either of two names, or malformed | The four full evaluations give the same registrations. |

These tests observe the evaluator. See the [command scenarios](../../../scopes/eng/docs/06-acceptance/first-version.md#local-answer-and-checkout-verdict)
and [CLI tests](../../../scopes/eng/tests/README.md) for the corresponding command behavior.

## Checking the current repository

Run `mise exec -- uv run --locked pytest scopes/eng/tests/test_eng_cli.py`.
The [tests](../../../scopes/eng/tests/test_eng_cli.py) share one locked build outside the checkout.
For repeated lookups with a matching tool, use the [commands directly](../../../scopes/eng/docs/README.md).

| Check | Evidence |
| --- | --- |
| `test_repository_catalog` | Runs `eng verify catalog` against the working tree, including non-ignored local additions. Inspect the diagnostic path on failure. |
| `test_documented_context` | Compares the [documented lookup](../../../scopes/eng/docs/04-contracts/command-results.md#context) with the actual JSON, including inherited guidance. |
| `test_partial_catalog_change` | Stages a valid registration and leaves an invalid edit in the worktree, then reverses them. The [pre-commit step](../../../hk.pkl) and the direct CLI see different inputs. Both file versions survive either outcome. |
| `test_ignored_helper_is_local_to_one_checkout` | Two clean worktrees at the same commit differ by an ignored helper. Only the fresh clone reports the missing registration target. Both primary project lookups succeed. |

The last two cases use disposable Git repositories. See [which checkout to
verify](../../docs/01-governance/repository-checks.md#catalog-verification).

## Probe for missed registrations

In a temporary checkout with the [local tools](../../../README.md#local-checks),
run `mise exec -- hk check --all` and `eng verify catalog` on each variation
starting from the unchanged catalog. Compare the schema check with the
[discovery check](../../../scopes/eng/docs/06-acceptance/first-version.md#discovery).

| Variation | `hk check --all` | `eng verify catalog` |
| --- | --- | --- |
| Use the unchanged [registered projects](../../repoCatalog.pkl) and root configuration | Pass | Pass with no diagnostics |
| Add an unregistered `Client/package.json` | Pass | Report the file and fail |
| Add the same file under `scopes/review-adr/Client/` instead | Pass | Report the nested file and fail |
| Add a test project at `scopes/review-adr/tests/Extra.csproj` | Pass | Report the unregistered test project and fail |
| Delete `scopes/review-adr/src/review-adr/apm.yml` | Pass | Report the missing primary project and fail |

For each Node.js example use `{"name":"local-client","version":"1.0.0","private":true}`.
Use this declaration for the test project.

```xml
<Project Sdk="Microsoft.NET.Sdk">
    <PropertyGroup>
        <TargetFramework>net11.0</TargetFramework>
        <IsTestProject>true</IsTestProject>
    </PropertyGroup>
</Project>
```

End each file with a newline. Check before and after staging the file.
The rendered catalog stays identical in all five cases. Only a separate
observation of the checkout can distinguish them.

## Check project discovery

Rendering the sample does not read the native files. Use these inputs
for the [catalog verification scenarios](../../../scopes/eng/docs/06-acceptance/first-version.md#eng-002).
Give the five primary projects the following native names.

| Location | Expected Component ID |
| --- | --- |
| `scopes/eng` | `eng` |
| `scopes/Checkout/scopes/Orders` | `Orders` |
| `scopes/Checkout/scopes/Client` | `@example/checkout` |
| `scopes/Checkout/scopes/Parser` | `order-parser` from `Order_Parser` |
| `scopes/Checkout/scopes/Worker` | `Checkout` from `Checkout.csproj` |

Create the four additional projects, the group project and the
`OrderAudit` verification project at their declared paths. The joint
contract references `eng` and `Orders` by ID, not by path. Add a workspace manifest at `scopes/Checkout`, a template at
`scopes/Checkout/tests/Orders.csproj.in` and an installed dependency. The same
five Component IDs should resolve. The group `Checkout` and the component
named `Checkout` must keep separate test roots. Use the [review model](../README.md#catalog-review)
for changes between two resolved inventories.
