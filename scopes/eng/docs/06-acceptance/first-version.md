# First-version acceptance scenarios

See the [test guide](../../tests/README.md) for automated coverage. Start with this
checkout, including the [catalog](../../../../repo/repoCatalog.pkl), [typed export](../../../../repo/verification/catalog/Export.pkl),
the [authored APM packages](../../../../repo/docs/02-architecture/apm-packages.md#source-and-consumer),
the [test suite](../../../review-adr/tests/README.md) and the
[workspace manifest](../../../../apm.yml). Vary one fact at a time.

Run the examples with a [matching executable](#eng-004). For an isolated
fixture with no CLI project, such as an empty checkout, use the
[installed tool](#eng-003) with its matching catalog schema and export.

## Command results

Capture the process exit status and both output streams separately.
Check the [result contract](../04-contracts/command-results.md) for
each command. Parse stdout even on a nonzero exit. Require exactly
one document and use diagnostic codes and paths independently of
message wording. Repeat from a subdirectory with spaces in its name.
Include [both orders of evaluator completion](#catalog-evaluation).

| Variation | Expected observation |
| --- | --- |
| Query the source manifest and its test file, then the group suite in the [Orders example](#project-ownership) | Each succeeds. Only project files have a Project Path. Only the primary supplies a Component ID. The suite project identifies a group. |
| Query the workspace manifest and a verified deployed manifest | Both succeed with their distinct roles and no owner. An ordinary file outside any owner fails. |
| Make one applicable instruction file unreadable, leaving the primary readable | Context is incomplete with a nonzero exit, the confirmed owner and a diagnostic at the instruction file. Verification still passes. |
| Make a competing primary unreadable | An ordinary query is incomplete without an owner. Verification is incomplete too. |
| Add a single unregistered client package, then also block enumeration elsewhere | Verification first fails, then becomes incomplete. Both runs identify the package. A valid unrelated lookup stays successful throughout. |
| Use a path containing non-ASCII characters, spaces and, where supported, a newline | The decoded path round-trips exactly. No new result or diagnostic is introduced by the filename. |

## ENG-001

Refines [ENG-001](../03-requirements/first-version.md#eng-001) via [ReadLocal](../../src/Checkout.cs): ancestor visits yield ordered instruction paths. See the [mapping and limits](../05-design/first-version.md#eng-001-guidance-refinement).

TLA+: [Lookup](../../specs/ContextPaths.tla) → [InheritedGuidance](../../verification/GuidanceOracle.cfg)

Compare `eng context scopes/review-adr/src/review-adr/apm.yml` with
`eng context scopes/review-adr/tests/test_install.py` for [owner lookup](../03-requirements/first-version.md#eng-001).

| Case | Expected observation |
| --- | --- |
| Source and test | Both identify component `review-adr` and `scopes/review-adr/tests/`. The test lookup points to the suite's `README.md`. |
| Add `AGENTS.md` in `scopes/review-adr/`, its `tests/` and `scopes/review-docs/` | Both queries list the root and `scopes/review-adr/` instructions in order. Only the test query adds the suite instructions. Neither lists the sibling's instructions. |
| Query the workspace `apm.yml` directly | Identify the workspace manifest and root guidance. Return no registered owner. |
| Query `.agents/skills/review-adr/apm.yml` and `.agents/skills/review-adr/SKILL.md` after installation | Both are deployed copies. Return no source owner. Exclude any instructions bundled in that copy. |
| Remove the suite | The package still has an owner and no existing suite. |
| Fail to evaluate the catalog after reading an apparently valid registration | Do not name an owner. A later declaration could invalidate uniqueness. |
| Change the primary project name without moving any files | The source and suite both follow the new ID. |
| Query a template at `scopes/review-adr/tests/fixtures/apm.yml.in` | The ordinary file belongs to `review-adr` and adds no project. |
| Install the skill in the workspace | Both lookups still identify the authored package. The copy at `.agents/skills/review-adr/apm.yml` adds no owner. |
| Change the outer directory name, catalog key and workspace path | The test lookup follows the move. The Component ID stays `review-adr`. |
| Delete the primary project file but keep the suite | Return no owner. The workspace cannot supply the missing identity. |
| Add another component claiming `review-adr` | Neither component is a unique owner for the test. |

In the [group example](../../../../repo/docs/06-acceptance/groups.md#group-003),
both test projects under `Checkout/Orders/tests/` belong to Orders. The
end-to-end suite under `Checkout/tests/` belongs to the group even if a
member's Component ID is also `Checkout`. Invalidating a child registration must never
attribute its suite to the group.

### Path boundaries

Use the [nested example](../../../../repo/docs/06-acceptance/groups.md#group-004)
with independent registrations for `Checkout/Orders` and
`Checkout/Orders/Rules`. Give the group and each component an `AGENTS.md`,
a local `tests/README.md` and a file named `tests/case`. Keep the root
`AGENTS.md`. Run [context lookups](../03-requirements/first-version.md#path-boundaries)
from `Checkout/` unless specified. Create ordinary files before each
query and reset the example between variations.

| Query or variation | Expected observation |
| --- | --- |
| Query `Orders/Rules`, then `Orders/Rules/src/Rule.cs` | Both yield the child and its local test root. List instructions at the repository, group, parent and child in that order. Neither includes a suite README. |
| Add `Orders/Rules/docs/AGENTS.md` and query `Orders/Rules/docs/../src/Rule.cs` | The answer matches the direct source query. The instructions in `docs/` do not apply. Remove `docs/` and repeat. Only the indirect query fails. |
| Query `Orders/Rules/tests/case`, its absolute path and `./tests/case` from the child directory | All three answers agree. Include only the child's suite README. Repeat for the parent and group suites and compare owners. |
| Add `Orders/tests/AGENTS.md` and query that directory | Include its instructions last and the parent's suite README. The child queries stay unchanged. |
| Query `OrdersExtra/note.md`, `Orders/tests-old/note.md` and `Orders/src/tests/data` | The first belongs to the group, the others to the parent. None is in a local suite. |
| Remove the parent's suite | Parent source has no test root. The child retains its own. Looking up the removed path fails. |
| Remove the child's primary file or create competing registrations at its root | Child source and tests have no resolved owner. The parent's own answer stays unchanged. |
| Mistakenly list the parent's existing `tests` directory as an additional project | Verification rejects the file claim. The directory returned for the source and its README still resolve to the parent. |
| Query `orders` with only `Orders` present | If the filesystem resolves it, report the actual spelling. Otherwise fail. With both roots registered, reject the collision on either host. |

For the following cases check an ordinary parent source path as a
control. Repeat directory links with a junction on Windows. Check both
commands and ensure no lookup borrows the target's instructions.

| Variation | Expected observation |
| --- | --- |
| Point `Orders/alias` at `Rules`, then at an outside directory. Put `note.md` in each target. Query `Orders/alias/note.md` and `Orders/alias/../src/Order.cs`. | Reject both at the alias. Verification still passes. The real child path remains usable. |
| Query a dangling link, a link cycle, a missing file or a path leaving the checkout and returning | Terminate without an owner or guidance. Identify the failing path segment. |
| Replace the child's registered root, a directory on its primary project path or the project file itself with a link to a valid copy outside the checkout | Verification fails at the affected registration. Neither the target nor the parent can supply the child's identity. |
| Replace `Orders/tests` with a link to the child's suite | Verification fails. No lookup through the link succeeds. Parent source retains its owner and reports the unusable test root. |
| Prevent reading an ancestor on the query route, then replace it with a link | Return `incomplete` for the unreadable route and `failed` for the prohibited one. In both cases withhold context, even if a matching deployment record exists. |
| Replace only the child's `AGENTS.md` or `tests/README.md` with a link | Identify the unavailable guidance on an affected query. Catalog verification and the parent's lookup stay unchanged. |

### Directory evidence

In a catalog-only fixture, register standalone components `Orders` and
`Billing` with matching IDs and no test projects. Register `Team/` as a
joint contract with those two participants and no projects. Keep a
tracked `Team/contract.md` to preserve the directory. Reset between
variations. Compare the [directory cases](../../tests/Eng.Tests/BoundaryTests.cs)
with the
[local and verification results](../04-contracts/command-results.md).

| Variation | Context for Orders source | Catalog verification |
| --- | --- | --- |
| No `Orders/tests/` | `ok`, owner without a suite | `ok` |
| Replace its test directory with a link | `incomplete`, keep the owner and report the blocked test root | `failed`, identify the prohibited path |
| Prevent inspection of the test directory | `incomplete`, keep the owner and report the gap | `incomplete` |
| On a case-insensitive filesystem, register the joint contract as `team` for `Team/` | Unchanged | Reject the registration and identify the on-disk spelling. |
| Remove `Team/` or replace it with a link | Unchanged | `failed`, identify the registered root |
| Prevent observation of `Team/` | Unchanged | `incomplete`, no inference of absence |

### Local answer and checkout verdict

Compare both `review-adr` lookups with `eng verify catalog` on the same
checkout. Start each row from the original example. Repeat the lookups
without a prior verification result or access to an unrelated subtree
containing no registered claims. The local answers must agree.

| Variation | Both `review-adr` lookups | Catalog verification |
| --- | --- | --- |
| No changes | Return the owner and test root. | Pass. |
| Give only `review-docs` an invalid audience in the [catalog](../04-contracts/catalog-evaluation.md#evaluation-result) | Both lookups fail without an owner, even if reading `review-adr` alone succeeds. | Fail catalog evaluation. Do not report an empty checkout. |
| Remove the registered `review-docs` manifest, keeping its registration | Unchanged. | Fail and identify the missing primary project. |
| Keep the `review-docs` manifest readable but remove its required name | Unchanged. | Fail and identify the missing name. |
| Add `Unowned/tests/test_example.py` | Unchanged. Querying the file itself finds no registered owner. | Pass. Review any actual suite against its requirement. |
| Add an unregistered named package at `scopes/review-adr/Client/package.json` | Unchanged. A direct lookup of the new manifest reports the gap without naming an owner. | Fail and identify the nested manifest. |
| Give `review-docs` the Component ID `review-adr` | Fail without an owner because the ID is ambiguous. | Fail and identify both claims. |
| Make the other primary a readable workspace manifest of uncertain role with no name, then add a possible competing name | Only the second case can hide a claim. | Both are incomplete because the role is unresolved. |
| A read error hides the Component ID of `review-docs` | Fail without an owner because the second claim cannot be ruled out. | Fail and identify the unreadable input. |
| Give both components the same ID and fail only the first read of the competing primary | The failed observation cannot establish uniqueness. | Report incomplete evidence on the first invocation and the conflict on a fresh invocation. Neither passes. |
| Deny access to `scopes/review-docs/src/review-docs/` while leaving its catalog registration intact | Fail without an owner. A negative existence check cannot prove the missing ID is harmless. | Fail at the inaccessible path. Do not report the declaration as deleted. |
| Register an additional project for `review-docs`, then deny access to its file | Unchanged. A direct lookup of the additional project fails. | Fail with the file's read error. |
| Read the entire `review-docs` manifest and establish invalid syntax with no usable ID | Unchanged. The `review-docs` lookup fails. | Fail with the syntax error at the manifest. |

As a control, directly query a registered primary containing only
configuration. Fail its first read. The same invocation must report the
gap, not retry the file and return a role. A fresh invocation can
establish the configuration role.

## ENG-002

Refines [ENG-002](../03-requirements/first-version.md#eng-002) via [ReadInventoryAsync](../../src/Checkout.cs): record incomplete enumeration even when known files can still be verified.

TLA+: [Inventory](../../specs/CheckoutInventory.tla) → [ScanCoverage](../../verification/CheckInventory.cfg)

Run `eng verify catalog` for [repository verification](../03-requirements/first-version.md#eng-002).

| Case | Expected observation |
| --- | --- |
| Evaluate an explicit empty catalog in an otherwise empty checkout | No missing project or owner is reported. |
| Fail to evaluate the catalog in that same checkout | Verification cannot succeed. Identify the catalog failure. |
| Resolve a project file outside its registered owner or a root outside the checkout | Report the invalid declaration. |
| Original example with or without installation or tests | Verification succeeds. The workspace and deployed skill add no source owners. |
| Change the package name to an unused Component ID | The new ID resolves. Keeping the directory name is valid. |
| Register the same root independently and under a group | Report the competing registrations. |
| Declare the same Component ID in two groups | Report both owners, even when each has a distinct test directory. |
| Remove the registered file, leaving a helper project | Report the missing primary project. The helper cannot replace it. |
| Select `Unowned/tests` explicitly in pytest `testpaths` with `test_example.py` present | The search setting grants no ownership and requires no registration. |

Compare the [catalog cases](../../../../repo/docs/06-acceptance/groups.md#group-005)
including scoped names and Python normalization.

### Catalog evaluation

Use a reader matching the [checkout's rules](../04-contracts/catalog-evaluation.md#exported-data).
Run both commands at the root and from a subdirectory.
Keep a known source path for the context query. For transport failures
use a controlled evaluator in the test environment. Synchronize the
[observation order](../02-architecture/command-protocol.md#evidence-needed-for-a-reply)
with explicit signals. Capture the command's stdout separately from
the evaluator's stream.

| Variation | Expected observation |
| --- | --- |
| Rename a field in the schema, declarations and reader together, keeping semantics unchanged | Both revisions pass with their own build and return the same owners. |
| Change the interpretation of a relative path in both the producer and reader while preserving JSON field names and types | Check the actual file and owner against independent expected paths for the new revision. A successful decode alone gives no verdict. |
| No evaluator, absent export module or module evaluation error | Distinguish the failing step. Neither command succeeds. |
| Finish a valid document, close stdout and pause the evaluator before a failing exit | No command result while paused. After exit, each command reports `incomplete` once with exit 1. No child output appears on command stdout. |
| Observe a successful exit while the final bytes of the stream are still buffered | Wait for the complete stream. Accept a valid document. Repeat with truncated output and with a second document. Reject both as `incomplete`. |
| A valid document on stdout and an informational message on stderr with a successful exit | Process only the document. The diagnostic changes no owner. |
| Duplicate keys at the root or in a component map, unknown nested fields, missing lists, null elements or invalid paths | Reject the document even if the defect only affects the second component. |
| A valid, typed catalog with custom module output that hides a registration | Both commands use the typed export. The hidden registration still contributes its claim. |

For every rejected input, verify that `eng context` cannot return an
owner, and `eng verify catalog` cannot report a pass or infer that all
registrations disappeared. Compare the [isolated reader experiments](../../verification/catalog-inputs.md).

### Case collisions

Start with a component at `Orders` with Component ID `Orders` and an unrelated
component at `Tools`. Vary a second registration. Check both commands and
query `Tools` as a control. Its answer must stay unchanged.

| Second registration | Expected observation |
| --- | --- |
| Register a child at `Orders/rules` and query `Orders/Rules/data` | If both spellings resolve to the same directory, reject the misspelled registration and withhold the parent. If they are separate directories, only the registered one belongs to the child. |
| Keep the declared and on-disk `Orders` spelling but give Git an older `orders` spelling | If the two names resolve to one path, the correctly registered project is counted once. A wrong spelling in the registration itself still fails. |
| Put an explicit test project under `Orders/Tests`, registered with the exact spelling | If the filesystem resolves `tests` to `Tests`, report the actual suite path and accept the placement. With two distinct directories only `tests` counts. |
| Root `orders`, distinct ID `Rules` | Reject both roots even if the filesystem can store both. Neither lookup supplies an owner. |
| Root `Rules`, Component ID `ORDERS` | Report both ID claims and withhold both owners. |
| Root `OrdersExtra`, distinct ID `Rules` | Verification passes. Return the actual path and Component ID for each component. |
| Replace the first component with a group at `Orders` and add a component named `Orders` at `Rules` | Both lookups retain their respective owner types. |

### Catalog boundaries

Run the [joint contract cases](../../../../repo/docs/06-acceptance/joint-contracts.md#joint-001)
through both commands. A malformed registration fails evaluation;
an unknown participant fails verification and lookup of the contract
without hiding an unrelated healthy component. The installed tool must
distinguish a normalized component ID from the manifest spelling.

Start with a standalone `Orders` and `Orders/tests/README.md`.
Give each added component its own primary project. Run verification, query
the parent's source, then query its test directory and the README.

| Variation | Expected observation |
| --- | --- |
| Register `Orders/Rules`, `Orders/tests-old` or `Orders/src/tests/Nested` | These roots do not collide. Both test lookups return the parent. A query at the new root returns the child. |
| Register `Orders/tests` itself as a component, then as a group instead | Reject either claim. Parent source retains its owner but reports the conflict without advertising a test root. The directory and README yield no owner. |
| Register a component, group or joint contract at `Orders/tests/Nested`, `Orders/tests/Unit/Nested` or `Orders/Tests/Nested` | Reject the registration and withhold the child's owner for a query at or below it. The parent reports the conflict and omits its test root. The existing `Orders/tests/` and its README still belong to the parent and keep their guidance. |
| Register `Orders/tests/Nested` and remove the entire `Orders/tests/` tree | The conflict still exists in the catalog. Parent source returns `incomplete` with its owner, the conflict and no test root. Verification rejects the child. |
| Give `Orders` a test project and a helper under `Orders/tests/Unit/` via `additionalProjects` | Verification passes. The directory and both declarations belong to `Orders`. |
| Put `Orders` in `Checkout` and register a member at `Checkout/tests` | Reject the same conflict at the group's local test root. |
| Register `Orders` and `Orders/Rules` as members of `Checkout`. Move only the child registration to standalone `Checkout/Orders/Rules`. | The first catalog passes. The second fails with a membership mismatch. No lookup in the child can fall back to the parent. Restoring membership preserves both IDs. |

### Test locations

Check [placement](../03-requirements/first-version.md#test-locations) on
the [nested checkout](#path-boundaries). Run verification and query both
the affected location and an unrelated valid source file. For each failure
the unrelated answer must remain unchanged. Keep the
checkout unchanged, including any files a runner would create.

| Variation | Expected observation |
| --- | --- |
| Keep only a manual checklist under `Orders/tests/` | The directory remains local. No executable test or test project is required. |
| Add `Orders/src/tests/data.json` or `Unowned/tests/data.json` | Neither creates a suite. The first file remains ordinary component data. The second acquires no owner. |
| Register a separate child at `Orders/src/tests/Nested`. Add `test_example.py` next to the child directory. | The file belongs to `Orders`. The child keeps its own source. |
| Put a copy of `test_example.py` under `Orders/tests/fixtures/tests/` | No second root. The outer suite keeps its owner. A project file alongside the copy still needs independent discovery. |
| Put `data.json` under `Orders/Extra/tests/`. Add `test_headers.py` containing only constants, then `price.spec.ts` and a pytest search path. | All three files belong to `Orders`. The extra directory never becomes its local test root. No change to verification. |
| Register `Orders/Extra/tests/Support.csproj` as an additional project. Switch from a helper to an explicit `MSTest.Sdk` project. | The helper passes. The explicit test project fails placement and its direct lookup fails. Sibling data keeps its owner. Move the project to `Orders/tests/Support/` and update its registration to pass. |
| Replace the explicit SDK attribute with unconditional `Import` elements naming `MSTest.Sdk` | The same placement check applies. Repeat with only conditional imports, including a condition on the enclosing import group. They supply no positive test evidence. |
| Set an unconditional `IsTestproject` property to `true` in the same misplaced helper | Both commands report the same placement error as for `IsTestProject`. A conditional property alone does not establish placement. |
| Remove the `Rules` primary file while keeping its registration and tests | Report the invalid child. Its suite is still at a recognized boundary. Do not report a second orphan or fall back to the parent. |
| Give a test module an observable import side effect | Discovery causes no side effect. Compare the [collection experiment](../../verification/native-discovery.md#test-collection) in a separate checkout. |

### Project ownership

Use the [Orders and Checkout declarations](../../../../repo/docs/06-acceptance/groups.md#project-registrations)
under `Checkout`. Run `eng context` on each file and `eng verify catalog`
on the same checkout. Reset the example between variations.

| Variation | Expected observation |
| --- | --- |
| Register each declaration once | Each lookup returns its owner and owner-relative Project Path. Only a component's primary project has `context.project.primary` set to true and supplies its Component ID. Verification passes. |
| Change which tests run in `Orders.TestUtilities` while keeping the declaration and owner | Both commands return the same results without a catalog edit. Neither command selects tests to run. |
| Remove just the helper registration while keeping the build reference | Identify the unregistered helper. Its lookup fails and verification fails. The primary project lookup stays unchanged. |
| Remove a test registration, retaining the suite under `tests/` | The directory alone cannot register the test project. Fail its lookup and verification for both component and group cases. |
| Give two entries for the same component root different projects and reverse declaration order | Reject the competing owners. Do not report either file as crossing a boundary solely because the other claim appeared first. |
| Register a file under two owners | Report the competing claims. Withhold the affected owner and fail verification. Repeat with a disputed supporting deployment. Retain the registration findings alongside the evidence gap. |
| List the primary project again as an additional project | Catalog evaluation fails. Neither command can establish a unique owner. |
| Assign the group suite to one participant or a nested child's helper to its parent | Report the scope mismatch even if there is only one registration. Fail that lookup and verification. |
| Add a component with ID `Checkout` at `Checkout/Worker/`. Give it and group `Checkout` each a registered `tests/Unit.csproj`. | Both lookups succeed with the same Project Path and different owner types. Remove either registration. Only that file loses its lookup and verification fails at its path. |
| Delete only the helper file | Verification reports the stale registration. The primary project lookup stays unchanged. |
| Add another test file to an existing suite without introducing a project | Its lookup returns the suite owner. No new registration is needed. |

### Discovery

Compare [authored declarations](../03-requirements/first-version.md#discovery)
with [registrations](../../../../repo/repoCatalog.pkl). Start each variation from
the unchanged checkout.

| Variation | Expected observation |
| --- | --- |
| Query the root [workspace manifest](../../../../apm.yml) and [automation environment](../../../../pyproject.toml) | Both are configuration without a project or owner. |
| Query the authored manifests of `review-adr`, `review-docs` and [`protect-inputs`](../../../protect-inputs/src/protect-inputs/apm.yml) | Each is the primary project of its own component. A hook package needs no skill file. |
| Query the [CLI](../../src/eng.csproj) and [test project](../../tests/Eng.Tests/Eng.Tests.csproj) | Both belong to `eng`. Only the CLI project supplies its ID. |
| Install the workspace and repeat | The source owners stay the same. [Deployed files](#deployment-records) introduce no projects or duplicate IDs. |
| Add `Client/package.json` with a unique name and `"private": true`, then repeat inside a registered component | Both placements fail until the declaration is accounted for. Check before staging and again after committing. |
| Give `Client/package.json` a unique name and a library export. Register it as the primary project of `Client`. | Verification succeeds and the native name supplies the ID. |
| Add workspace members to the registered `Client/package.json` while keeping its own library export | Verification passes. A direct lookup still returns `Client` and the same Component ID. Removing only the registration fails both checks for this manifest. |
| Copy the named package manifest into a suite as `package.json.in`, then rename it to `package.json` | The template adds no project. The project declaration needs registration even in a suite. |
| Register a known configuration-only manifest as an additional project | Verification fails. The file exists but declares no project. |
| Keep an installed copy after deleting its registered source manifest | Report the missing source. The copy cannot satisfy the registration. |
| Fail to enumerate part of the checkout | Report the affected scope and fail. Do not infer that an unobserved file was deleted. |

### Checkout inventory

Run [discovery](../03-requirements/first-version.md#discovery) from the
root and from a nested directory in a temporary Git worktree. Keep
one valid component and vary one extra declaration. Check that neither
the files nor the index change. Compare the [Git observations](../../verification/README.md#checkout-inventory).

| Variation | Expected observation |
| --- | --- |
| Add a nested named package under a directory with spaces outside the caller's subtree | Both runs find the unregistered package before staging. |
| Stage configuration, then add a package name and export without staging again | Inspect the working file and report the project. Reverse the edits and expect configuration. |
| Delete a tracked, registered helper without staging | A complete scan reports the missing file even when Git still lists its name. |
| Ignore an untracked helper, then register it explicitly | The implicit scan omits it. The registration requires a direct check. A present project can satisfy it. Removing the file now fails verification. |
| Ignore the registered helper's parent, deny access to that directory and remove a second registered file | Incomplete scan. Withhold missing files. Restore directory access but deny reading only the helper. Report the read error and the second file's absence. |
| Delete the directory containing two registered helpers | Report both missing project paths with the missing directory as a related path. |
| Force-add a named package under an ignored directory | Inspect it independently of ignore rules, including on a later commit. |
| Keep one confirmed omission, delete another registered file and deny enumeration of a third directory | Report the known omission and the scan gap. Withhold missing-file conclusions until enumeration succeeds. An unrelated context query still works. |
| Replace the parent of a tracked project with a link to an outside directory containing the same filename | Reject the route. Never read the outside project or count the index entry as proof of presence. |

### Candidate evidence

For each [project declaration](../03-requirements/first-version.md#project-declarations)
below, start with no registration for the file. Repeat with exactly one
registration at the right owner. A project must go from an omission to
an accepted registration, assuming its other checks pass. Registering
configuration or a verified deployment must introduce a conflict.
Unresolved inputs fail in both runs. Check that project code never
runs and that the checkout remains unchanged.

| Candidate | Expected finding |
| --- | --- |
| A standalone `<Project />` in `Orders.csproj` with no solution or project reference | Project. |
| Put the same bytes at `Orders/tests/fixtures/Orders.csproj`. Embed the file as a resource, then add a project reference to it. | Project in all three cases. Check registration independently of the sibling test project. |
| A `.csproj` with an invalid root or unreadable contents | Unresolved. Distinguish invalid contents from a failed read. |
| A well-formed XML document with an invalid MSBuild child or an `IsTestProject` property in a foreign namespace | Report `invalid-declaration`. The document supplies neither an ID nor a test declaration. |
| An otherwise valid project importing a missing file or referencing an unavailable SDK | Inspect the local declarations without loading the import or resolving the SDK. A conditional declaration alone supplies no positive test evidence. |
| A `pyproject.toml` containing only `[tool.ruff]` | Configuration. |
| A named Python application run from source with `tool.uv.package = false` | Project. The installation setting alone cannot exempt the application. |
| Copy the [shared environment](../../../../pyproject.toml) into `Tools/` in an empty checkout. Add `sample.py` and a `[project.scripts]` entry for `sample:main`. | The unchanged name and development groups cannot exempt the application. Register `Tools` with `primaryProject = "pyproject.toml"`. |
| Add `[tool.hatch.build.targets.wheel]` to the shared environment with `packages = ["src/sample"]` | The build target requires registration even with uv packaging disabled. |
| Use a [Python distribution name](https://packaging.python.org/en/latest/specifications/name-normalization/#name-format) with a space, leading period or trailing newline | Report the malformed name before normalization. No Component ID. |
| A Python build backend without project metadata or any evidence of a build target | Unresolved. A missing `[project]` table alone cannot establish tool-only use. |
| Repeat `name` with a second value in `[project]` or an authored APM manifest. Also try a second `[project]` header. | Unresolved. Never select either name as a Component ID. Compare the [parser probes](../../verification/catalog-inputs.md#file-format-parsers). |
| Begin a competing Node.js or APM manifest with a UTF-8 byte order mark | Both identity claims still conflict. A [deployment digest](#deployment-records) still covers every original byte. |
| Give a Node.js name or property key an unpaired surrogate escape | Report `invalid-declaration` in the single JSON result. An unrelated component can still resolve. |
| An authored APM bundle with `name: null`, `name: true` or `name: 23`, then each value in quotes | Only the quoted examples supply a [string name](https://microsoft.github.io/apm/reference/manifest-schema/#31-name). |
| A nested `package.json` with only `{"type":"module"}` | Configuration. |
| A private workspace root that only lists members, then the same root with its own exported library. Repeat with members selected only in [pnpm-workspace.yaml](../../verification/native-discovery.md#nodejs). | The first lookup reports workspace configuration without an owner. The second requires a project registration and returns its owner once registered. Member registrations stay independent. |
| Add only Prettier settings to a private workspace. Then add `scripts.start` set to `node ./server.js`. | Only the second change introduces a project. Repeat with pnpm member selection and with `start:prod` launching `node .output/server/index.mjs`. Never execute the script. |
| Combine a valid `start` script with a non-string `start:prod`. Reverse their order. | Reject both as invalid declarations rather than picking the first entry. |
| Give a package a name containing a space or an incomplete scope such as `@team/` | Report the malformed name. Keep `@team/app` and a legacy name such as `Orders.Core` intact. |
| A package with an exported entry point but no name | Project. A primary registration fails the separate identity check. |
| Give an APM consumer `targets: false`, an empty target list or a null dependency section as its only evidence | Neither command can establish a configuration role. A valid target scalar or list restores that role. |
| An APM dependency consumer that also defines an authored skill bundle | Project. The consumer settings do not hide the package. |
| Give a consumer a nested `.apm/instructions/team/check.instructions.md`, an agent under `.apm/agents/team/` or a root `hooks/check.json`, one at a time | Each requires registration. Repeat with only a recorded deployment at that path. A matching copy adds no project and a digest mismatch leaves the evidence unresolved. |
| Give an authored bundle a nested agent with a malformed header | Both commands identify the manifest and the offending agent path. Repeat with no usable name in the primary manifest: an unrelated owner can still resolve. |
| Put a modified deployed hook beside an authored hook in a registered bundle. Vary the directory order and add an authored `SKILL.md`. | The manifest lookup and verification stay incomplete until the deployment matches. |
| A deployed APM manifest byte-identical to the source, then an additional authored copy outside the deployment | Only the recorded deployment is a copy. Check the authored bundle independently. |

As a control, put valid and malformed MSBuild documents in separate
`.csproj.in` files in the suite. Neither template enters discovery.
Create the corresponding `.csproj` files outside the checkout during a
test and repeat verification. The result stays unchanged. Move them
into the suite with the native suffix and expect an unregistered
project and an unresolved file respectively.

For an unresolved file, query the file itself and a known unrelated
owner. The first lookup cannot return an owner. The second follows the
[local lookup rules](#local-answer-and-checkout-verdict). A complete
scan still reports any other unregistered project or missing registered
file. An unresolved file must never appear as deleted.

### Deployment records

In a temporary checkout, install the [workspace](../../../../repo/docs/02-architecture/apm-packages.md#install-and-update).
Keep the valid lock and deployed files but remove the APM executable
from the command environment. Run both commands without a prior audit.
Check the [file match](../03-requirements/first-version.md#copies-and-fixtures)
and reset the checkout between cases.

| Variation | Expected observation |
| --- | --- |
| Query the [recorded](../../../../apm.lock.yaml) Copilot hook and its [source](../../../protect-inputs/src/protect-inputs/.apm/hooks/originals.json) | Only the installed hook is a `deployment`. The authored file belongs to `protect-inputs`. With no instructions the hook has empty guidance. Add root and `.github/` instructions; both apply in that order. |
| Query an ignored, locked manifest and its recorded `SKILL.md`, then edit each file and repeat | First report `deployment`. After each edit report `incomplete` for that file without a source owner. Verification still passes while the files remain ignored and untracked. |
| Repeat with a deployment under a registered component. Add a byte-identical `SKILL.md` beside the deployed directory at an unrecorded path. | The matched file has no source owner. The unrecorded file follows its enclosing component. |
| Put a byte-identical bundle at a second tracked path inside the deployment directory | Inspect the new manifest independently. Report the missing registration for an authored bundle even when [APM audit passes](../../verification/native-discovery.md#apm). |
| Track a deployed manifest and change its contents without updating the lock | Both commands report `incomplete` with `unresolved-evidence` at that path. The lookup withholds the owner. Adding a registration cannot resolve it. |
| Change a deployed `pnpm-workspace.yaml` to select members beside a private package | Verify the package and query both files. Report the digest mismatch in each case. The changed settings cannot exempt the package from registration. |
| For an in-scope file with a deployment record, try an unavailable lock digest, a failed file read and both together | Each case is unresolved. Neither command can identify a copy, even when both digests are unavailable. |
| Leave the source registered and remove the ignored deployment | Catalog verification still passes. A checkout needs no local installation to establish its authored projects. |

## ENG-003

Refines [ENG-003](../03-requirements/first-version.md#eng-003) via [Main](../../src/Program.cs): the packaged command must invoke the intended executable rather than the source tree.

TLA+: [Usable](../../specs/CheckoutExecution.tla) → [ExactBuild](../../verification/CheckExecution.cfg)

For [tool delivery](../03-requirements/first-version.md#eng-003),
start with a compatible .NET SDK, the tool package, the original example
and no existing `eng` installation. Install the package as a .NET tool.
Run the source and test lookups and repository verification using the
installed executable. Expect the original results above.

For the local development case, package two distinguishable
builds at the same version. Build B contains an uncommitted edit.
Use a local package source with no publication. Observe the running
command independently of what the installer printed.

| Observation | Verdict for the local update |
| --- | --- |
| Run build A, then request B and observe B | The edit is visible. Repeat both command checks. |
| Request B but still observe A | Stale installation, even if the installer reported success. |
| Observe only the shared version or fail to launch | The update has not been demonstrated. |

Try the [installation procedure](../04-contracts/execution.md#installation)
with the actual package. Also run A again by its original path. Expect A.
The [delivery tests](../../verification/README.md#execution-probe) cover both a disposable tool and `eng`.

## ENG-004

Refines [ENG-004](../03-requirements/first-version.md#eng-004) via [RunAsync](../../src/Program.cs): read the selected checkout for each invocation even if the caller can reuse a matching executable.

TLA+: [SameCheckout](../../specs/CheckoutExecution.tla) → [OneCheckout](../../verification/CheckExecution.cfg)

Check [repository execution](../03-requirements/first-version.md#eng-004)
with both commands. Install A once and keep it on the search path.
Record subsequent builds and installations separately from command
runs. Compare the loaded assembly and dependencies with the files
from the selected build or package. Check behavior on a fixed input
independently. Keep the package version constant.

| Variation | Expected observation |
| --- | --- |
| Switch between commits that change only business code, documentation or tests outside the CLI build | Use A throughout with zero builds and zero installations. |
| Remove the `review-adr` registration, commit, switch back and return | A sees the missing owner and unregistered project only where the registration is absent. No builds or installations. |
| Use two worktrees at one commit and break the catalog in only one | A fails evaluation only there. Repair the catalog without committing and check that A sees the repair. |
| Empty the catalog but keep the CLI project in the checkout | A still starts. Verification reports the CLI's own unregistered project along with the others. Repeat with an explicit local build to check that it can start independently of the catalog. |
| Change a validation rule to B without changing the catalog, Git revision, file size or modification time | A cannot supply B's results. Run a matching B directly, leaving A installed. Return to A's inputs and reuse A without rebuilding. |
| Change only an effective CLI dependency, or supply a build of unknown origin | The original version string alone cannot justify reuse. Identify the need for a matching executable. |
| Supply different uncommitted rule edits in two worktrees at the same commit | Each run follows its own rules. Switching back can reuse an existing matching build. |
| Fail a requested build, remove its output or prevent launch | Report the failing step without falling back to A on the search path. |
| Validate a candidate merge with a matching tool available | Record the actual merge revision and executable. Use the merge's files even if the executable came from another revision. Repeat with a changed rule and require the new behavior. |
| Make the CLI build depend on a worker's trace settings | The shared workers must exercise one build prepared without either worker's settings. A model test of a different executable cannot establish agreement. |
| Replace a dependency between workers, or drop the selected output | Reject use of the changed or missing build without a second build. Keep findings from other checks. See the [job handoff](../../verification/README.md#one-job-build). |
| Run a relative context query from a subdirectory containing spaces | Preserve the caller's working directory and arguments. Any build outputs stay outside the checkout. |

Compare these outcomes with the [selection model](../../verification/README.md#checkout-execution).
Exercise [package installation](#eng-003) separately.
