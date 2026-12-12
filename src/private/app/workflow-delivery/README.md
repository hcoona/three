# Workflow Delivery

Workflow Delivery is the repository's internal C# application for change
validation and release delivery. It uses native ecosystem tools for repository
facts, versions, builds, packages and consumers. CI selects and checks an exact
candidate; Release independently qualifies one complete request.

The [project portal](docs/README.md) routes requirements, architecture, concrete
integration contracts and retained evidence. This page owns the implemented
operator interface. It grants no release, experiment or access authorization.

## Commands and Transfers

Use the repository-pinned SDK from the repository root:

```powershell
dotnet build src/private/app/workflow-delivery/WorkflowDelivery.csproj
dotnet src/private/app/workflow-delivery/bin/Debug/net11.0/WorkflowDelivery.dll `
  ci caller-control prepare "<root>" "<fresh-state-directory>" workflow_dispatch `
  native-event.json "<tested-commit>"
dotnet src/private/app/workflow-delivery/bin/Debug/net11.0/WorkflowDelivery.dll `
  native-message-schemas "<schema-directory>"
```

Commands returning structured results emit JSON on stdout; diagnostics use
stderr. `ci caller-dotnet prepare` instead writes the request JSON to a file
and prints its path. CI commands that emit a `CiOutcome` return `0` when
satisfied and `1` when unsatisfied; commands without a `CiOutcome` (including
preparation, planning and `ci caller-node retained`) return `0` on success, and
any invalid input, failed command or unsupported usage returns `2`. Release
preserves actual command outcomes independently of business satisfaction.
Redirect stdout when a receiving process needs that command's output in a file.

Use the checked-in ordinary workflows and the finite typed
[CI callers](CI/Callers/CiCallerCli.cs) to compose native preparation and requests. The
[CLI](Program.cs), [CI CLI](CI/CiCli.cs),
[source-generated transfer serialization](TransferJson.cs) and
[Release CLI](Release/ReleaseCli.cs) define current internal command signatures
and types; internal formats have no compatibility promise. A request must supply
its required frozen native facts and owned directories, rather than a latest
artifact, ambient fallback or second dependency declaration.

| Interface                                      | Purpose                                                                                           |
| ---------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| `ci caller-control prepare`                    | Resolve the event comparison and prepare checkouts for the control-test resource query            |
| `ci caller-dotnet`                             | Prepare control, select CI scope, and execute and join native managed groups                      |
| `ci caller-node`                               | Prepare, plan, execute and join selected Node work                                                |
| `ci caller-python`, `ci caller-local-python`   | Prepare, plan and execute Python checks in CI or locally                                          |
| `ci caller-ruby`                               | Prepare, plan and execute Ruby checks                                                             |
| `ci caller-verification`                       | Plan adopted verification producers, execute their partitions and join their receipts             |
| `ci native-preparation-plan`                   | Select the original Linux managed preparation scenarios                                           |
| `release job-inputs <ecosystem> <operation>`   | Prepare existing ordinary Release caller inputs and transfers                                     |
| `release prepare-python-index-tools`           | Prepare Python Index tooling                                                                      |
| `release prepare-*`, `observe-*`, `describe-*` | Independently qualify originals and describe exact, absent, partial, conflicting or unknown state |
| `release publish-*`, `complete-*`              | Invoke the native publisher, require separate registry readback and report truthful results       |
| `release may-publish-github-anchor`            | Evaluate the Official primary proof without acquiring repository write access                     |
| `native-message-schemas <directory>`           | Regenerate static descriptions of maintained native helper messages                               |

The [static native helper contracts](Native/contracts) come from actual serializer
metadata. Managed tests check regeneration; native helper tests use the static
schemas directly. Native identity and business checks remain separate.

Ordinary Release callers use typed `job-inputs` operations for `request`, `originals`,
`receive <phase>` and `state`. `receive` binds the downloaded preparation to the
request and validates it before creating the phase output directory. `state`
uses that preparation and the typed observation to select the same live routes
as the publisher; on a dry run it exposes only hypothetical writes.
For live requests, a typed observation with exit status `1` is evidence for
read-only completion, not a successful write preflight. A primary or required
Official anchor observation that does not proceed keeps both writers closed.
A failed observation or missing or invalid required transfer stops preflight.
Every `job-inputs` entry rejects a live run attempt other than 1, so partial
reruns of later jobs stop too. Native tool-config operations
remain ecosystem-specific. Each `complete-*` command takes preparation, initial observation,
final observation and publication (`-` only when omitted) paths, plus an optional
three-argument Official GitHub Release anchor group (initial observation, final
observation and publication, `-` when omitted) on `Python`, `npm`, `Ruby` and
`BrowserStore`. A retained refusal establishes that the affected writer was
not entered; losing a required receipt on an admitted route does not establish
non-start, even when final bytes match.
The read-only verifier receives primary and anchor receipts independently.
A failed receipt download is reported as an infrastructure failure, and its
files are not used; it does not prevent independent readback or use of the
other receipt. The anchor gate still requires its own validated primary proof.

### Source Layout

| Directory        | Contents                                                                        |
| ---------------- | ------------------------------------------------------------------------------- |
| `CI/`            | Per-ecosystem group execution and native check receipts                         |
| `CI/Callers/`    | Typed CI callers composing each ecosystem's requests and transfers              |
| `Core/`          | CI obligations, destination-blind unit originals and pure publication decisions |
| `Engine/`        | CI obligation planning and receipt joins; shared Release publication window     |
| `Repository/`    | Native fact readers and assemblers, CI scope and Git materialization            |
| `Release/`       | Release requests, preparation, job inputs, state and completion                 |
| `Destinations/`  | Native readers and writers; separate NuGet SDK plugin and bounded HTTP project  |
| `Release/Ports/` | Portable coordinates, observations and invocation evidence; no native handles   |
| `Ecosystems/`    | Shared package build, inspection and clean consumption used by CI and Release   |
| `Platform/`      | Git, native processes, bounded paths and the .NET CLI                           |
| `Native/`        | Python and Ruby helper scripts and their generated message schemas              |

The CLI statically references four native libraries under `Ecosystems/`.
`WorkflowDelivery.DotNet` binds endpoint MSBuild/NBGV facts and inspects and
clean-consumes NuGet originals; its MSBuild tasks load from the transferred
`WorkflowDelivery.DotNet.dll`. `WorkflowDelivery.Node` reads PNPM workspace and
script facts and qualifies packed tarballs. `WorkflowDelivery.Python` projects
UV/PyPA dependency facts and qualifies wheel/sdist pairs. `WorkflowDelivery.Ruby`
projects RubyGems/Bundler facts and qualifies original gems. Their projects
compile the corresponding `Repository/`, `CI/` and `Ecosystems/` sources in
place. They share BCL process, filesystem and Git operations through
`WorkflowDelivery.NativePlatform`, not the CLI or one another.

The CLI parses each recognized build definition's own qualification fields.
Unregistered definitions remain passive comparison inventory, not executable
recipes. The native producers accept a Core `UnitBuildSubject` and return the
complete `QualifiedUnitOriginals` after native build, inspection and clean
consumption. This includes Windows installer/portable assets and all four WXT
archives. Only the host projects a store's subset and the permitted Official
anchor siblings. Native package identities can vary by channel, but producers
do not receive a store, clearance decision or publication credentials.

The CLI still composes declarations, selection, check results, native-input
preparation and Release admission. The .NET provider uses `NuGet.ProjectModel`
for lock files and `PackageSpec`, including restore configuration contributors.
`NuGet.Commands.BuildAssetsUtils` supplies the exact generated props/targets
paths for that specification. `NuGet.Configuration` and `NuGet.ProjectModel`
do not expose this producer API; deriving the filenames or trusting a directory
would lose that binding. `NuGet.Protocol` is therefore also a transitive
restore dependency, not a publisher call or a direct dependency of a producer.

## Implemented Scope

The four release-smoke fixtures under
[`tests/private/app/workflow-delivery/fixtures/products/`](../../../../tests/private/app/workflow-delivery/fixtures/products)
exercise the native package recipes; the
[integration contracts](docs/middle-level-design.md#integration-mapping) and
their release-unit registrations own the public product inventory.
The fixtures' ordinary coordinates are unchanged. They have no special trust,
admission policy or source witness. Moving a fixture changes its native source/version
inputs; it promises neither old/new byte equality nor republication.

The public [nbgv-python](../../../public/lib/nbgv-python/README.md) component
and its sample remain independent projects. The former public Python control
package, scanner, helper applications, dynamic admission files and closed
campaign entries are retired. Original campaign audit readers use
[producer-qualified historical source](docs/validation/historical-readers.md).

### CI Selection and Quality

Root [`ci.yml`](../../../../.github/workflows/ci.yml) owns ordinary CI.
Comparisons use actual immutable Git objects. Native base/candidate facts,
project declarations, shared inputs and genuine resource consumers select work
and explain its reasons. Unknown necessary ownership or failed extraction
blocks planning; it does not silently select everything. Explicit full
validation remains available.

Projects select supported quality presets through their existing declarations.
Each selected required check must pass exactly once. Node runtime and .NET tool
group receipts carry the original plan used for execution; a different basis,
candidate, plan or producer cannot fill a gap. Advisory outcomes remain visible
without gating success. Native tools own build ordering and caches; Actions owns
job execution and concurrency. The application supplies no general graph
scheduler or cache layer.

#### Planning adopted verification

Committing a [Z3 proof suite](../../../../docs/engineering/workspaces.md#z3-proof-suites)
opts it into Python verification planning. The project directory and its
declared proof cases determine the required check without a preset registration.

For registered checks, a project opts in by naming a versioned preset in its nearest
`workflow-delivery.quality.yml` entry for the owning ecosystem. Both Git
endpoints resolve that name against the application-owned registrations under
`Repository/verification-presets/<ecosystem>/<name>.json`. The
[registration reader](Repository/VerificationPresetReader.cs) preserves the
ordinary ecosystem preset named by `nativePreset`. A null value preserves the
ecosystem's unadopted behavior. Release preparation compares that same native
preset with the registered package recipe. Each registered check supplies its
native owner ID, check name and variant, runner, required flag, prerequisites
and operation.
The [endpoint scenario](../../../../tests/private/app/workflow-delivery/Repository/VerificationPresetReaderTests.cs)
contains an example with two native owners and a shared model.

List committed transitive model imports or a conservative model directory in
`operation.inputs`, together with any additional driver, control or calibration
files. A directory binds every committed regular file below it at that revision.
Each operation binds its module, configuration, entry point, launcher and tool
configuration automatically.
For an expected TLC violation, specify its category and property. Alignment
units name the owner and any additional native test or capture subjects in
`nativeProjects`. Their resolved dependencies and inherited build inputs come
from the existing native fact readers. Use the repository-relative directory for
an input-only UV member and `ruby:<directory>` for a Ruby gem or bundle. These
identities carry native dependencies even when they have no package or test
obligation. The plan records the selected operation, tool versions, producer,
reasons and case expectations for each key. A producer
selected solely by advisory work is included in `CiPlan.VerificationPartitions()`.
The root CI workflow provisions the selected verification producers and joins
their receipts into `Validate`. See the [execution and driver contract](docs/design/ci.md#adopted-verification-execution).

### Native Node CI Caller

The supported PNPM CLI supplies workspace and resolved dependency facts. Source
projects and publish directories retain their distinct identities; Workflow
combines native endpoint facts without parsing or resolving dependencies itself.
Root CI runs the adopted package and selected retained Node matrix. Planning needs synchronized frozen native
locks and tool preparation, without endpoint product installation. Execution
installs selected product dependencies. The Node group plans the runtime
variants from declared engines and the committed release schedule; native mise
selection owns the configured packaging context.

### Native .NET Group Interface

One Windows .NET job per planned external-tool group receives the exact original
plan and complete candidate control artifact, then executes its group without
replanning. A Linux join job collects every group result against that plan.
Native MSBuild owns evaluated projects, imports, resources and references;
NBGV owns version projections. The NBGV auxiliary cache project is the accepted
bounded native exception, not a business release unit or custom version cache.
The current managed recipe's runner/configuration limits follow the
[concrete integration contract](docs/integration/dotnet.md#native-net-ci-group).

### Native Python CI Caller

UV workspace metadata and PyPA passive extraction supply Python facts.
Preparation materializes committed endpoints, freezes native tool and build
inputs and performs one paired selection. Root CI executes the original mixed
plan and retains its native preparation, commands and results. The native
Python helper suite remains a native Python consumer; Ruby helper behavior belongs
to its [native RSpec carrier](../../../../tests/private/app/workflow-delivery/Native/Ruby/README.md).

For explicit full validation of committed HEAD:

```powershell
mise run test:python
```

This uses the same native group and does not validate uncommitted source by
substituting a worktree snapshot.
The current local full entry supports Linux. Its native launcher builds the exact
committed control once; `ci caller-local-python` composes the explicit full group.
Static tools and dependencies come from MISE and native manifests/locks. The
launcher accepts `--repository` and `--directory`;
state must be fresh and outside the source checkout. It prints the source and
retained result location before execution.
If the full Python plan selects adopted verification, the local report marks
those results missing until their planned hosted producers report.

### Native Ruby CI Caller

Unprivileged RubyGems/Bundler and RSpec interfaces own gemspec evaluation,
installed identities and test result interpretation. Root CI receives exact
scope/control transfers, plans from each committed lock context without installing
registry dependencies, and executes the original selected RSpec/gem checks, which
install their own frozen bundles. Source gems and installed dependency
identities remain distinct. Unknown dynamic input relationships are unsupported.

## Release

Preparation, project code and local clean consumers have no publication capability.
Control is built and transferred before product execution. An isolated publisher
receives bound qualified originals and uses the actual destination's native
permission policy. Effective Environment configuration owns approval; the
application does not mirror reviewers or re-prove platform approval.

Completion, retry and recovery semantics are owned by the
[requirements](docs/requirements.md#observation-retry-and-recovery), the MLD's
[decision table](docs/design/release.md#decision-table) and
[recovery contract](docs/design/release.md#recovery), and the
per-destination completion conditions in each
[integration contract](docs/middle-level-design.md#integration-mapping).

### Dispatching Release Requests

Each caller run is one request for one unit and destination. To request several
units, dispatch the ordinary runs together and await them from the repository
root:

```shell
mise run release:batch -- --ref main \
  python:unit=hcoona-release-smoke-python,registry=testpypi,dry-run=true \
  ruby:destination=github-packages,unit=hcoona-release-smoke-ruby,dry-run=true
