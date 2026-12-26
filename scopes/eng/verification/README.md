# Catalog ownership checks

[CatalogOwnership](../specs/CatalogOwnership.tla) describes discovery,
verification and lookups on one stable checkout. [ContextPaths](../specs/ContextPaths.tla)
applies ownership to path queries. See the [pytest parameters](../../../repo/tests/test_ownership.py)
for each configuration's expected state count or violation.

## Verified scope view

[ENG-005](../docs/06-acceptance/scopes.md#eng-005) compares
[48 projections](ScopeViewOracle.tla) against the real CLI. The cases
vary status, opt-in and three direct suites. For the two [negative
controls](../tests/test_eng_cli.py), require an initial-state violation of
`ExactView`. See the [projection design](../docs/05-design/scopes.md)
and [CLI contract](../docs/04-contracts/scopes.md).

## Scope tree

[ENG-006](../docs/06-acceptance/scopes.md#eng-006) uses
[ScopeTreeOracle](ScopeTreeOracle.tla) to vary grouping, nesting, helper
presence, audience and participation independently. Require 32 states and
all 32 distinct inputs in the [CLI comparison](../tests/test_scope_tree.py).
[FlattenMembers](FlattenMembers.cfg) substitutes the direct group for the
parent. [CountDescendants](CountDescendants.cfg) gives an ancestor the
projects of its descendants. Both must violate `ExactRelations` in an
initial state. This is a projection after successful verification, not
a rule selecting a physical layout or validating the completeness of Git.

## Guidance oracle

[ENG-001](../docs/03-requirements/first-version.md#guidance) names
`Lookup` as the observation. [The fixture](GuidanceOracle.tla) selects six
queries in a group, parent and nested child, with local rules and suite
readmes independently present or absent. The [configuration](GuidanceOracle.cfg)
checks the original owner and guidance laws before recording observations.
Rows encode the 1-based query, two flags, owner location, README bit and
ordered instruction locations. Compare the complete 24-row input product
with the [real CLI](../tests/test_eng_cli.py), including the detour through
`docs/..` and the non-suite `tests-old`. Missing or repeated rows cannot
satisfy the comparison. Reversing either the modeled chain or the C#
ancestor enumeration must fail. These snapshots supplement rather than
replace the failure and ambiguity cases below.

## Path queries

[CheckPaths](CheckPaths.tla) applies [ENG-001](../docs/03-requirements/first-version.md#path-boundaries)
to files and directories under `Checkout`, `Orders` and `Rules`. Paths
are sequences of directory and file names. The example rows supply
independent expectations for each query. Instruction locations denote
the directories containing `AGENTS.md`. A test root or suite README
is represented by its owner's directory. The `tests` segment in the
path and placement models denotes the resolved local suite, not a check
that the disk uses lowercase. Whether `Tests` denotes that suite or a
distinct sibling is a host observation. [BoundaryTests](../tests/Eng.Tests/BoundaryTests.cs)
exercises both interpretations and checks the spelling in the reply.

| Property | Deliberate error the check must catch |
| --- | --- |
| `BlockedPaths` withholds the answer for an unavailable path. | [CheckLeafOnly](CheckLeafOnly.cfg) overlooks a blocked ancestor. [DropVisited](DropVisited.cfg) loses a blocked directory when simplifying `..`. |
| `NearestOwner` checks the local owner and test root. | [SkipInvalidChild](SkipInvalidChild.cfg) drops a broken or disputed child before locating the boundary. |
| `InheritedGuidance` checks instruction order and the applicable suite README. | [ReverseGuidance](ReverseGuidance.cfg) puts child rules first. [AlwaysShowReadme](AlwaysShowReadme.cfg) adds suite guidance to source queries. |

The [configuration](CheckPaths.cfg) varies the query, child registration,
local suites, directory or leaf obstructions, instructions and READMEs.
It takes visited directories, blocked segments and authored guidance as
observations. It does not resolve raw paths or classify files. Use the
[path scenarios](../docs/06-acceptance/first-version.md#path-boundaries)
to check those observations in the CLI.

### Filesystem observations

Use a disposable checkout with `Orders/Rules/owner.txt` and a second
`owner.txt` outside the checkout. Give the files different contents.
Point `Orders/alias` at each containing directory in turn. Inspect the
alias and its leaf with [.NET LinkTarget](https://learn.microsoft.com/en-us/dotnet/api/system.io.filesysteminfo.linktarget)
and compare the [absolute path](https://learn.microsoft.com/en-us/dotnet/api/system.io.path.getfullpath)
with the file actually read.

With SDK 11.0.101, a directory symlink in WSL and a junction on Windows
gave the same result. Both leaf paths still read as `Orders/alias/owner.txt`
relative to the checkout. Only the directory reported a link target.
Reading the leaf returned the child's or the outside file's contents.

Add `Orders/owner.txt` and compare `Path.GetFullPath` for
`Orders/alias/../owner.txt` and `Orders/missing/../owner.txt` with the
ordinary `Orders/Rules/../owner.txt`. Both hosts produced the same path
for all three inputs. The simplified path alone lost the distinction.
Looking up `orders` for `Orders` succeeded on the Windows volume and
failed in the WSL filesystem.

As a separate control in WSL, put `Orders.csproj` in the outside
directory. The [catalog schema](../../../repo/verification/catalog/Catalog.pkl)
accepted `alias/Orders.csproj` as the primary project of `Orders`. Rendering a
relative string cannot establish where the file resides.

## Case collisions

[CheckCollisions](CheckCollisions.tla) checks [case collisions](../docs/06-acceptance/first-version.md#case-collisions)
by varying the second component's root and ID and the first owner's kind.
The [configuration](CheckCollisions.cfg) supplies comparison keys separately
from the spelling on disk. `UniqueClaims`
checks verification and both affected lookups, keeping a third owner
available. [CompareRootSpelling](CompareRootSpelling.cfg) and
[CompareIdSpelling](CompareIdSpelling.cfg) each use an exact comparison
and miss a conflict. Constructing keys from real paths and native names
remains an acceptance check.

## Catalog boundaries

[CheckBoundaries](CheckBoundaries.tla) varies the declared group
independently of the physical directory. The [configuration](CheckBoundaries.cfg)
varies placement, paths and the discovery verdict. The
[CLI cases](../docs/06-acceptance/first-version.md#catalog-boundaries)
check the same rules starting from catalog files.

| Property | Deliberate error the check must catch |
| --- | --- |
| `CatalogAgreement` checks membership, conflicting roots and the affected lookups. | [IgnoreMembership](IgnoreMembership.cfg) lets a child escape its group. [AllowSuiteRoots](AllowSuiteRoots.cfg) allows a second owner at the test root. [AllowSuiteChildren](AllowSuiteChildren.cfg) allows one deeper in the suite. |
| `SuiteRoundTrip` checks the parent's answer, the directory and its README, including guidance outside a conflicting child. | [AdvertiseClash](AdvertiseClash.cfg) advertises a conflicting test directory. |

## Test locations

[CheckTestLocations](CheckTestLocations.tla) checks [local test roots](../docs/03-requirements/first-version.md#test-locations)
independently of the files inside them. The same `Support.csproj` can
describe a helper or explicitly declare a test project.

| Property | Deliberate error the check must catch |
| --- | --- |
| `ExactLocations` checks direct test roots and the declaration lookup. | [EveryDirectory](EveryDirectory.cfg) promotes data directories. [RequireRunner](RequireRunner.cfg) misses a manual suite. [AcceptMisplaced](AcceptMisplaced.cfg) accepts a misplaced test project. |
| `TestVerdict` compares verification with explicit declarations. | [GuessFromName](GuessFromName.cfg) treats a filename as a test declaration. |
| `OrdinaryPaths` checks the named file, sibling data and a nested component. | [HideSiblings](HideSiblings.cfg) blocks a query because of a nearby filename. |

The [configuration](CheckTestLocations.cfg) varies location, contents,
child registration (valid, invalid or absent) and discovery verdict.
The model assumes project declarations have been recognized.
Check real files with the [placement cases](../docs/06-acceptance/first-version.md#test-locations).

## Candidate evidence

[CheckEvidence](CheckEvidence.tla) starts with a file that exists.
The [configuration](CheckEvidence.cfg) varies registration and four
observations. The manifest can be usable, meet the [native criteria](../docs/03-requirements/first-version.md#project-declarations)
for a declaration, have independent evidence of project use and configure
shared tools. A package with exports at a workspace root can have both
`declaration` and `configuration` set.

The model takes a valid lock's [deployment records](../docs/03-requirements/first-version.md#copies-and-fixtures)
as a map from project-relative file paths to recorded digests. Cases
vary which paths have records, change the contents or drop either or
both digests. A `.csproj` under `tests/fixtures/` has no record.

| Property | Deliberate error the check must catch |
| --- | --- |
| `ExactOrigin` requires the exact path and two matching, known digests. | [TrustSameContent](TrustSameContent.cfg) accepts a record for a different path. [IgnoreDrift](IgnoreDrift.cfg) disregards changed contents. [TrustEmptyDigests](TrustEmptyDigests.cfg) treats two unavailable digests as proof of a match. |
| `FindingsMatchEvidence` classifies the file independently of registration and checks the verdict in both directions. | [TrustFixturePath](TrustFixturePath.cfg) exempts a candidate by directory. [TrustConfiguration](TrustConfiguration.cfg) hides a project that also configures tools. [TrustCopiedName](TrustCopiedName.cfg) counts a declaration in a copy. [GuessFromCatalog](GuessFromCatalog.cfg) accepts uncertain evidence when a registration exists. |
| `LookupNeedsEvidence` withholds the owner for an unresolved file. | [ReturnUnresolved](ReturnUnresolved.cfg) returns the registration despite uncertainty. |
| `SeparateAbsence` distinguishes a present file from a second, missing one on a complete scan. | [SuppressMissing](SuppressMissing.cfg) hides the missing file when the first file is unresolved. |

These checks exercise the [outcomes](../docs/03-requirements/first-version.md#discovery)
given the observations. The [native probes](native-discovery.md) and
[acceptance cases](../docs/06-acceptance/first-version.md#candidate-evidence)
cover how real files can supply or contradict the evidence. The
[APM probe](native-discovery.md#apm) checks native ownership validation
separately. After a frozen install, [`test_deployment_records`](../tests/test_eng_cli.py)
runs the CLI without APM on the search path. It checks [path and digest matching](../docs/06-acceptance/first-version.md#deployment-records)
through [`Deployments.Match`](../src/Deployments.cs). A direct query detects
an edited copy even when Git ignores it. Tracking the manifest brings
it into the inventory. An identical bundle at an unrecorded path still
needs registration.

Reviewers check fixture use. The [MSBuild test](../../../repo/verification/component-layout.md#shared-properties-and-package-versions)
exercises a template outside the candidate filename patterns.

## Checkout inventory

[CheckInventory](CheckInventory.tla) supplies the
[discovery model](#declaration-discovery) with names and working file
observations through [CheckoutInventory](../specs/CheckoutInventory.tla).
The [configuration](CheckInventory.cfg) varies the source of a name
(tracked, new or ignored), file evidence, registration and coverage.
A separate deleted helper tests when a known absence can be reported.
The model takes names after host resolution. [InventoryTests](../tests/Eng.Tests/InventoryTests.cs)
checks that stale Git spelling does not add a second claim for one working file.

| Property | Deliberate error the check must catch |
| --- | --- |
| `CurrentFile` checks findings at the candidate path. | [SkipAdditions](SkipAdditions.cfg) misses local projects. [SkipIgnoredClaims](SkipIgnoredClaims.cfg) loses an explicit registration. [TrustListing](TrustListing.cfg) counts an absent file as present. |
| `ScanCoverage` gates missing-file findings on enumeration. | [TrustExitCode](TrustExitCode.cfg) ignores an uncovered directory. [SkipUnseen](SkipUnseen.cfg) overlooks a required path without an observation. |

Run `mise exec -- uv run --locked pytest scopes/eng/tests/test_checkout.py`.
The [Git probes](../tests/test_checkout.py) compare a listing
from a subdirectory with one from the root and distinguish staged names
and contents from working files. The permission and symlink controls
use POSIX facilities.

In WSL with Git 2.53.0, the [listing command](../docs/04-contracts/checkout-access.md#candidate-inventory)
returned zero and warned on stderr when a mode-000 directory hid a
new package. It also retained a tracked path after its parent became
a symlink. The [acceptance checks](../docs/06-acceptance/first-version.md#checkout-inventory)
require the CLI to detect incomplete enumeration and check the path
before reading, independently of Git's exact diagnostics.

## Declaration discovery

[CheckDiscovery](CheckDiscovery.tla) fixes the primary project for Orders.
It varies the presence of a nested declaration, a standalone package,
a component test and a group test. The nested file can be a helper or
the primary project of an independent child. Two invalid claims on
the group suite come from a participant and from a component whose
ID matches the Group Path. Only the owner type distinguishes the
latter claim from the group's own registration.

| Property | Deliberate error the check must catch |
| --- | --- |
| [ENG-002](../docs/03-requirements/first-version.md#discovery) · `ExactFindings` identifies unregistered, conflicting, misplaced and missing files. | [AssumeMissing](AssumeMissing.cfg) treats unseen files as deleted after a partial scan. [IgnoreOwnerType](IgnoreOwnerType.cfg) confuses group `Checkout` with component `Checkout`. |
| `AllDeclarationsAccountedFor` checks both directions. Each project needs exactly one registration with the right owner. Every registration needs a project. | [TrustParent](TrustParent.cfg) hides an unregistered child. [TreatTestsAsFixtures](TreatTestsAsFixtures.cfg) exempts test projects. [RequireRegistrationForAll](RequireRegistrationForAll.cfg) requires registration for configuration or installed copies. |
| [ENG-001](../docs/06-acceptance/first-version.md#project-ownership) · `ExactRegistration` selects the file, its owner and whether it supplies a Component ID. | [TrustParticipant](TrustParticipant.cfg) accepts the group's suite under a member. |
| [Local lookup](../docs/02-architecture/ownership.md#where-the-commands-diverge) · `LocalRegistration` checks that observing just one file and its claims gives the same registration as a wider scan with the same boundary. | [RequireCleanInventory](RequireCleanInventory.cfg) suppresses a valid registration when the wider scan is incomplete or finds an unrelated defect. |
| `OnlyPrimaryProjects` selects candidates for Component ID resolution. | [AllProjectsAsPrimary](AllProjectsAsPrimary.cfg) gives every additional project an independent ID. |

The [configuration](CheckDiscovery.cfg) varies observed files, claims,
configuration and deployment evidence, and scan completeness. It assumes
local boundaries and file classifications, not which projects run tests.
The [checkout probes](../../../repo/verification/catalog/README.md#probe-for-missed-registrations)
and [CLI scenarios](../docs/06-acceptance/first-version.md#discovery)
address the gap between these inputs and real files.

## Catalog inputs

[CatalogInputs](../specs/CatalogInputs.tla) connects
[export conformance](../docs/04-contracts/catalog-evaluation.md)
and [project inspection](../docs/04-contracts/project-inspection.md)
to the `complete` input of [ownership resolution](#ownership-and-verification).
[CheckInputs](CheckInputs.tla) holds the first primary project valid,
varies the second and adds a helper. It also checks an empty inventory.

| Property | Deliberate error the check must catch |
| --- | --- |
| `EmptyInventory` requires a valid result even with zero claims. | [IgnoreEvaluatorFailure](IgnoreEvaluatorFailure.cfg) accepts output after a failed exit. [IgnoreDocumentBoundary](IgnoreDocumentBoundary.cfg) accepts incomplete or multiple documents. [TrustMalformedExport](TrustMalformedExport.cfg) skips schema checks. |
| `LookupEvidence` checks both owners with distinct, competing, absent, invalid, unreadable and unobserved primary declarations. | [AssumeNoIdentity](AssumeNoIdentity.cfg) treats an unknown claim as harmless. [RequireEveryProject](RequireEveryProject.cfg) requires observations about an unrelated helper for ordinary lookups. |
| `VerificationEvidence` requires a usable result, unique identities, a readable helper and a complete scan. | [TrustPartialScan](TrustPartialScan.cfg) grants a pass before enumeration finishes. |

The [configuration](CheckInputs.cfg) varies evaluator success, document
completeness and schema conformance independently of primary, helper and
scan outcomes. The [Pkl tests](../../../repo/verification/catalog/README.md#typed-export)
and [.NET probes](catalog-inputs.md) exercise specific observations
outside the model.

## Ownership and verification

[CheckOwnership](CheckOwnership.tla) varies registrations with typed IDs,
test roots and two independent facts. `covered` represents the discovery
verdict above. `complete` means all potential registered claims are known.
A failed read that might hide a claim makes the latter false. A known
missing or invalid primary project contributes an empty ID. These distinctions
determine the [lookup outcomes](../docs/03-requirements/first-version.md#lookup-outcomes).

| Requirement | Invariant | Deliberate error the check must catch |
| --- | --- | --- |
| [ENG-001 · Incomplete catalog](../docs/03-requirements/first-version.md#eng-001) | `NoFalseOwner` forbids a positive answer on partial input. | [TrustPartialCatalog](TrustPartialCatalog.cfg) assumes observed owners are globally unique. |
| [ENG-002 · Incomplete catalog](../docs/03-requirements/first-version.md#eng-002) | `VerificationMatchesRules` rejects unverifiable checkouts. | [AcceptUnreadableCatalog](AcceptUnreadableCatalog.cfg) accepts an empty set of observations after a read failure. |
| [ENG-002 · Discovery](../docs/03-requirements/first-version.md#discovery) | `VerificationMatchesRules` requires the discovery check to pass. | [IgnoreDiscovery](IgnoreDiscovery.cfg) accepts the registered claims despite a failed discovery check. |
| [ENG-001](../docs/03-requirements/first-version.md#eng-001) | `NoFalseOwner` requires a unique root, a resolved identity and a single claim on that identity. | [MatchPathAsId](MatchPathAsId.cfg) uses a matching ID instead of an actual registration at the queried root. |
| [ENG-002](../docs/03-requirements/first-version.md#eng-002) | `VerificationMatchesRules` compares the verdict with the registration and test facts. | [PerRootConflicts](PerRootConflicts.cfg) misses IDs shared across roots. [IgnoreMissingPrimary](IgnoreMissingPrimary.cfg) accepts an unresolved primary project. [RequireTests](RequireTests.cfg) rejects an owner with no suite. |
| [Paired lookups](../docs/06-acceptance/first-version.md#eng-001) | `PairedLookups` requires each unambiguous owner to remain discoverable, with or without tests, even when verification fails elsewhere. | [HideTestRoots](HideTestRoots.cfg) omits a suite. [RejectOnMissingPrimary](RejectOnMissingPrimary.cfg) hides a valid owner when another primary project is missing. |
| [Local answer and checkout verdict](../docs/06-acceptance/first-version.md#local-answer-and-checkout-verdict) | `LocalAnswer` depends on identity claims and the requested test root. | [RequireCleanScan](RequireCleanScan.cfg) refuses a valid answer when discovery fails elsewhere. |

### Coverage

Two components can be absent, have unresolved IDs or claim `Checkout`
or `@example/client` at different roots. The optional group `Checkout`
can share a name with a component, but not a root. Test locations,
identity evidence (`complete`) and discovery (`covered`) vary independently.

A test root represents a recognized suite location. A directory named
`tests` outside an owner supplies no such fact by itself.
The [group model](../../../repo/verification/README.md#groups) covers
direct membership and participants. The [path model](#path-queries)
selects a boundary for this ownership check. Resolving native names,
identifying copies, handling read failures and reporting specific
diagnostics still need [acceptance checks](../docs/06-acceptance/first-version.md).
The [revision comparison](../../../repo/verification/README.md#catalog-review)
checks a separate review activity. [ENG-003](../docs/06-acceptance/first-version.md#eng-003)
requires observations of the real installed tool outside this model.

## Command protocol

[CheckProtocol](CheckProtocol.tla) compares the [L5 interactions](../docs/02-architecture/command-protocol.md)
with expected answers written directly from each case. The checks specify
both required export observations independently of the protocol.

| Property | Deliberate error the check must catch |
| --- | --- |
| `NoEarlyResult` waits for both export observations and the required inspection steps. | [TrustDocument](TrustDocument.cfg) omits the evaluator exit from the required steps. |
| `ScopedWork` limits inspection to the selected command after a successful export. | [ScanDuringLookup](ScanDuringLookup.cfg) requests a checkout inventory for a local query. |
| `ExactReply` checks ownership, project details, local suite, verification findings, status and exit as applicable. | [AcceptEnclosingOwner](AcceptEnclosingOwner.cfg) borrows an owner for an unregistered file. [PromoteHelper](PromoteHelper.cfg) marks an additional project as primary. [IgnorePlacement](IgnorePlacement.cfg) omits explicit test placement. |
| `Refines` permits a single visible transition to the expected reply. | [RepeatOutput](RepeatOutput.cfg) emits a second result. |
| `Completion` checks progress under the stated fairness assumption. | [Stall](Stall.cfg) leaves the request pending forever without emitting an incorrect result. TLC must find a stuttering counterexample. |

The [configuration](CheckProtocol.cfg) pairs each command and query type
with export outcomes, a competing primary, manifest and directory evidence
and scan results. A rejected export ends the call before inspection.

[CheckLocal](CheckLocal.tla) varies deployment and suite evidence with a
readable or unreadable competing primary. Independent use is varied for a
deployed manifest and an ordinary copy. The [configuration](CheckLocal.cfg)
also queries `tests/Unit.csproj` under a group and a member both called
`Checkout`. [AlwaysComponent](AlwaysComponent.cfg) drops the group type.
[OnlyManifests](OnlyManifests.cfg) loses the [deployment evidence](../docs/06-acceptance/first-version.md#deployment-records)
for an ordinary file. [IgnoreReadError](IgnoreReadError.cfg) converts
an unreadable route into a prohibited one. [SkipMissingSuite](SkipMissingSuite.cfg)
drops a conflicting child when its parent's test tree is absent.
Each must violate `ExactReply`.

The model assumes fixed observations and checks the semantic result.
[Path queries](#path-queries) check guidance separately. The
[process scenarios](../docs/06-acceptance/first-version.md#catalog-evaluation)
cover actual I/O, document boundaries and diagnostics.

## Command results

[CommandResults](../specs/CommandResults.tla) maps established answers
and the [discovery report](#declaration-discovery) to [outcomes](../docs/04-contracts/command-results.md).
[CheckResults](CheckResults.tla) varies the catalog, query, local context,
scan completeness and unrelated findings. The optional test directory
and a registered group without projects can each be present, absent,
prohibited, unreadable or unobserved. The [ordinary configuration](CheckResults.cfg)
checks the usable suite and the exact [invalid and unknown paths](../docs/04-contracts/checkout-access.md#directory-evidence)
with `DirectoryEvidence`.

| Property | Deliberate error the check must catch |
| --- | --- |
| `LocalResult` preserves an established local answer and distinguishes an incomplete one. | [DropPartial](DropPartial.cfg) drops the known owner. [HideGap](HideGap.cfg) hides missing context. [DemandOwner](DemandOwner.cfg) rejects a valid non-owner role. [GateLookup](GateLookup.cfg) requires a clean scan for a local answer. |
| `WholeResult` distinguishes missing, prohibited and unreadable directories. | [AcceptLinkedSuite](AcceptLinkedSuite.cfg) and [HideDirectoryGap](HideDirectoryGap.cfg) mistake a link or read error for an absent suite. [AssumeGroupRoot](AssumeGroupRoot.cfg) invents a missing directory. |
| `WholeResult` reports gaps even with known violations. | [PreferDefect](PreferDefect.cfg) reports a conclusive rejection while evidence is incomplete. |
| `RetainFindings` carries the report through partial enumeration and withholds it after a failed export. | [DiscardPartial](DiscardPartial.cfg) loses known findings on a scan gap. |
| `ProcessExit` permits exit zero only for complete, successful results. | [PassIncomplete](PassIncomplete.cfg) signals success on an incomplete result. |

The cases assume path, role and guidance observations. They check
outcomes before serialization. Test JSON, diagnostic details, stream
separation and actual exit codes with the [CLI cases](../docs/06-acceptance/first-version.md#command-results).

## Impact and planning

[ImpactOracle](ImpactOracle.tla) checks [ENG-009](../docs/06-acceptance/planning.md#eng-009)
over seven owners, eleven edits and three prior-observation states.
[Compare](../tests/test_impact.py) all 33 answers. The [model](../specs/ChangeImpact.tla)
reuses trace references, enclosure and [ID comparison](../../../repo/specs/CatalogReview.tla).
[Omitting relations](SkipRelations.cfg), [trusting a failed prior](TrustPrior.cfg)
and [selecting only affected roots](OnlyAffected.cfg) violate `ExactPlan`.
[PlanConsumers](PlanConsumers.cfg) adds the plan to the one-build handoff
(1,878 states) without replacing the smaller cases. The model assumes
observed paths, roles and declarations. Exercise malformed Git input,
actual revision differences, installations and the
[attempt protocol](../../../repo/verification/README.md#verification-planning)
outside that assumption.

## Trace qualification

[TraceOracle](TraceOracle.tla) exercises [ENG-008](../docs/06-acceptance/trace.md#eng-008)
with the same local IDs in six scopes. Eight suite choices, four links
and five requests (including a secondary basis link) yield 160 states,
70 accepted. [Replay](../tests/test_trace.py)
the rows through real Git, Pkl, the declaration adapter and the CLI.
`ExactTrace` rejects [bare IDs](UnqualifiedId.cfg), [proposed rules](AcceptProposal.cfg),
[borrowed suites](BorrowPeer.cfg), [unrelated guides](InheritParticipants.cfg)
and [lost reverse references](DropReverse.cfg). The model assumes complete
file observations. The [native tests](../tests/Eng.Tests/TraceTests.cs)
cover incomplete and failed process inputs separately.

## One job build

[CheckJobTool](CheckJobTool.tla) applies [ENG-004](../docs/06-acceptance/first-version.md#eng-004)
to the shared workers of a single attempt. `Prepare` fixes the build
outcome. Each `Observe` tests one worker's path and payload against that
selection using `SelectBuild` and `MayAnswer`. Only a ready build with
both observations matching can authorize both consumers. A missing worker
has no authorization. Check the failure cases even when the build left
files behind. The two observations may arrive in either order. The 78 states cover
three build outcomes, each with a pre-build state and 25 pairs of
pending, matching, changed, relocated or missing observations.
[TraceConsumers](TraceConsumers.cfg) adds the full job's trace consumer
before the worker suites. Its 378 states include all observation orders,
not just the driver's order, with the same three invariants.

[Rebuilding](RebuildForWorker.cfg) violates `OneBuild`. [Accepting the
same path after a payload change](TrustJobPath.cfg) violates
`ExactHandoff`. For [CI-002](../../../repo/docs/06-acceptance/ci.md#ci-002),
`ExactExit` distinguishes an unsuccessful process from a successful
one with unavailable output. [Dropping the latter exit](ForgetBuildExit.cfg)
violates the invariant. The exit is determined by the build outcome,
so recording it does not change the state count. No code is recorded
before preparation. These are bounded safety checks. The model assumes
a stable checkout and trusted private storage during each use; it does
not prove process completion, arbitrary build determinism or matching
of a preinstalled executable. See the [CI handoff tests](../../../repo/tests/test_ci.py).

## Checkout execution

[CheckoutExecution](../specs/CheckoutExecution.tla) separates the
[ENG-004](../docs/03-requirements/first-version.md#eng-004) checks for a
reusable tool and for the files it reads. [CheckExecution](CheckExecution.tla)
uses a rule and a dependency to represent effective CLI inputs. Two
commits can require the same tool. Two edits at one commit can require
different tools.

| Property | Deliberate error the check must catch |
| --- | --- |
| `ExactBuild` accepts an available matching tool. | [RequireRevision](RequireRevision.cfg) and [RequireWorktree](RequireWorktree.cfg) reject reuse across commits or worktrees. [RequireLocal](RequireLocal.cfg) rejects a matching installation. |
| `ExactBuild` rejects mismatched or unknown inputs. | [ReuseDirty](ReuseDirty.cfg) equates different uncommitted edits. [IgnoreDependency](IgnoreDependency.cfg) overlooks a dependency change. [TrustUnknown](TrustUnknown.cfg) assumes a match without evidence. |
| `ExactBuild` requires a successful build with an available output. | [FallBackToInstalled](FallBackToInstalled.cfg) substitutes an installation after failure. [AssumeOutput](AssumeOutput.cfg) trusts the exit code alone. |
| `OneCheckout` requires the selected executable to read the requested checkout. | [IgnoreWorktree](IgnoreWorktree.cfg), [IgnoreRevision](IgnoreRevision.cfg) and [MixCheckouts](MixCheckouts.cfg) accept files from elsewhere. [TrustPath](TrustPath.cfg) accepts a different executable. |

The [configuration](CheckExecution.cfg) varies the requested checkout,
build origin and observed checkout independently. It compares worktrees,
revisions and local edits, including changes to business code, registrations
and dependencies. Build status, artifact type and launch outcome vary too.

The model assumes accurate evidence and a stable checkout. It checks
which executable is usable. It does not discover build inputs, count
builds or establish [ownership](#catalog-inputs).

### Execution probe

Run `mise exec -- uv run --locked pytest scopes/eng/tests/test_eng_delivery.py`.
The [tests](../tests/test_eng_delivery.py) use a local package
source and temporary Git worktrees. The first installation of `eng`
comes from the checkout itself. The edited producer uses a
[working copy](../../../repo/tests/worktrees.py) that includes nested
sources, shared build configuration and non-ignored additions. The copy
omits original inputs, ignored build outputs and Git metadata; it does
not establish a match for builds that depend on those inputs.

`test_installed_eng` compares the installed CLI libraries with the package. Both commands use one installation across a registration
change and two worktrees at one commit. Breaking and repairing the catalog
in one worktree affects only that worktree.

For a control, the Python name `Order.Tools` conflicts with a Node.js
component named `order-tools`. Both commands report `identity-conflict`.
An uncommitted edit to [Python normalization](../src/ProjectInspector.cs)
preserves source size and modification time. A second installation at
the same version now returns `order_tools` and passes verification.
After restoring the original rule, the first installation again reports
the conflict in both commands. The changed rule exists only in the test checkout.

The other tests use disposable tools to expose execution details
that the [CLI results](../docs/04-contracts/command-results.md) omit.

- `test_installed_reader_across_commits` installs [one reader](../tests/fixtures/ReadCatalog.cs.in)
  and removes the SDK command from its search path. Both argument lists
  must produce the same module ID throughout. The reader runs the
  [typed export](../../../repo/verification/catalog/README.md#typed-export) each
  time. Adding an Orders project leaves the exported keys unchanged.
  Registering it adds a key. Switching back removes it. Local edits
  and an evaluation failure affect only their own worktree.
- `test_checkout_with_an_older_installation` leaves A on the search path.
  An uncommitted B with the same file size and modification time must
  run directly and from a separate installation at version `0.1.0`.
  The probe reports the executing assembly path. Compare its bytes
  with `Probe.dll` in the corresponding package on each installed run.
  A must remain usable. A compiler error must stop the build.
- `test_revision_and_worktree_selection` reuses a direct build at a
  detached candidate revision. Different local rule edits in the two
  worktrees require different results. Returning to the first worktree
  reuses its earlier build.

In a separate WSL control with SDK 11.0.101, [`dotnet run`](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-run)
first built A. After the same-size edit with restored modification
time, both a normal run and a run with `--no-cache` still printed A.
Reusing an artifacts directory also returned A. A fresh artifacts
directory produced B. The test requires the correct result from a
fresh build without depending on the stale behavior of that SDK.

To check launcher identity in WSL with SDK 11.0.101, install two
builds of the same tool at version `1.0.0` into separate empty
directories. Change only a C# source file. In a probe with TOML and
YAML dependencies, both `eng` launchers had the same SHA-256 digest.
The installed `eng.dll` files differed and each run printed the
module ID of its corresponding direct build. The automated check
above compares the assemblies regardless of how the SDK creates
launchers.

These delivery probes choose the executable explicitly. For automatic
selection see the [repository oracle and launcher tests](../../../repo/verification/README.md#checkout-bootstrap).
The [CI handoff](#one-job-build) has a separate lifetime.

## Run from the repository root

Run the [ownership checks](../../../repo/verification/README.md#run-from-the-repository-root).
To inspect one counterexample, run this command from `scopes/eng/verification/`.

```sh
mise exec -- java -XX:+UseParallelGC -DTLA-Library=../specs \
    -cp "$(mise where github:tlaplus/tlaplus)/tla2tools.jar" tlc2.TLC \
    -config MatchPathAsId.cfg CheckOwnership.tla
```

## Worker batches

[WorkerBatch](../specs/WorkerBatch.tla) extends the repository's
[handoff](../../../repo/specs/WorkerHandoff.tla). The [oracle](WorkerOracle.tla)
explores three assignments in 12 scenarios (876 states) with weakly
fair progress. Five local steps abstract collection, phase evidence,
terminal session, OS completion and stream drainage, including observed
loss. Compare published failures, gaps and completion with the
[worker cases](../tests/test_execution.py). The real adapter can
complete a smaller batch without the independent lane or execute a
single isolated project. Neither adds concurrency.

IgnoreInvocation, SkipFinish and PublishFirstWorker must violate
ExactBatch. RaceConsumers and RaceIndependent violate Isolation:
both first-wave slots must close, not only the first tool consumer. [ExecutionConsumers](ExecutionConsumers.cfg)
also exercises the direct [job tool](CheckJobTool.tla) with shared and
isolated dispatch in addition to plan, trace and the two original
consumers (46,878 states). These bounds do not predict wall time.

## Model enrollment

[EnrollmentOracle](EnrollmentOracle.tla) checks 381 states over 13
requests to [ModelEnrollment](../specs/ModelEnrollment.tla). The
ordinary independent family remains in the batch. Additional work
covers one approved and one unapproved family. Refuse a bad proposal
before even the first launch. After admission check the same isolation
and fair completion, including failure and a late change of partition.
Compare the observed [CLI result](../tests/test_enrollment.py) with
each terminal state. TrustNewFamily, AnyApproved, StaleEnrollment and
ChangePartition must all violate NoEarlyLaunch. The model abstracts
checkout validation, fixture identity and private execution. It does
not predict costs or prove test code side effects absent.

## Second wave

[CompanionOracle](CompanionOracle.tla) instantiates the same gate
and worker protocol with a second non-CLI slot. Explore both pairs
(1,173 states, six refusals and nine admitted scenarios). Check
`Isolation`, `ExactPair` and eventual completion. `Emit` records
reachable simultaneous dispatches and terminal failure and gap masks
in repository, independent, models, companion order. Compare with
[actual processes](../tests/test_companion.py), not their combined
exit. ForgetWave, RaceCompanion and CloseBeforeDrain must violate
Isolation. PublishWithoutPeer violates ExactPair.

[CompanionVerdict](CompanionVerdict.tla) uses the same
[attempt protocol](../specs/AttemptVerdict.tla) with three model cases
and exits. Compare four closed verdicts (1,544 states) including a
missing companion exit and an ordered failure in the same attempt.
LoseCompanionExit violates ExactExits. These cases supplement the
three-slot examples above; they do not certify the safety of test bodies.

## Node steps

[NodeStep](../specs/NodeStep.tla) reuses the [handoff vocabulary](../../../repo/specs/WorkerHandoff.tla).
[NodeOracle](NodeOracle.tla) explores one step, three channels
(exit, stdout and stderr) and 17 combinations of inputs, process
and output (148 states). The [native command probes](../tests/test_node_execution.py)
compare dispatch, failure and closure with those results. TrustRuntime,
TrustNodeList, ExitFirst and AnyOutput must violate ExactStep.
[NodeConsumers](NodeConsumers.cfg) adds a representative member
dispatch to the job tool model (234,378 states), not a bound on the
number of scripts. Check every use in the real job.

## Dotnet targets

[DotnetTarget](../specs/DotnetTarget.tla) binds discovery and execution
to a single inner build. [DotnetOracle](DotnetOracle.tla) explores
21 input, slot and completion scenarios (120 states). Compare launch,
failure and receipt closure at the [CLI](../tests/test_dotnet_execution.py).
IgnoreTarget, ReuseResult and CloseOnExit violate ExactTarget.
[DotnetConsumers](DotnetConsumers.cfg) adds a representative target
to the job-tool model (1,171,878 states). Real targets are not bounded
by that model.

## Assessment

[AttemptVerdict](../specs/AttemptVerdict.tla) uses the repository's
[CIProtocol](../../../repo/specs/CIProtocol.tla) with one current
request. [AssessmentOracle](AssessmentOracle.tla) explores 2,534 states
across 19 scenarios. Compare [CLI observations](../tests/test_assessment.py)
for scope, success, failure and gaps with the exported results.
AssumeScope, ForgetPartial, MissExit, TrustExtras and LateAttempt
violate ExactVerdict. The [caller](../../../repo/verification/README.md#assessment-handoff)
checks the final job tool and publication after the earlier consumers;
assessment does not run concurrently with them.

## Completion feedback

[CompletionOracle](CompletionOracle.tla) observes the
[correlation contract](../docs/04-contracts/completion.md) in 58 distinct
states: 18 profiles, including a selectable later attempt or edit
before use, yield 20 terminal observations. Under weak fairness and
terminating reads require `Eventually` and `ExactStatus`. Treating an
old attempt as current, ignoring checkout differences, trusting only
exit or borrowing a review of another report violates `ExactStatus`
(`AdoptRetry`, `TrustSource`, `TrustJobExit`, `BorrowReview`).

Compare [actual status](../tests/test_completion.py) with the terminal
tuples. This is a bounded observation of supplied evidence, not an
assessment of new work or proof of approval. Test filesystem and
transport errors separately. Follow [host feedback](../../../repo/verification/README.md#agent-completion)
for the delivery boundary.
