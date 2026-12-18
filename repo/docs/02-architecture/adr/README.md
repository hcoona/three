# Architecture decision records

Use an ADR for a choice whose rationale is likely to matter later. Good
candidates include costly reversals, a tradeoff between viable designs or
a change to a shared boundary. Keep routine fixes and local implementation
details with the code or the relevant design.

## Index

| Record | Decision | Status | Current rule | Harness |
| --- | --- | --- | --- | --- |
| [ADR-0004](0004-package-eng-as-a-dotnet-tool.md) | Package eng as a .NET 11 tool | Accepted | [Distribute eng as a tool](../../../../scopes/eng/docs/03-requirements/first-version.md#eng-003) | [Test: distinguish two installed builds](../../../../scopes/eng/docs/06-acceptance/first-version.md#eng-003) |
| [ADR-0005](0005-keep-tests-with-their-owner.md) | Keep tests with their owner | Accepted | [Keep tests with the owner](../documentation-layout.md#components-and-tests) | [Test: isolate parent, child and group inputs](../../06-acceptance/groups.md#group-004) |
| [ADR-0006](0006-select-the-initial-ecosystem-toolchains.md) | Select the initial ecosystem toolchains | Accepted | [Select ecosystem defaults](../../01-governance/repository-checks.md#ecosystem-defaults) | [Review: find a missed role-specific diagnostic](../../06-acceptance/ci.md#ci-001) |
| [ADR-0009](0009-distinguish-groups-components-and-projects.md) | Distinguish groups, components and projects | Accepted | [Register components, groups and projects](../repository-layout.md#registration) | [Test: reject a missing primary or helper](../../06-acceptance/groups.md#group-005) |
| [ADR-0010](0010-evolve-the-catalog-and-eng-together.md) | Evolve the catalog and eng together | Accepted | [Change the catalog and reader together](../../../../scopes/eng/docs/04-contracts/execution.md#repository-checks) | [Test: reject a stale reader](../../../../scopes/eng/docs/06-acceptance/first-version.md#eng-004) |
| [ADR-0011](0011-compare-original-inputs-from-a-trusted-revision.md) | Compare original inputs from a trusted revision | Proposed | — | — |
| [ADR-0012](0012-review-verification-changes-independently.md) | Review verification changes independently | Accepted | [Review changes to criteria and checks](../../01-governance/repository-checks.md#reviewing-changes-to-checks) | [Review: find a removed guarantee despite green CI](../../06-acceptance/ci.md#ci-001) |
| [ADR-0013](0013-separate-joint-contracts-from-groups.md) | Separate joint contracts from membership groups | Accepted | [Reserve membership for groups](../../03-requirements/joint-contracts.md#joint-001) | [Test: reject members and invalid references](../../06-acceptance/joint-contracts.md#joint-001) |
| [ADR-0014](0014-engineering-authority.md) | Centralize engineering policy interpretation in eng | Accepted | [Separate callers and authority](../engineering-platform.md#where-to-add-behavior) | [Test: block a second script command surface](../../06-acceptance/engineering-platform.md#platform-001) |
| [ADR-0015](0015-use-recursive-scope-slots.md) | Use recursive scope slots and a repository asset directory | Accepted | [Place direct children and repository assets](../repository-layout.md#physical-layout) | [Test: reject a synchronized classification layer](../../06-acceptance/layout.md#layout-001) |

<details>
<summary>Superseded decisions</summary>

| Record | Decision | Status |
| --- | --- | --- |
| [ADR-0001](0001-locate-tests-by-project-id.md) | Locate tests by native Project ID | Superseded |
| [ADR-0002](0002-group-source-by-visibility-and-kind.md) | Group source projects by visibility and kind | Superseded |
| [ADR-0003](0003-use-native-project-identities.md) | Use native project identities | Superseded |
| [ADR-0007](0007-register-governed-projects-in-pkl.md) | Register governed projects in Pkl | Superseded |
| [ADR-0008](0008-register-native-projects-with-their-owners.md) | Register native projects with their owners | Superseded |

</details>

## Writing a record

1. Choose the [owning scope](../documentation-layout.md) and link to the
   record from affected components or groups.
2. Copy the [shared template](0000-template.md) into that scope's ADR
   directory as `NNNN-short-title.md`. Use the next unused local number,
   starting at `0001`. Reserve `0000` for the template. Resolve concurrent
   numbering collisions before merging and keep published numbers stable.
3. Fill in the template using the [source attribution rules](../../01-governance/traceability.md#recording-the-basis-for-a-decision).
4. Add the link, title and initial status to the local index. For an
   accepted record, add one representative current rule and one harness
   link in that row. Both are relative Markdown links to headings.
   Point the second at an acceptance ID. Label it `Test:` or `Review:`
   and name the discriminating case. A `Test:` target needs a named
   automated route in that owner's index, not just a heading or a
   manual obligation. A `Review:` label never asserts execution.
   Cover all obligations and limits in `Confirmation`. See [accepted constraints](../../01-governance/document-governance.md#constraints-for-accepted-decisions).
   Leave the two cells as dashes for proposals. Historical entries need
   no current links.

## Revisiting a choice

Apply the [decision lifecycle](../../01-governance/document-governance.md#maintaining-decisions-and-current-rules).
The ADR owns its status. Update its index entry in the same change.

## Design references

The index and workflow draw on
[Helix's ADR guide](https://github.com/jm424/helix/blob/82600879ce026c967eada162b9380021270009f5/docs/adr/README.md)
and [template](https://github.com/jm424/helix/blob/82600879ce026c967eada162b9380021270009f5/docs/adr/0000-template.md).
The [MADR template](https://github.com/adr/madr/blob/4.0.0/template/adr-template.md)
informed the decision drivers and confirmation sections.
