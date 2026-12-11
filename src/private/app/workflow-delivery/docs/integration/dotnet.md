# Workflow Delivery .NET and NuGet Integration Contract

This integration contract owns the .NET native facts, CI group, NuGet
Release caller and NuGet destination conditions. It refines the
[MLD](../middle-level-design.md), whose [integration
mapping](../middle-level-design.md#integration-mapping) states the shared scope
and authority of the integration contracts.

## Native .NET Project Facts

MSBuild owns .NET discovery, SDK resolution, evaluation, graph identity and
reference propagation. The existing application supplies a task loaded by the
endpoint's selected `dotnet msbuild` process; Workflow does not host a second
resolver, parse project XML or schedule compilation nodes. The
[native .NET CI group](#native-net-ci-group) identifies
the finite input roles and preparation stages supported by this operation.

Keep each retained business or traversal node's project path and complete
effective globals, including outer/inner identity and native reference edges.
Business impact uses
the committed project path as its project ID. Aggregate native relations for
selection only; every surviving selected candidate project's supported inner
variants expand their complete checks. A changed framework/global tuple must not
make a surviving project's new variant disappear from execution.

NBGV's native caching project is a finite tool adapter exception. Keep it in
MSBuild's local graph and retain the default native caching mode. Identify it
through the marked native reference and the consumer's restored NBGV package,
not a general rule for external projects. The restored package version must
equal the consumer's own evaluated NBGV declaration; Workflow pins no second
NBGV version. Its internal configuration, physical
globals and tool-only reference edges do not become portable business nodes or
checks. Preserve its necessary observed inputs for its business consumers.
Receiving checkouts let MSBuild/NBGV construct their own local helper context;
Workflow does not replay helper coordinates or implement version caching.

Native provider associations can include finite sibling inputs. The workload
autoimport locator's successful returned `Sdk` directory and its actual
`AutoImport.props` import associate that specific parent pack with the native SDK
provider. This does not admit all installed packs, expand unrelated SDK roots or
implement workload resolution. Preserve the native locator identity and version
field without claiming an exact pack version; unknown external inputs remain
unsupported. The [application entry](../../README.md)
retains the source basis and implementation boundary. Control inputs use the same native graph/provider contract, retaining
explicit references, evaluated inputs and concrete configuration consumers.
No separate build-task log interpreter is required.

Exact native locked-restore configuration contributors remain source inputs when
committed and invocation-local environment facts when outside the checkout.
Require absolute existing files and preserve the restore role; this association
adds no generic dependency membership or configuration-directory authority.

Bind version-input discovery to each supported effective native
`GitVersionBaseDirectory`, not necessarily the product directory. Union native
business variant consumers. Traversal's unused self-version metadata does not
widen product selection; genuine root configuration/provider/helper inputs retain
their consumers. Business projects may use a root version subject.
Keep this physical subject local to the endpoint; portable checks retain only
product globals. Quality adoption continues to use the product directory.
Unsupported external or ambiguous native version contexts remain unavailable.

The
.NET adapter populates [`ProjectFacts.OwnedPaths`](../design/repository-and-selection.md#minimum-facts).
It derives ordinary regions from native project directories, preserving
nearest-project ownership and multiple projects sharing a directory, and narrows
them with native evaluated default excludes using the official MSBuild glob
matcher. The traversal entry is a discovery input, never a repository-root owner.
Explicit native input consumers remain additional relations even when ordinary
ownership excludes a path. Union consumers from all native nodes and both
endpoints; unsupported or ambiguous necessary facts fail planning.

These ordinary regions are a business ownership policy, not complete compiler or
custom-target I/O discovery. For example, ordinary npm fixture source excluded by
the .NET test project's default excludes does not select that parent; its exact
embedded `version.json` still selects the .NET resource consumer. Concrete
repository producers outside ordinary ownership require a reviewed native
adapter. Trust SDK/package behavior without an application task allowlist or
dynamic admission policy.

## Control-Test Resource Consumer

The existing general .NET CI owner must be selected when a changed input is
embedded by `tests/private/app/workflow-delivery/WorkflowDelivery.Tests.csproj`.
Read `EmbeddedResource` at both comparison revisions through supported native
MSBuild evaluation. This is one concrete input-consumer projection, not a
complete .NET graph or another resource declaration. Preserve the existing owner.

Evaluate the owner's default property context in one query: set
`Configuration=Debug`, with no TFM/RID global override, and request
`MSBuildProjectFullPath`, `Configuration`, `TargetFramework`, `TargetFrameworks`,
`RuntimeIdentifier`, `RuntimeIdentifiers` and `EmbeddedResource` together.
Use `-noAutoResponse`; request no target, target result, restore or repair.
The initial supported shape has one nonempty effective TFM, empty multiple-TFM
and multiple-RID declarations and a possibly empty effective RID. Reject an
unsupported relevant shape. Reuse the native reader's project/path/item
validation and original committed spelling; do not build a dimension service.
Each endpoint uses its own committed inputs, SDK and existing root locked native
preparation. Do not restore the test project again. The full root graph uses
additional CI/locked-restore globals; retain this query's default Debug context
rather than claiming equivalent conditional resources.

The response that the C# scope selector (`ci caller-dotnet select`) consumes in
process carries the exact
native comparison and each endpoint's revision, project, concrete effective
dimension and committed resource array. Represent confirmed base-project absence
explicitly; missing facts or failed evaluation are not absence. The candidate
must retain the named owner; moving or replacing it requires an atomic reviewed
owner change. An absent/nonregular candidate project, conflicting identity,
missing materialized input or unavailable native preparation fails selection.

The receiving selector binds the response to the checked-out candidate and
Git-resolved basis, then intersects changed paths with both resource input sets.
A hit adds the existing .NET owner with its changed path, project and revision
reason to the final scope. Retain other selector reasons and owners. Emit
successful scope outputs only after required response validation and final
selection; no later executor override or automatic full fallback is permitted.
Explicit manual full retains the native `basis == candidate` comparison identity.
The process response is a consumed input, not an internal trust or approval record.

## Native .NET CI Group

This group owns general .NET CI selection and Debug execution on Windows and
for explicitly opted-in test variants on Linux. Root CI
consumes the implemented group under ordinary changed-code Windows qualification
in [PR #1054](https://github.com/hcoona/three/pull/1054). The following contract governs
changes to this operation.

### MSBuild API and Native Host Roles

Compile the application and its tests against one coherent official packaged
`Microsoft.Build`, `Microsoft.Build.Framework` and `Microsoft.Build.Utilities.Core`
API cohort, not the active compiler SDK's `MSBuildBinPath` assemblies. CPM owns the
selected versions. The API floor must support the application's
`CurrentTargetFramework` and must not require a later MSBuild major/minor than the
least native endpoint required by this operation. This separates compiler SDK
upgrades from application runtime requirements without an SDK-version allowlist.

The inspected [Microsoft.Build 18.9.6 metadata](https://api.nuget.org/v3-flatcontainer/microsoft.build/18.9.6/microsoft.build.nuspec),
[Framework metadata](https://api.nuget.org/v3-flatcontainer/microsoft.build.framework/18.9.6/microsoft.build.framework.nuspec)
and [Utilities metadata](https://api.nuget.org/v3-flatcontainer/microsoft.build.utilities.core/18.9.6/microsoft.build.utilities.core.nuspec)
provide `net10.0` assets from MSBuild commit
`b0e826c1f29e30dfe49535b4194f960cafbc3510`. This is the packaged API source basis,
not evidence that a different endpoint SDK has been qualified.

The application has two runtime roles. Its standalone controller uses official
`CommandLineBuilder` and `ProjectCollection.Escape` APIs to construct native
commands; it does not evaluate projects in process. Keep the required API runtime
assets, dependency metadata and runtime configuration in its complete transferred
output. Treating it as a pure task and excluding all MSBuild runtime assets would
break that controller.
[Locator guidance for hosting MSBuild](https://github.com/MicrosoftDocs/visualstudio-docs/blob/653cd6e4ffe7e1ff69ba2c4eade3c29ed49a4336/docs/msbuild/find-and-use-msbuild-versions.md#L14-L38)
does not introduce another resolver here.

When that same assembly runs as a task, the endpoint-selected native MSBuild
owns the engine, Framework and Utilities assemblies. The inspected
[18.9.6 task loader](https://github.com/dotnet/msbuild/blob/b0e826c1f29e30dfe49535b4194f960cafbc3510/src/Framework/Loader/MSBuildLoadContext.cs#L26-L59)
shares those well-known assemblies with the default load context rather than
selecting their private application copies. Preserve native loading; do not
replace it with an application resolver or infer runtime identity from a package
version. Use the shared application target framework and ordinary SDK/runtime preparation.

Actions and the locked repository
[framework profile](../../../../../../eng/dotnet-frameworks/mise.toml) provide
the `net11.0` controller runtime and consumer targeting packs in the
same `DOTNET_ROOT` as the native SDK. Root `global.json` remains the only native
compiler selection; the additional SDK supplies frameworks, not another check
variant. The ordinary
[setup guidance](../../../../../../docs/engineering/workspaces.md#net) owns
local preparation. Native execution groups use `actions/setup-dotnet` with
both committed selections, without adding mise tool installation to those groups.

The inspected
[official SDK 10.0.404 Windows archive](https://builds.dotnet.microsoft.com/dotnet/Sdk/10.0.404/dotnet-sdk-10.0.404-win-x64.zip)
contains `Microsoft.NETCore.App.Ref`, `Microsoft.AspNetCore.App.Ref` and
`Microsoft.WindowsDesktop.App.Ref` 10.0.15 and their runtime roots. This
source-only inspection establishes packaged capability, not Windows execution,
native task identity or qualification of an SDK update. Changes to required
frameworks or the provider retain actual controller, native endpoint and clean
consumer qualification; changing feeds or rolling the controller forward is
not preparation.

Before adopting an API-cohort or required-endpoint SDK change, the .NET integration reviewer
rechecks the package TFM/API floor and native loading contract. Qualify the actual
standalone controller, complete output transfer, basis and candidate native task
operations, resolved assembly identities and official NBGV binding. Unavailable
required capabilities or observed mismatches stop adoption and return to this
contract's review; source inspection alone cannot satisfy that qualification.

The existing native graph task writes a non-semantic `.host.log` sidecar next to
its response. It records the actual response revision, root and entry, followed
by the resolved engine, Framework and Utilities assembly names, assembly
versions, file versions when present and locations. Ordinary CI retains these
owned records in `dotnet-native-host-identities`; they do not become portable
graph facts or version-admission rules. Qualification requires complete records
bound to each actual endpoint/source/run and successful native operations.
A partial or failure-uploaded sidecar is diagnostic evidence, not a passed gate.

### Native Process and Endpoint Facts

Build the candidate private application completely before task use. Its native
locked restore, build and output-path query specify `dotnet` as the mise tool
argument, preserving configured SDK choices while restricting automatic missing-tool
installation to that control dependency. Other configured tools may remain in
the native environment; this is not isolation or a zero-network guarantee. Its
assembly supplies one public `ITask` entry loaded through `UsingTask` in an ordinary
endpoint-selected `dotnet msbuild` process. Use native `ProjectGraph` with explicit
entry/global properties. MSBuild owns SDK resolution, task/dependency loading,
evaluation and reference propagation. Do not introduce MSBuildLocator, a custom
ProjectCollection host/resolver, a helper application or an XML/item evaluator.
An unavailable native capability stops this operation.

Prepare each exact endpoint with its own `global.json` SDK and locked `dirs.proj`
restore using `Configuration=Debug`, `ContinuousIntegrationBuild=true` and
`RestoreLockedMode=true`. Candidate assets cannot substitute for basis facts;
there is no unlocked repair. Discover through unfiltered `dirs.proj`. Projection
task/import/output properties are wrapper inputs, not semantic graph globals.

The typed task request carries endpoint revision/root, traversal entry, operation
globals and private response destination. Its response carries native nodes,
edges, input-consumer rows, test capabilities and unavailable facts. Nodes retain
project path, complete globals, outer/inner distinction and native configuration,
TFM and RID. Node identity is project path plus sorted complete globals. Edges
refer to those identities, including native analyzer references. Input rows retain
path, role, observation stage and consuming nodes. Required unavailable facts
name the endpoint, project/node when known, role and reason; they are errors.

The CLI binds physical native paths to exact endpoint roots and committed Git
spelling. SDK/package/generated paths retain their environmental/producer roles.
The native workload autoimport locator associates a returned `Sdk` directory's
immediate parent pack only when that result actually imports its `AutoImport.props`.
Consume primary and additional paths without an installed-pack inventory or a
second workload resolver. Other SDK roots and unknown external hooks do not gain
that expansion; native provider identity/version do not claim an exact pack pin.
Control-build collection separately consumes the successful import's immediate
parent, unexpanded text and native evaluation identity.

The selected SDK's literal
autoimport seeds exact file membership for observed connected imports in that
same evaluation and pack; no directory inventory or reconstructed SDK result
supplies missing membership.
Reject unsupported semantic globals containing endpoint-dependent coordinates;
do not invent path rewriting or AssemblyName/relocation aliases. Aggregate native
relations into business project-path IDs for the shared impact planner, retaining
full native identity for execution. Both-endpoint relation union handles removed
projects/references and rename coordinates; selected surviving projects expand
all supported candidate inner variants.

Retain NBGV's default `MSBuildTargetCaching`. The native
`NBGV_InnerProject` reference and the consuming project's restored NBGV package,
whose version equals that project's evaluated declaration, identify its
`build/PrivateP2PCaching.proj` helper; a mismatch reports both versions. Adapt this concrete
tool dependency separately from business projects: leave the native graph
unchanged, omit the helper's internal identity and edges from portable business
facts, and preserve its observed input responsibilities for each business
consumer. Arbitrary external projects and unsupported helper overrides gain no
exception. The receiving native operation reconstructs local helper paths.
The [pinned NBGV source findings](../research/nbgv-native-inputs.md#native-msbuild-caching)
explain this boundary; source support does not qualify hosted execution.

### Finite Input and Ownership Coverage

Evaluation supplies main projects/imports, native source/resource/AdditionalFiles/
Analyzer/XAML/manifest items and relevant icon/manifest properties, native graph
references and test capabilities, and Roslyn's existing/potential analyzer
configuration inputs. Locked restore supplies assets, CPM/lock and configuration
facts. Read `ProjectAssetsFile` through official NuGet `LockFileFormat` and consume
`PackageSpec.RestoreMetadata.ConfigFilePaths`. Require supported format, readable
populated native metadata, exact project identity and the current committed
`nuget.config` contributor. An empty model collection alone cannot establish
serialized presence. Do not parse configuration hierarchy or add a second JSON
reader. Native NBGV supplies actual configuration/version inputs; generated `obj`
outputs retain their native producers instead of becoming committed diff paths.

The root Traversal SDK project uses its own actual NuGet assets and generated
imports, with effective restored global-package pins checked against native assets.
Inactive declarations supply no provider; NuGet owns applicability.
Its package providers describe the restored closure without claiming a committed
traversal lock; the managed-project lock requirement is unchanged. Do not borrow
descendant assets or add a lock solely to fit a business-project validator.
Native version-input subjects bind effective `GitVersionBaseDirectory` to the
endpoint's committed directory and union business consumers across variants.

Traversal's unused self-version metadata does not add semantic product inputs.
Its genuine project/configuration/provider/helper inputs keep their native
reachable consumers. Business projects may still consume a root version subject.
These physical subjects are not transferred check globals. Quality selection remains at the
product directory. Unsupported external/repository-relative contexts fail.
Build and native inner `GetTargetPath` supply runnable output at their proper
stage; passive evaluation does not promise target-produced values.

The adapter populates the exact [`OwnedPaths`](#native-net-project-facts) from committed endpoint entries
in ordinary native project regions, narrowed by evaluated `DefaultItemExcludes`
and `DefaultItemExcludesInProjectFolder`. Match each native file spec through
selected-SDK `Microsoft.Build.Globbing.MSBuildGlob.Parse`/`IsMatch`, preserving
native scalar-list boundaries, escaping and path semantics. Illegal or ambiguous
necessary values fail instead of broadening ownership. Explicit input-consumer
facts independently add their consumers; union across native nodes rather than
intersecting variant excludes. Do not simulate SDK item rules.

The current test project's `fixtures/products/**` exclusion separates ordinary
Node fixture edits from its .NET parent, while its explicit embedded npm
`version.json` retains that exact .NET consumer. WebHdfs assigns `ConfigFilePath`
inside `PreBuild`; its in-project copy input is covered by ordinary committed
ownership, including additions/deletions. Keep native Copy unchanged, without a
passive-property promise or default-None assumption. External/shared producer
inputs need concrete native facts/adapters.

Native `ProjectInstance.Targets` and `ProjectTargetInstance.Location` identify
effective repository target definitions and their origins, not arbitrary task
I/O. The current finite producer scope includes Pack-only `SetPackageReleaseNotes`,
official tool references in `ReferenceOfficialNbgv`, WebHdfs `PreBuild`, the
traversal's non-Windows restore customization. Preserve their native
conditions/effects; ordinary Windows CI does not activate the non-Windows
restore operation.
New or unrecognized repository producers need a reviewed adapter/operation scope;
report unsupported origin/name. This is no SDK task allowlist, hash admission
policy, universal tracer or claim about every locked package's hidden I/O.

### Planning, Execution and Collection

The existing Windows `scope` owns planning; do not add a job for runner availability.
Reuse its prepared candidate application and native event/comparison handoff.
Obtain both endpoint facts before .NET applicability, and reuse the shared
comparison/responsibility binder and impact planner rather than duplicating them.
The old coarse .NET Boolean is not selected-plan authority.

Resolve adopted presets and explicit native-retained checks under the MLD's
[quality-origin contract](../design/repository-and-selection.md#declarations-and-quality-autonomy).
Emit the original .NET
[`CiPlan`](../design/repository-and-selection.md#implementation-type-names) as a distinct artifact for the
`dotnet-tests` execution groups and their result join under the
[external-tool dimension](#external-tool-dimension), with native artifact ID and resolved
applicability. Failed/missing/cancelled planning cannot become a successful skip.
Successful empty work remains valid; required CI composition still accounts for
the planning owner and .NET execution/result check.

A Windows group validates the transferred plan, group assignment and committed
entry points before restoring and uses the group's validated tool environment
for native restore and execution. Managed builds and packs use the locked
NBGV MSBuild package. Tests that exercise the NBGV CLI install its committed
pin in their own fixture. Empty groups emit a receipt without restoring.

The Windows executor restores the selected retained build/test projects and
package producers in locked mode with their native Debug and CI properties.
It leaves framework selection to each outer project so NuGet generates one
assets file for all declared frameworks, including the project's RID settings.
Before building or packing, the executor evaluates the selected SDK graph and
checks the actual assets file used by each managed inner project for its
framework and RID. A variant outside the native locked restore fails before
build. A forced inner restore can replace shared assets for other frameworks
and may require updating the committed lock; execution avoids that mutation.
Equivalent restore properties share one restore; competing properties for a
single entry fail the group. Native NuGet configuration, central package
versions, auditing and project references apply. References and unselected
frameworks of a selected multi-target project can therefore broaden its
restore. Package consumers still restore in their isolated probe. A restore
failure stops the group before build or pack and the required join cannot
qualify the plan. After the native invocation returns, the executor records
the candidate, restore operation, native outcome and recognized diagnostic
codes. A successful restore requires that record before build. Bounded
warning details go to the runner log independently of routine progress. For a failed
restore or a cancellation observed by the executor, bounded details and any
evidence-write error go to the runner log when its diagnostic stream is
available. GitHub Actions can terminate the caller before it records the
interrupted operation or uploads any results. A canceled job cannot satisfy
the required join. The comparison endpoint restores serve discovery separately.

Set the evaluated `WorkflowDeliveryTestOnLinux` property on a test project
with a platform-neutral framework and shared native inputs. The supported
Linux test variant has an empty RID and no versioned external tool declarations.
The same discovery facts select both runners. The Linux group restores only
its selected test project entries in locked mode on the Linux runner and
executes their ordinary build and test keys. Runner-specific keys retain their
own build prerequisite, and the native result join requires both groups.

Submit selected native projects/variants together to the selected SDK's native
`ProjectGraph` and `BuildManager` graph-build interface, with the original
operation globals for each entry. The SDK-hosted task disables its nested
manager's in-process node and uses native node lifetimes and result codes.
MSBuild owns references, ordering, parallelism and its invocation-local target
cache. A thin task in the existing application projects native per-entry target
outputs; it does not resolve dependencies or implement a scheduler. Retain one
batch command observation and bind its outputs to the original selected entries.

Preserve successful independent builds when another entry fails. Missing native
outputs, interruption or failed extraction cannot establish a passed build.
Tests follow their own satisfied build obligations. Retain Build in each test
request where native build-time properties or environment are required; do
not substitute inferred paths or a test-binary launcher. Runnable tests enter
one SDK-hosted `BuildManager` session as separate native submissions with their
original globals and `Build`/`GetTargetPath`/test targets. MSBuild owns node
scheduling and concurrency across them.

Each completed submission records its own
overall/target result codes, outputs and submission-attributed diagnostics, bound
to the original selected check; one failed test cannot mask another. A wrapper
that failed for another reason cannot promote these results. After cancellation
or timeout, completed entries are retained and unfinished entries take that
termination; the one operation deadline covers the whole test session. Retain
one test batch command observation.

As with `dotnet test`, the session uses
native terminal-logger mode and VSTest MSBuild output (the SDK selects its
MSBuild-output VSTest task from that mode), so VSTest reports through its own
submission's diagnostics rather than raw console text; a plain console logger
writes the captured output. Evaluated
`IsTestingPlatformApplication` selects MTP; otherwise `IsTestProject` selects
VSTest using native inner `GetTargetPath` output. Do not infer framework paths or
capability from package names. Every selected supported variant contributes its
required checks, collected against the original plan and candidate. Exit zero
cannot satisfy absent, skipped or failed obligations.

The Workflow Delivery test project's native MTP configuration excludes the
`NuGetNativePreparation` and `NuGetNativeScenarios` categories by default, and
the `GithubReleaseNativePreparation` category that the
[GitHub Release integration](github-release.md#caller) owns.
The adopted verification plan owns one required `NativeTestSubset` check per
declared NuGet release unit. Each check runs on Windows in the
`nuget-native-preparation-windows` producer, selecting the native MTP
`NuGetNativePreparation` and `NuGetUnit:<unit>` categories. It requires a
complete passing TRX with exactly two tests for the smoke unit and exactly one
for each library unit; missing, skipped, extra or failed tests cannot pass. The
checks exercise real preparation, the original package and a clean consumer.
The producer restores the smoke product with locked dependencies before running
the selected checks. Its named `nuget-native-preparation-windows` artifact
retains diagnostics for 30 days, including available evidence on failure.

Each check declares its native projects and consumed preparation inputs. The
native project graph selects checks affected by project and inherited inputs;
declared shared inputs select every affected unit, including Workflow Delivery
source and tests, shared CI and tooling inputs. Unit-specific inputs include the
product project and its companion generator projects where applicable. The
adopted plan binds selection and execution to the candidate, and the existing
verification result join and Validate enforce every selected check. The former
retained NuGet preparation job and its scope filter are removed. Same-input .NET
reproducibility was established once ([Issue #948](https://github.com/hcoona/three/issues/948),
[PR #952](https://github.com/hcoona/three/pull/952)); by owner decision it is build-infrastructure behavior, not
per-PR evidence. The Windows reproducibility workflow runs the three
sensitivity/recovery tests (source and timestamp sensitivity, and one
fresh-recovery test over exact and conflicting state) on owner dispatch and on
`main` pushes changing the SDK, shared MSBuild/NuGet/NBGV/Git inputs, NuGet
Release/package adapter source or the fixture product.

Its run ID, source commit
and 30-day artifact are the evidence carrier; no additional record is needed.
The triggering PR's author, then the repository owner, owns a failed `main`
run. Skipped intermediate `main` commits are acceptable because the next run
covers the newer state; dispatch with `ref` can target a specific commit. The
adopted producer and reproducibility workflow retain original archives, DLLs,
separate native portable PDBs,
debug paths, TRX attachments and binlogs. `IncludeSymbols=false` does not
promise a PDB inside the package. A run qualifies only its own source.
Both override the default through MTP's ordinary command-line filter. Explicit
local filters also override the default; this is project-owned test
configuration, not a Workflow filter interpreter.
Native graph-test fixtures may batch restore their disposable projects through
an ordinary solution. Seed fixture locks and still validate the locked restore;
do not share mutable fixture state or introduce a Workflow restore cache.

The current native plan and executor own the complete group; retired commands
cannot satisfy its results. Affected changes qualify task/dependency
loading; graph identity/dimensions/references; finite committed/generated input
ownership; official configuration facts; native test capability/output; selected
execution; both-endpoint mapping; and changed-code Windows plan transfer/results.
Cover actual local/transitive/analyzer references, exclusions plus explicit
resources, additions/deletions/renames, changed variants/edges and unavailable
facts. Windows feasibility remains the owner's assumption, not another experiment.
No retired provider or caller is a runtime fallback.
No publication/proving dispatch, authentication, access or Environment change
follows from this group.

### External-Tool Dimension

A whole .NET test project declares the external tools its tests launch
([Issue #1509](https://github.com/hcoona/three/issues/1509)). The supported
tools are `python`, `node` and `npm`. The dimension does not select runners,
filter tests inside a project or add selection inputs outside the project graph;
[Issue #1512](https://github.com/hcoona/three/issues/1512) owns those.

The test project file declares each tool as an item:

```xml
<ItemGroup>
  <ThreeRequiredTool Include="python" />
</ItemGroup>
```

The planning task reads `ThreeRequiredTool` items from each evaluated native
node through `ProjectInstance.GetItems`, as it reads test capability; it does
not parse project XML. Planning fails, without a fallback, when a declaring node
has no test capability, a name is unknown or repeated, an item has metadata,
`npm` is declared without `node`, or the variants of one project declare
different sets.

Every native-retained build and test check carries a `tools` dimension: a JSON
object from each declared tool to its planned version, or `{}` without
declarations. Both checks of a declaring project carry the same value, so the
test's build prerequisite stays in its group. Package preset checks use the
Windows group without external tools. Execution reading requires the dimension
and applies the same name rules. Planning reads versions from the
candidate's committed configuration:

| Tool     | Committed source                                                                    | Planned value                     |
| -------- | ----------------------------------------------------------------------------------- | --------------------------------- |
| `python` | `.python-version`, as the [Python group](python.md#native-python-ci-group) reads it | Its exact `X.Y.Z` version         |
| `node`   | `mise.lock`, through native `mise ls --json --current --locked node`                | The single exact locked version   |
| `npm`    | None; npm ships with Node.js                                                        | `bundled`, the planned Node's npm |

A missing, malformed or ambiguous version fails planning. `.python-version`
projects the locked Python, and the HK `python-mise-authority` step keeps it
equal to `mise.lock`. These files are dimension inputs, not new selection
inputs: `mise.lock` is already a caller source for every .NET consumer, and an
inconsistent `.python-version` fails conformance under `Validate`.

For Windows, the group key is the sorted declared tool names joined by `+`, or
`none`. Opted-in Linux tests use `linux-none`.
`ci caller-dotnet select` lists each distinct key with its planned runner and
tool versions. It always includes the Windows `none` group so successful empty
work still has a producer. The `scope` job publishes the list as the
`dotnet_groups` output.

`dotnet-tests` becomes a matrix over that output with `fail-fast: false`, named
`.NET group (<key>)`. Each runner and tool set has its own group.
`Validate` gates every group. A group runs `actions/setup-python` with
the planned Python version when `python` is declared, and `actions/setup-node`
with the planned Node.js version when `node` is declared. It does not install
tools through mise. `ci caller-dotnet execute` takes the group key, executes only
the checks of that group (package preset checks belong to `none`) in one test
session. The job retains diagnostics in `dotnet-group-results-<key>` and uploads
`dotnet-group-receipt-<key>.json` as a single unarchived result file.

The Linux group uses the runner's system `PATH` for tools such as Git and Bash.
Before a Windows build session, the executor validates the provisioned tools and
fails closed. It resolves each declared tool on the job `PATH`:
`python --version` must print `Python <version>`, `node --version` must print
`v<version>`, and `npm` must resolve in the directory of the validated `node`.
It then removes from the session `PATH` every directory that resolves `python`,
`python3`, `node` or `npm` through `PATHEXT`, except the directories of
validated declared tools. The `none` group launches none of these tools and
keeps none of those directories. A missing tool, different version or npm
location fails the group before its build, naming the tool, expected value,
actual value and path. This covers `PATH` resolution only: it makes no claim
about absolute paths, the Windows `py` launcher or registry discovery. Because
npm ships beside Node.js, a group that declares `node` without `npm` can still
resolve npm.

A `dotnet-results` job, named `.NET results`, needs `scope` and `dotnet-tests`,
runs unless cancelled and executes `ci caller-dotnet join`. The join downloads
the original plan and every `dotnet-group-receipt-*.json` artifact without
decompression. The native single-file artifact name and the receipt must name
the same planned producer, whether one or many artifacts arrive. The join
requires exactly one set for each planned group and no other. Each set carries
the whole original plan from its execution job, reports only its group's checks
and covers every required key in that group exactly once. The engine joins these
sets against the independently downloaded original. `Validate` needs both
`dotnet-tests` and `dotnet-results`.

Planning failure fails `scope`, and no group runs. A failed, cancelled or
missing group leaves failed or missing results. An extra or misplaced result,
or a repeated required result, fails the join even when it reports a pass. Any
of these fails `Validate`.

Qualify the declaration and version reads, including
their failure cases; plan reading; partition and exact join with missing,
extra, duplicated, misplaced, failed and cancelled groups; version readback and
`PATH` removal; and a hosted run in which the `none` group passes and each
declaring project runs against its locked versions.

## Control-Test Input Routing

Root CI connects the
[control-test resource consumer](#control-test-resource-consumer)
to root CI. Run native evaluation and final selection in the existing `scope`
job on Windows, keeping its job name, outputs, downstream guards and final
`ci-scope` artifact. Keep `dotnet-tests`, with its
[tool groups](#external-tool-dimension), as the sole general .NET test executor.
This co-location needs no extra resource producer job, and the comparison/resource
response does not cross a job boundary: only the concrete
receiving process in the scope job consumes it.

Prepare the selected candidate control application once using its pinned SDK and
locked native dependencies. Run that same-runner build output directly with its
selected .NET runtime, keeping required assemblies, dependency metadata and
runtime configuration together, without publishing or packaging it. The scope
job additionally uploads that build output, together with a Git archive of the
candidate Native/Python helper sources (`python-control.zip`), the Ruby facts
helper and the original .NET plan, as the `ci-dotnet-plan` transfer that the
later CI jobs consume. Resolve the native event comparison once, resolve its
actual Git objects, confirm the named test project's committed entry and
materialize exact endpoints outside the candidate source root with `ci
caller-control prepare`.

Install each endpoint's selected
`global.json` SDK. Reuse that endpoint's already-required locked `dirs.proj`
preparation; do not restore the test project again. Run the single resource
query in its default Debug context, distinct from the full root graph's
additional globals. Candidate preparation never
substitutes for unavailable base inputs. Native preparation/evaluation is
unprivileged; the scope job runs no second test suite. Confirmed base absence
requires successful inventory inspection; the candidate owner must remain
present. Identical full-mode endpoints may reuse one evaluation.

The existing scope job explicitly prepares locked dotnet, Node and PNPM tools
before native environment export, with `MISE_EXEC_AUTO_INSTALL=0` scoped to that
job and inherited by its control commands and native children. Before each
endpoint's first dotnet operation, explicitly prepare that endpoint's own locked
dotnet, Node and PNPM declarations. Keep Actions-selected `global.json` SDKs and
native DOTNET_ROOT semantics; candidate tool preparation cannot stand in for a
different basis declaration. Missing tools or native verification still fail.
This bounds implicit installation, not tool visibility or all network effects.

The scope caller uses repository-relative POSIX Git coordinates and strict UTF-8
at the process boundary. It reads the required native response before emitting
final applicability and reasons. Preserve all
other source inventories/selectors and the existing successful-scope guards.
Missing response, malformed/conflicting identities or native errors fail the
scope job; they cannot appear as non-applicable downstream work.

Validate fixture-version-only and Debug-conditional resource changes selecting
the existing .NET owner; base/candidate removed, moved and added resources;
confirmed base absence versus native failure; default and unsupported dimensions;
missing/malformed response and candidate mismatch; unrelated Node nonselection;
and coherent explicit full. Reuse existing native item-semantics tests and run
existing selector scenarios, including Unicode and inherited/deleted/renamed
inputs. Ordinary changed-code hosted CI must exercise Windows preparation, final
selection and required-check behavior. A component or design result alone does
not establish routing or complete-group acceptance. Retained Python consumers,
all selected Node variants and explicit group execution ownership remain
separate qualification responsibilities of the complete group.

## Concrete NuGet Release Integration

This contract selects one declared unit through the `unit` input of
`.github/workflows/workflow-delivery-v3-nuget-release.yml`: the
`hcoona-release-smoke-github-packages` fixture (`Hcoona.ReleaseSmoke.GithubPackages`,
one `net10.0` `.nupkg`) or an ordinary library product from the following list.
Each product declares its unit in a `workflow-delivery.release-unit.yml`
beside its project under `src/public/lib`.

| Unit                                                   | Package ID                                            |
| ------------------------------------------------------ | ----------------------------------------------------- |
| `circular-list`                                        | `IO.Github.Hcoona.Collections.CircularList`           |
| `hjg-pngcs`                                            | `IO.Github.Hcoona.Pngcs`                              |
| `memoization`                                          | `Memoization.Net`                                     |
| `microsoft-extensions-logging-mstest`                  | `IO.Github.Hcoona.MicrosoftExtensions.Logging.MSTest` |
| `microsoft-extensions-logging-xunit`                   | `MicrosoftExtensions.Logging.Xunit`                   |
| `microsoft-extensions-logging-xunit-v3`                | `Hcoona.Extensions.Logging.Xunit.V3`                  |
| `microsoft-extensions-options-dedup-change-extensions` | `MicrosoftExtensions.Options.DedupChangeExtensions`   |
| `nanopass`                                             | `Hcoona.Nanopass`                                     |
| `phi-failure-detector`                                 | `PhiFailureDetector`                                  |
| `webhdfs-extensions-file-providers`                    | `WebHdfs.Extensions.FileProviders`                    |

The `registry` input selects GitHub Packages NuGet
(`https://nuget.pkg.github.com/hcoona/index.json`) as
[Buddy](../middle-level-design.md#domain-values) or nuget.org
(`https://api.nuget.org/v3/index.json`) as Official. `ReleaseUnitCatalog.AdmitNuGet`
accepts only those two channel/destination pairs, a unit's own committed
declaration and, for Official, a unit whose `workflow-delivery.release-unit.yml`
declares `official` channel scope. The smoke unit declares `channels: [buddy]`
and `microsoft-extensions-logging-xunit-v3` declares `channels: [official]`.
Unit and ref eligibility follow the
[Official channel scope](common.md#official-channel-scope). The Buddy Environment
`workflow-delivery-v3-nuget-github-packages` allows every branch and keeps its
required reviewer; the Official Environment `workflow-delivery-v3-nuget-nugetorg`
remains limited to `main`. Public NuGet packages use the shared public library
pack target to include `CHANGELOG.md`, license texts, and a library-specific
Project URL. The package release notes contain up to two changelog sections
and a link to the complete changelog.

[`ReleaseUnitCatalog`](../../Ecosystems/ReleaseUnitCatalog.cs) discovers each
unit's committed `workflow-delivery.release-unit.yml` declaration (expected
packed `analyzers/` payload, consumer `probe` and optional trailing
`declarations`) and derives `PackageId`, `AssemblyName` and `ProjectReference`
companion roots from its native `.csproj` manifest via official MSBuild
`ProjectRootElement` construction metadata, while native `dotnet msbuild`
evaluation supplies the `TargetFrameworks` set and cross-verifies package and
assembly identities during preparation. The smoke unit keeps its single-framework
recipe. The library products share one concrete multi-target recipe because they have one
native shape: an SDK-style packable library with the repository's common package
metadata, a `lib/<framework>/<assembly>.dll` payload per declared framework,
ordinary `PackageReference` dependencies, optional declared `analyzers/`
companion DLLs verified by exact path and NBGV assembly version metadata, no
runtime identifier, no `build/` or content files and no required test selection.
Under the HLD's
[extension-cost rule](../high-level-design.md#native-integrations), a project of another
shape still needs its own concrete recipe; another library of this shape adds
only a declaration. `Memoization` references
`Memoization.Generators` as a build-time source generator whose output is compiled
into `Memoization.dll` and ships no `analyzers/` asset; `Nanopass` packs its
companion `Hcoona.Nanopass.Generators.dll` under
`analyzers/dotnet/cs/Hcoona.Nanopass.Generators.dll`, includes
`src/public/lib/Nanopass.Generators` as a preparation root, and verifies both
generator execution and runtime execution through a `[Language]` declaration in
the clean consumer probe.

Preparation reads the exact committed release declaration, entry and quality
selection through the existing Git materialization and declaration readers.
Resolve the supported `dotnet/nuget-package-v1` build and primary package output;
unknown quality recipes, variants or required tests remain unavailable. Use the
normal selected SDK, locked restore, `Release`, no RID and
`ContinuousIntegrationBuild`; the smoke recipe selects `net10.0`, and the library
recipe uses the multi-target outer build and requires its native
`TargetFrameworks` to equal the registered set. Native `GetBuildVersion`, Build
and `Pack,_GetOutputItemsFromPack` use those same dimensions; compare their native
package and assembly version projections. The outer build runs
`GetBuildVersion` before Build or Pack, because it otherwise dispatches to inner
builds without its own version projection. Native NBGV evaluates the selected ref,
so a public-release ref yields a version without the commit suffix. Its
cloud-build variables are not consumed, so these MSBuild commands set
`NBGV_SetCloudBuildVersionVars=false`; concurrent inner builds otherwise append
to one scratch `GITHUB_ENV` file and can fail on its lock. Native reproducibility
configuration remains authoritative. Inject neither frozen versions nor a
package witness.

Library contents require exactly one library group per declared framework, each
with the assembly and its XML documentation, dependency groups only for declared
frameworks, the declared README and the native repository metadata. Public
libraries embed Portable PDBs in their assemblies and pack only a `.nupkg`.
For other producers that declare a companion `.snupkg`, it remains a native
pack byproduct outside the published outputs. The clean consumer restores the original from a local source,
builds a `net<SDK major>.0` console application, runs the probe and requires it to
print the assembly name.

Share concrete archive inspection, original size/digest comparison and clean
local consumption in the [Ecosystems module](../middle-level-design.md#components-and-native-responsibilities); CI adapts its own plan/results to them.
Release does not consume `CiPlan` or `CheckSpec`. Complete preparation requires
native inputs/version, build, pack, contents, local consumer and original-byte
results, plus any actual applicable declared tests. Retain command termination
and missing/failed/cancelled results. Transfer native package properties needed
by the consumer, omitting checkout-specific physical paths.

Use the coherent official packaged NuGet 8.0.0 group: Commands, Protocol,
Configuration, ProjectModel, Packaging, Versioning and Frameworks. Resolve all
the native APIs through the projects that consume them, separately from the
[MSBuild API and native host roles](#msbuild-api-and-native-host-roles).
Resolve Newtonsoft.Json through the official package
graph rather than a second NBGV task-directory copy source; retain official NBGV.
The [publisher source basis](../research/nuget-native-publisher.md#client-distribution-selection)
explains this selection. Verify resolved package and output assembly identities,
NBGV binding, native restore and consumer execution before accepting the
implementation. Source inspection and installed package availability establish
neither runtime compatibility nor live publication. The NuGet destination
references the registry SDK; only the .NET ecosystem provider references
MSBuild and NuGet's restore/build APIs. The CLI resolves their pinned runtime
assets without compiling against either SDK. Keep this client untrimmed and JIT;
no AOT claim is made.

Observe the selected Buddy `https://nuget.pkg.github.com/hcoona/index.json` through the
shared registry HTTP client described in the
[MLD](../design/release.md#registry-observation-and-retention). Official `ServiceIndexResourceV3` interprets the service
index; require unique HTTPS owner-origin PackageBaseAddress and PackagePublish
endpoints without user information, query or fragment. Native NuGet identity
comparison owns normalized package/version equality. Require the selected
GitHub package's NuGet type, normalized name and
`hcoona/three` repository association, then complete native version metadata and
original archive comparison. API inventory is supporting metadata with bounded
pagination, not an independent admission authority.

Bound each observation to 90 seconds and 80 application reads, each
body-inclusive read to 30 seconds and metadata bodies to 2 MiB. The shared client follows the archive's storage redirect;
signed URLs are not retained in diagnostics. Compare original size and digest. Exact, absent, conflicting and unknown observations
use the same predicate before and after publication. Unknown control, identity
or original bytes block writes. A package GitHub does not have yet is absent
when its feed also reports no versions; the first upload creates it, and the
packed `RepositoryUrl` links it to `hcoona/three`. Package visibility is not
checked.

Observe Official nuget.org anonymously through the same shared client
([NuGet destination reader](../../Destinations/NuGet/NuGetOrgObservation.cs)).
Official `ServiceIndexResourceV3`
interprets `https://api.nuget.org/v3/index.json`, which must name
`https://api.nuget.org/v3-flatcontainer/` as PackageBaseAddress and
`https://www.nuget.org/api/v2/package` as PackagePublish, compared after
normalizing each to one trailing slash. nuget.org's
trusted-publishing policy and package ownership own package control, so the
application reads no owner metadata. nuget.org repository-signs every accepted
package and its versions are immutable, so under the WD-REL-009 nuget.org
exception completion is the flat-container
`{lowercase-id}/index.json` version list containing the exact normalized
version. The observation reports that version available with no size or digest,
and never downloads the archive or compares served bytes. A missing package or
version is absent; any other response is unknown. A version available before the
push is satisfied by observation, without a creation claim or content proof.
WD-REL-012 qualification covers the clean local consumption of the uploaded
original before publication and makes no claim about the repository-signed
package.

The publisher constructs supported `HttpSource` and `HttpHandlerResourceV3`
resources for the selected publish endpoint, using native `NullThrottle`. Invoke
official `PackageUpdateResource.PushAsync` once for one qualified regular file,
with no symbols, `allowSnupkg=false`, `skipDuplicate=false`,
`noServiceEndpoint=true`, a 120-second native timeout and insecure connections
disabled. Official NuGet owns multipart construction and its default bounded
retries. Use sanitized typed failures and no credential-bearing native logger.
For Buddy, the standard handler supplies Basic authentication only to the selected
GitHub NuGet origin; the API-key delegate supplies the same scoped native
capability, and GitHub metadata API reads use Bearer authentication separately. For Official,
the only credential is the API key in the native `X-NuGet-ApiKey` header to
the canonical `https://www.nuget.org/api/v2/package/` endpoint, with no Basic
authentication. The caller obtains it from the official `NuGet/login` action, which exchanges the
job's GitHub OIDC token (audience `https://www.nuget.org`) at
`https://www.nuget.org/api/v2/token` for a short-lived key. The repository
variable `NUGET_USER` names the nuget.org account that owns the
[trusted-publishing policy](https://learn.microsoft.com/nuget/nuget-org/trusted-publishing).
That policy names repository owner `hcoona`, repository `three`, workflow file
`workflow-delivery-v3-nuget-release.yml` and Environment
`workflow-delivery-v3-nuget-nugetorg`. Observation and verification jobs hold no
nuget.org credential. Do not inherit
credential plugins or prompts, override the testing retry handler, introduce an
application resend loop or infer finer package isolation than the platform grants.

Link parent cancellation to standard handler sends and body consumption, and
await native invocation completion after cancellation. Stopping the await does
not stop writes. Preserve actual timeout/cancellation/failure and uncertainty;
process termination may interrupt the invocation, after which only bounded reads
may run. Refresh observation immediately before publication: exact (or, for
nuget.org, available) removes the write, absent permits it, conflict or unknown
stops it. A handled invocation
failure still permits bounded readback but no further application write.

Required completion covers destination control, coordinate and the downloaded
original bytes (for nuget.org, the exact coordinate available), observed again in
a separate no-write verification job. After a
returned upload, native validation and indexing can delay visibility. The
verification observation therefore repeats only while the coordinate is absent,
at 30-second intervals; any other state ends the wait. One 15-minute elapsed
deadline bounds each settling observation, cutting an in-flight read or
interval. An attempted upload whose coordinate is
still absent at the deadline is unknown, not unsatisfied: its effects are unresolved and the result returns to
the owner. The owner waits until the nuget.org flat-container index
(`https://api.nuget.org/v3-flatcontainer/<lowercase-id>/index.json`) lists the
normalized version, then dispatches the caller again for the same unit, registry
and revision. That run observes the version as available before publication,
needs no registry write and reports the primary destination satisfied without
claiming creation
([WD-REL-007](../requirements.md#release-delivery)). A re-dispatch while the
version is still unlisted would attempt the upload again, which nuget.org rejects
as a duplicate, so that run also ends unknown. No
remote restore, build or invocation runs after publication. Common result
evaluation may report satisfaction after a handled upload error only with a
complete fresh observation, preserving the command abnormality. An unreadable
publisher refresh issues no push. With its zero-write receipt retained, the
separate verifier can still establish exact bytes or version availability;
if it cannot read the coordinate, completion is unknown. Missing or malformed subject, file,
digest or required result cannot satisfy the request.

The product-neutral caller `workflow-delivery-v3-nuget-release.yml` takes `unit`,
`registry` (`github-packages` or `nugetorg`) and `dry-run` inputs and replaces the
former smoke-only Buddy entry and reusable live-attempt caller. It runs prepare,
observe, at most one gated NuGet publisher, Official anchor jobs as needed,
and verify/result on Windows through the
`release prepare-nuget`, `observe-nuget`, `describe-nuget`, `publish-nuget` and
`complete-nuget` commands. `publish-github-packages` holds `packages: write` in
`workflow-delivery-v3-nuget-github-packages`; `publish-nugetorg` holds only
`id-token: write` in `workflow-delivery-v3-nuget-nugetorg`. Use native
registry/package concurrency through verification. Transfer
control, preparation and original artifacts by same-run immutable artifact ID
with the native download digest check; `job-inputs nuget receive <phase>` binds
the received preparation's source subject to the request. Keep 45-day retention.
Product code runs outside the publication context. Development Buddy refs and
dry runs are supported; dry runs enter no write gate and make no live claim.
Retained closed-campaign readers keep their actual historical consumers; there
is no compatibility alias for old runtime schemas.

Changes follow the [shared review core](../design/release.md#release-integration-review) and preserve
this contract and its governing native-invocation boundary. Validate application
journeys, authentication separation, cancellation, transfer/result completeness
and official-client binding with controlled contract tests and real
credential-free local native package/consumer tests. Complete affected
managed/Python suites and ordinary Windows CI before caller delivery. These
checks do not prove new hosted Release/feed behavior or grant publication,
campaign replay, configuration changes or postmerge tests.

### Official NuGet GitHub Release Anchor

Preparation uses the selected commit's product changelog and qualified
`.nupkg`. The bounded body ends with links to that commit's changelog and the
exact nuget.org version. For a prerelease with neither an exact changelog
section nor `Unreleased`, use the most recent section, matching the package
notes fallback. The GitHub asset is the qualified original `.nupkg`, verified
by size and SHA-256 on readback. The nuget.org read continues to verify
availability of the exact normalized coordinate. The GitHub writer creates
the release with `make_latest: false`.

Initial observation checks the tag, release body, and any existing asset
before the NuGet publisher can start. A tag at a different commit, mismatched
release or asset, or unknown GitHub state withholds both writes. After the
NuGet publisher returns or the package is observed already available, a
read-only gate checks the primary evidence and the native availability of the
exact coordinate. Acknowledgement by itself cannot open the anchor writer.
Only the dedicated anchor writer has repository `contents: write`. It validates
the proof and refreshes GitHub state before any write. The final read-only job
verifies nuget.org and the GitHub anchor independently.

For partial success, manually dispatch from the original source/control
revision with the same inputs. If nuget.org already serves the version, skip
its publisher and create only the missing GitHub release or asset. Existing
state at both destinations satisfies the request without mutation. The
selected revision is the recovery input under WD-OPS-004. NuGet availability
does not identify a historical publication commit or prove registry byte
identity. This caller's Official live ref is `main`, so ordinary recovery
requires that the original revision is still selectable under that ref.
If `main` has advanced or that revision predates this caller, recovery
requires a separate owner decision under WD-OPS-005.

### NuGet Destination Completion

The MLD's [post-publication completion](../design/release.md#post-publication-completion)
contract applies to these destinations; this table owns their concrete
conditions and observation.

| Existing destination/use    | Native completion conditions to preserve                                                 | Post-publication observation                                                                                                                                                                                                              |
| --------------------------- | ---------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GitHub Packages NuGet Buddy | Normalized package/version, intended owner/feed/repository, exact `.nupkg`               | [Package control](../middle-level-design.md#domain-values), GitHub and flat-container (NuGet v3 package content resource) version sets containing the version, downloaded `.nupkg` size/SHA-256 equal to the original and native identity |
| nuget.org Official          | Normalized package/version, trusted-publishing policy owner, qualified original `.nupkg` | Flat-container version set containing the exact normalized version and the GitHub tag/release with commit-bound notes and byte-equal qualified asset                                                                                      |
