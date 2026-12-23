# Group acceptance scenarios

These scenarios describe ownership and discovery independently of the
catalog syntax. Each variation starts from its stated example.

Use a hypothetical `Checkout` group with two private applications,
`Orders` and `Billing`, a public library `Checkout.Client`, and a private
APM package `checkout-review`. A second group, `Pricing`, owns `TaxRates`.

## GROUP-001

Refines [GROUP-001](../03-requirements/groups.md#group-001) via [Group](../../verification/catalog/Catalog.pkl): group membership is declared by the enclosing component map, not the dependencies.

TLA+: [DirectGroups](../../specs/GroupOwnership.tla) → [DirectMembership](../../verification/CheckGroupOwnership.cfg)

Check [direct membership](../03-requirements/groups.md#group-001).
Start each variation from the original example.

| Variation | Expected observation |
| --- | --- |
| Look up `Checkout` and each of its four members | All four members are discoverable. Each points back to `Checkout`. |
| Add an independent library | Its identity is valid without a group. |
| Remove a group's last direct component while retaining a shared suite | Reject the empty group. [Joint contracts](joint-contracts.md#joint-001) are a distinct owner type. |
| Have `Orders` use `TaxRates` and exercise it in a test | `TaxRates` still belongs only to `Pricing`. |
| Declare `Orders` a direct member of both groups | The conflict is visible, regardless of which declaration a reviewer encounters first. |
| Transfer `Checkout.Client` to another group | Its Component ID stays the same. No publishing decision follows from the transfer. |

## GROUP-002

Refines [GROUP-002](../03-requirements/groups.md#group-002) via [shared behavior](../02-architecture/documentation-layout.md): the group holds the single shared obligation; participants link back to it.

TLA+: [RequirementsFor](../../specs/GroupOwnership.tla) → [SharedRequirement](../../verification/CheckGroupOwnership.cfg)

For the [group guarantee](../03-requirements/groups.md#group-002),
suppose `Checkout` promises that an order appears as paid only after
`Billing` has recorded a matching charge.

Starting from either application, find the same requirement, the
acceptance case for a delayed charge and the property in the combined
model. A trace that exposes a paid order before the charge violates the
property. A trace that records the charge first satisfies this ordering.
Neither the client library nor the APM package needs a role in this model.

Run the [joint model fixture](../../tests/test_ownership.py) with the two
participants' specifications in place. Removing a participant from the
search must leave its import unresolved. Changing Billing's charge rule
must change the result. A second module of the same name must not hide
the changed rule.

## GROUP-003

Refines [GROUP-003](../03-requirements/groups.md#group-003) via [Tests](../01-governance/component-classification.md): suite location determines the owner, not the set of exercised components.

TLA+: [OwnedBy](../../specs/GroupOwnership.tla) → [OwnershipAndCoverage](../../verification/CheckGroupOwnership.cfg)

Compare the [ownership and coverage](../03-requirements/groups.md#group-003)
of these test projects.

| Test project | Guarantee under test | Owner | Components exercised |
| --- | --- | --- | --- |
| `Orders.UnitTests` | Order input validation | `Orders` | `Orders` |
| `Orders.IntegrationTests` | The Orders API reports a declined charge correctly | `Orders` | `Orders`, `Billing` |
| `Checkout.EndToEndTests` | The [paid order guarantee](#group-002) | `Checkout` | `Orders`, `Billing` |

Looking up tests owned by `Orders` yields the first two projects.
Looking up tests exercising `Billing` yields the last two. The two
queries must remain distinguishable even when one component has no tests
of its own.

## GROUP-004

Refines [GROUP-004](../03-requirements/groups.md#group-004) via [ReadLocal](../../../scopes/eng/src/Checkout.cs): resolve the nearest boundary before considering the identity of the project.

TLA+: [LocalOwners](../../specs/GroupOwnership.tla) → [NestedScopes](../../verification/CheckGroupOwnership.cfg)

Check [nested ownership](../03-requirements/groups.md#group-004).
Extend the example with an independently supported public library
`Rules` inside `Orders`. Give it a requirement, a model, verification
inputs and a test. Assume no intentional inclusion of test files or
child source in the parent product. Start each case from this example.

| Variation | Expected observation |
| --- | --- |
| List the artifacts owned by each scope | `Rules` owns all four additions. The three original suites keep their owners from [GROUP-003](#group-003). Both components belong directly to `Checkout`. |
| Move the entire `Orders` subtree out of the group | Neither component belongs to a group. Their own artifacts follow them. The paid-order requirement and its suite stay with `Checkout`. Recheck references to participants. |
| Change only `Rules` to private | The library keeps its identity, group and test owner. Its tests still use test rules. |
| Remove the primary project file of `Rules` and keep its tests | Report an unresolved component. Neither `Orders` nor `Checkout` acquires its tests. |
| Add a component named `Checkout` to the group of the same name | A lookup distinguishes tests owned by the component from those owned by the group. |
| Change [MSBuild overrides](../02-architecture/repository-layout.md#msbuild-imports) for the parent library | Check both import chains. Only the library should receive its overrides. Moving the same overrides above its source directory must expose unintended inheritance in the test, helper and child evaluations. |
| Give the parent and child distinct implementations. Add a file to a test and another to the child implementation. | Inspect the parent's compile inputs or package contents. Neither file enters the product through implicit discovery. In the [Python archives](../../tests/test_component_layout.py), check the parent module's bytes as well as its name. |
| Select the tests of the two members at group-relative keys `scopes/Orders` and `scopes/Orders/scopes/Rules` and the group `scopes/Checkout` separately | Each run collects only its own suites. Compare the collected cases, including cases with identical filenames in different scopes. |
| Remove only `scopes/Checkout/scopes/Orders/tests/` | `Orders` has no local suite. A request for its tests must never count the child's tests as the parent's. |
| Move `scopes/Orders/scopes/Rules` from the group map to the standalone map as `scopes/Checkout/scopes/Orders/scopes/Rules` without moving the files | Reject the membership mismatch even though each registration is unique. |
| Register any owner at or below another owner's direct `tests/` | Reject the conflicting boundary. Check the [directory and file lookups](../../../scopes/eng/docs/06-acceptance/first-version.md#catalog-boundaries) separately. The [test and helper registrations](#project-registrations) remain valid. |

Use the [native tool probes](../../verification/component-layout.md) to
check what each tool actually selects. When moving a suite, compare
case names and outcomes before and after, including skipped cases.

## GROUP-005

Refines [GROUP-005](../03-requirements/groups.md#group-005) via [contracts](../../verification/catalog/Catalog.pkl): compare declarations by owner and use, distinguishing missing commitments from private ones.

TLA+: [Audience](../../specs/CatalogReview.tla) → [PerUseAudience](../../verification/CheckCatalogReview.cfg)

Check [discovery and policy selection](../03-requirements/groups.md#group-005).
Start each variation with a private Node.js workspace that explicitly
lists its members and has no independent package entry point. The
group's client exposes a public library and an internal command. Its
application has a registered internal build helper in a separate
subdirectory. Only the client and application have primary projects.

### Discovery

| Variation | Expected observation |
| --- | --- |
| Give the workspace a package name | Keep the two primary registrations and one helper registration. Only the client and application have Component IDs. The workspace only consumes them. |
| Place a scoped Node.js package in a directory named `Client` | The Component ID retains its scope. It contributes no extra group. |
| Remove the application's primary project file but leave the helper | Report the missing file. The helper cannot supply a replacement identity. |
| Give two components the Python project names `order.parser` and `Order_Parser` | Reject the collision after normalization even across different groups. |
| Add an independent component at the top level or inside the application | Register its primary project in the same change. The nested component retains its own ID and tests. |
| Give the helper an independent support commitment without adding a file | Replace the helper registration with a primary project under its own component. Its native name now supplies a Component ID. Retaining both registrations fails. |
| Add an internal build project without registering it | Report the exact file. Its parent and the build that uses it cannot supply the registration. |

### Project registrations

Use the [Orders and Checkout suites](#group-003). Look up each
declaration in both directions, starting from the file and from its
owner. All paths below are relative to the owner.

| Owner | Project Path | Supplies a Component ID? |
| --- | --- | --- |
| Component `Orders` | `src/Orders.csproj` | Yes, `Orders` |
| Component `Orders` | `Rules/Orders.Rules.csproj` | No |
| Component `Orders` | `tests/Orders.UnitTests/Orders.UnitTests.csproj` | No |
| Component `Orders` | `tests/Orders.IntegrationTests/Orders.IntegrationTests.csproj` | No |
| Component `Orders` | `tests/Orders.TestUtilities/Orders.TestUtilities.csproj` | No |
| Group `Checkout` | `tests/Checkout.EndToEndTests/Checkout.EndToEndTests.csproj` | No |

Both Orders suites reference `Orders.TestUtilities`, a library with no
tests of its own. All three declarations appear in one list. Add a
test to the library without moving it or changing its owner. The
catalog and Component IDs stay the same.

The final suite belongs to the group even though it exercises two members.
Dropping any registration leaves an error at that file. Renaming only
the helper and updating its registration leaves the Component ID unchanged.

Use the [CLI acceptance cases](../../../scopes/eng/docs/06-acceptance/first-version.md#eng-002)
for the behavior of a single checkout.

### Support commitments

| Variation | Expected observation |
| --- | --- |
| Change only the client's library audience to private | The client leaves the public library selection. Its command stays private. ID, group, source and test locations stay fixed. |
| Omit the library audience and retain the private command | A policy requiring the library's audience reports missing information. The command and any publishing flags cannot fill that gap. |
| Change only the publication setting | Neither support commitment changes. |

### Comparing revisions

Use the same valid base with a registered client for each variation.

| Candidate revision | Expected observation |
| --- | --- |
| Move the client to another group, preserving its Component ID | Membership changes. The client keeps its ID and tests. No removal is reported. |
| Change only the library audience or a publication flag | No ID is added or removed. |
| Drop the client's registration while keeping its files inside a registered parent | A comparison of complete owner inventories surfaces the missing ID. Discovery still has to account for the remaining manifest. |
| Change only the Component ID | The prior ID disappears and a new one appears. Establish rename intent separately. |
| Fail to read one of the two catalogs or resolve a primary project | The comparison is inconclusive. Do not report all prior components as removed. |
| Successfully resolve an explicitly empty candidate inventory | All prior IDs are absent. The comparison says nothing about whether the removals were intentional. |