```

An entry is `CALLER:INPUT=VALUE,...`; `CALLER` names the
`.github/workflows/workflow-delivery-v3-CALLER-release.yml` caller
(`browser-store`, `github`, `npm`, `nuget`, `python` or `ruby`). The
[entry point](../../../../eng/scripts/release_batch_dispatch.py) validates every
entry against the caller's `workflow_dispatch` inputs in the current checkout
before dispatching anything. Each entry must give every required input and an
explicit `dry-run` choice. Omitting `edge-clearance` never authorizes a live
Edge submission. The tool dispatches one run per entry on `--ref` through the GitHub API,
which returns each created run's ID. It then waits for every run and prints each
run's ID, URL and conclusion. It exits `0` only when every run succeeded, `1`
when any run failed, was not dispatched or could not be read, and `2` for
invalid entries. The runs remain independent: each live run waits for its own
Environment approval in GitHub, and one failure does not stop the others. A
single request is `gh workflow run <caller> --ref <ref> -f <input>=<value>`.

### npm Release

The product-neutral caller
[`workflow-delivery-v3-npm-release.yml`](../../../../.github/workflows/workflow-delivery-v3-npm-release.yml)
takes `registry` (`github-packages` Buddy or `npmjs` Official), `unit` and
`dry-run`. It transfers selected source/control, originals and qualification by
immutable artifact IDs. Preparation uses NBGV and locked PNPM to build, test and
pack the complete original archive and performs clean installed API
consumption. GitHub package association, npmjs public metadata and exact
archive state are checked natively. Live requests apply the
[Official channel scope](docs/integration/common.md#official-channel-scope)
ref check. The actual publisher Environment gate precedes the write-capable
invocation; GitHub Packages uses the job token and npmjs uses npm trusted
publishing with provenance. A separate no-write registry readback and common
result component establish completion. A dry run is hypothetical and never
claims live completion. Tags remain routing metadata, not original-package
authority. Read evidence fingerprints native tarball URLs; npm diagnostics omit
credentials and runner directories. The [concrete contract](docs/integration/node.md#concrete-npm-release-integration)
lists the units and their recipes.

### NuGet Release

The product-neutral
[NuGet Release caller](../../../../.github/workflows/workflow-delivery-v3-nuget-release.yml)
selects a registered `unit`, `registry` (`github-packages` Buddy or `nugetorg`
Official) and `dry-run`. It uses native MSBuild/NBGV Build/Pack, original nupkg
inspection and a clean local consumer. Bounded observation uses maintained NuGet
interpretation; the publisher invokes the official NuGet library. Its receipt
records the return, cancellation, failure type and duration, not a subprocess
exit code. The nuget.org publisher holds only a short-lived key from trusted
publishing.
nuget.org completion is its version list reporting the exact version available,
with no served-byte comparison; GitHub Packages keeps the original-byte
comparison. A fresh registry observation runs in a separate read-only
verification job. A successful upload alone cannot satisfy
the request.

The adopted Windows `nuget-native-preparation-windows` producer runs one
`NativeTestSubset` check per selected NuGet unit; the separate
[NuGet reproducibility workflow](../../../../.github/workflows/workflow-delivery-v3-nuget-reproducibility.yml)
runs `NuGetNativeScenarios`. The [native .NET CI group contract](docs/integration/dotnet.md#planning-execution-and-collection)
owns selection, exact test counts and retained evidence.

### Ordinary Python Release

The caller releases the smoke unit and `nbgv-python` to TestPyPI (Buddy) and
PyPI (Official); the [Official channel scope](docs/integration/common.md#official-channel-scope)
limits live Official to `main`. It independently qualifies the complete wheel/sdist
set, including Git-free source-archive consumption. Native public-index and
installed metadata interpretation retain selected-index origins and original
hashes. UV owns publication. A supported fresh request may upload only missing
files after exact subset observation; no atomic two-file publication is promised.
Uncertain reads, unsupported partial state or conflicting files block mutation.
Final index readback and completion remain required when state is already exact.

### GitHub Release

The [GitHub Release caller](../../../../.github/workflows/workflow-delivery-v3-github-release.yml)
builds the ImageOcclusionEditor installer and portable ZIP once on Windows with the
product's own scripts, then qualifies both by a silent install and an extraction
into owned scratch (`prepare-github-release`). Observation reads the tag, the
release and every served asset (`observe-github-release`); only the gated
publisher's job token has `contents: write`, and it creates the release and
uploads missing assets once (`publish-github-release`). The separate
`complete-github-release` readback compares each downloaded asset byte for byte
with its original. Different existing assets are a conflict and are never
replaced. The [GitHub Release integration contract](docs/integration/github-release.md)
owns the coordinates and conditions.

Pre-gate observation records whether the release container exists, not its
GitHub ID. For both primary releases and Official anchors, the publisher looks
up the target again and uses only the ID from that read or its own creation.
The Official anchor receiver rebinds asset names and bytes to the primary
originals; only the declared sibling browser archives may share the release.

### Ordinary Ruby Release

The caller releases the smoke unit and `asciidoctor-latexmath` to GitHub Packages
(Buddy) and RubyGems.org (Official); the
[Official channel scope](docs/integration/common.md#official-channel-scope)
limits live Official to `main`. It qualifies one original gem through native gemspec evaluation,
archive inspection and clean installed API consumption. GitHub Packages and
RubyGems retain their separate observation, authorization and publisher
contracts. The native publisher invocation, command outcome and required
read-only source readback remain distinct from business satisfaction. Closed bootstrap
and native campaigns are not alternate operational entries.

### Browser Store Release

The [browser-store caller](../../../../.github/workflows/workflow-delivery-v3-browser-store-release.yml)
builds `steam-account-history-to-csv` with WXT, qualifies all four archives,
then selects the requested store's originals (`prepare-browser-store`).
The Chrome Web Store, Firefox AMO and
Edge Add-ons are Official only; Buddy is a dry run. No dry run acquires a store
credential. Live Chrome pre-gate and final reads use a read-only Workload Identity
Federation token. AMO reads the version only inside its gated publisher. Edge has
no version read; a live request needs an explicit `edge-clearance` (`first` or
`owner-checked`) before the store Environment can be entered. Its publisher
polls the submission operation for receipt. AMO upload UUIDs and Edge operation
locations stay in the publisher; its portable evidence identifies the target
and reported state. A store
reporting the version as received, in review or published satisfies the store
condition. The [browser-store integration](docs/integration/browser-store.md)
owns the store contracts and the owner setup.

### R2 APT Release

The [R2 APT caller](../../../../.github/workflows/workflow-delivery-v3-r2-apt-release.yml)
qualifies `cf-ddns-updater` for Debian 13, Ubuntu 24.04 LTS, and Ubuntu 26.04
LTS on `amd64`. The [first Official release](docs/integration/r2-apt-first-release.md#first-release-results)
was published to `apt.shuaizhang.cc`.
The protected publisher uses GitHub OIDC for the Azure signing-key vault and
bucket-scoped R2 credentials. Deployment, signing-key provisioning and hosted
verification require separate authorization. The [APT integration plan](docs/integration/r2-apt-plan.md)
describes the release and verification boundaries.

## Validation and Evidence Limits

The application has one managed test project and native helper suites. Root
workflow contracts live under `tests/eng/`; the managed project also runs actual
Release workflow step bodies under their native shells
(`BashWorkflowCallerTests`, `NuGetWorkflowCallerTests`). From the repository
root:

```powershell
dotnet test --project tests/private/app/workflow-delivery/WorkflowDelivery.Tests.csproj
```

The project's native MTP default excludes `NuGetNativePreparation`,
`NuGetNativeScenarios` and `GithubReleaseNativePreparation`; the Windows producer and workflow
named above and the Windows job in the
[GitHub Release integration](docs/integration/github-release.md#caller) own
them. It also excludes `PythonNativePreparation` and `PythonNativeContract`
(which the Linux native-preparation job runs under
`mise exec --locked dotnet python uv`), `RubyNativePreparation` and
`RubyNativeContract` (`mise exec --locked dotnet ruby`), and
`PnpmNativeContract` and `BrowserStoreNativePreparation`
(`mise exec --locked dotnet node pnpm`). To run them locally,
override the default with `--filter 'TestCategory=NuGetNativePreparation'
--minimum-expected-tests 10` or `--filter 'TestCategory=NuGetNativeScenarios'
--minimum-expected-tests 3`. An explicit filter replaces the default; run
native suites only with their required tools. The
[Workflow Delivery verification preset](Repository/verification-presets/dotnet/workflow-delivery-verification-v1.json)
registers the bounded models and the `DeliveryTlcConformance` tests. The
adopted verification executor generates fresh TLC observations for those tests
in CI. To reproduce a CI partition on Linux, use a clean checkout of the
tested candidate, its retained `ci-verification-plan-<attempt>` artifact and
the producer index from the planning job. The
[root CI workflow](../../../../.github/workflows/ci.yml) shows the locked tools
and arguments for `ci caller-verification execute`.

The managed test assembly points `TMPDIR`, `TMP` and `TEMP` at one short
`wdt-<pid>-<random>` directory for the run and tries to delete it at assembly cleanup;
a later run removes such directories whose process has exited, including ones
left by killed runs or a failed cleanup.
Ruby helper specs use Ruby's `Dir.tmpdir`, which follows the `TMPDIR` that the
group runner already supplies. `mise run test:python` keeps its results under
`${XDG_CACHE_HOME:-~/.cache}/three/python-full/` unless `--directory` is
given, and prints the command that removes them, including after a failure.
With `--directory`, that command removes only the given directory.

Use complete affected scenario/contract tests, HK, hooks and independent review
for changes. Real transfers, supported native tool interfaces and required
ordinary runner qualification need their actual evidence. Controlled/local
success does not qualify a deployed feed, OIDC, account policy or publication.
Routine release need not duplicate-build; same-input reproducibility and
cross-commit byte equality are different claims.

Artifacts must survive their actual approval/operation window and be selected
by immutable producer identity. Expired or missing required originals block the
operation; a display name or latest-artifact search is not a replacement.
Historical observations retain their original revision, attempt, scope,
counterexamples and failures. No live campaign, postmerge test, authentication,
Environment, publisher-registration or access change follows from source
acceptance. Work authorization follows the
[repository record policy](../../../../docs/governance/record-system.md#work-authorization-and-concurrency)
and accepted [Delivery Wave](../../../../docs/delivery-wave.md).
