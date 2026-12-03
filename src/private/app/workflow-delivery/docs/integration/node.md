# Workflow Delivery Node and npm Integration Contract

This integration contract owns the PNPM native facts, Node CI group, npm Release
caller and npm destination conditions. It refines the
[MLD](../middle-level-design.md), whose [integration
mapping](../middle-level-design.md#integration-mapping) states the shared scope
and authority of the integration contracts.

## Native PNPM Facts

The owner selected the supported PNPM CLI for the application's Node
integration. Do not add a Node helper or embedded LibNode for that integration.
The [PNPM 12 assessment](../research/pnpm-native-planning.md) supplies source
evidence and the bounded local validation protocol for this choice. Selecting
the CLI does not accept an incomplete fact extraction recipe or native reader.
Use PNPM's workspace selection, structured resolved output and native
publish-directory metadata to obtain source project relations; reuse existing
declarations rather than maintaining a second dependency/output manifest. The
assessment's completed bounded directory-join follow-up supplies its recorded
composition evidence. Changes to the reader require their own qualification.
Workflow combines the base/candidate results and computes
impact with the other ecosystems and declarations. Starting in PNPM 12.22.0,
`list --lockfile-only --json` formats directory `file:` `version` fields from
raw display references rather than bare `file:<path>` coordinates, so aliased
(`<pkg>@file:...`) and peer- or patch-qualified (`file:...(...)`) directory
`file:` references are unsupported under the CLI-only reader and fail planning
closed. If a necessary fact cannot be obtained, return the concrete gap to the
owner rather than introducing dependency parsing or changing the selected
integration silently.

## Native Node CI Group

This concrete Node integration contract refines the MLD's selection and transfer
contracts. Source, local and hosted evidence retain their distinct qualification
boundaries.
The group adopts the npm fixture's existing quality/package obligations. Other
native workspace members retain their existing Node executor. Native PNPM impact
is computed over the complete supported workspace before this ownership split.
An unadopted member needs no replacement preset merely to retain its checks.

### Endpoint Responsibility and Selection

The existing `ci-scope` JSON carries `endpoint_owners`, alongside its
retained other-job selections. Each `basis`/`candidate` endpoint carries its exact
`revision` and one `paths` row for every changed coordinate. A row contains
`path`, committed `present`, nullable Git `mode`, and `reasons`; each positive
reason contains `owner`, concrete `target`, `rule`, and source-file coordinates
in `sources`. Confirmed absence has `present=false`, `mode=null` and no reasons.
Multiple legitimate owners remain separate reasons. Native Git supplies entry
presence/mode and committed configuration bytes; missing facts are not absence.
Only changed coordinates are transferred, not another ownership database.

The scope caller produces these endpoint facts once from manifest-path inventory,
native resource and special-job associations. Receivers bind the comparison and
Git entries to their own native comparison; they do not re-admit the same job's
reasons. Python coordinates
provide responsibility for other ecosystem consumers without parsing Python
workspace, dependency or test configuration or selecting Python execution.
The [Python quality and caller mapping](python.md#python-quality-and-caller-mapping) and
[native Python CI group](python.md#native-python-ci-group) own both-endpoint native facts,
the single original mixed plan and candidate execution. Preserve the retained
other jobs' candidate-execution semantics. A basis-only owner explains a
removed input; it does not execute a deleted target. Preserve both general .NET
and AzureAuth owners when applicable and the native
[control-test resource reasons](dotnet.md#control-test-input-routing).

Retired pytest preparation gates and the former Ruby pytest carrier do not give
the control application, managed test tree or Ruby fixture blanket Python
responsibility. Their actual native managed/Ruby and record consumers explain
those coordinates. Existing Python helper and caller bindings still select real
Python consumers, including the passive extraction helper, even when another native owner
also consumes the input. A missing native responsibility or unresolved Python
claim remains a planning failure.

Record responsibility reads only `bindings[].{id,state,path}` from the endpoint's
[record-binding catalog](../../../../../../docs/governance/record-families.yaml) with
the application's YAML parser. It performs no schema validation; the record
checker validates the catalog schema and wildcard namespace coverage, and a
binding-format change must update both readers. Omitted and explicit `current`
states give the same responsibility; `scheduled` gives none. Current binding paths
use the component-aware star grammar from
`eng/scripts/repository_path_patterns.py`; the application matches them with
`Microsoft.Extensions.FileSystemGlobbing`, whose `*` and `**/` semantics agree
for every current binding and are pinned by tests. Unconditional source
conformance is not a positive owner for an arbitrary path.

The endpoint's native `mise tasks ls --json` metadata names the `records:check`
and `records:test` scripts, which, with the checker's shared matcher, receive
record-system responsibility. These scripts, and the matcher the checker
imports, run under their mise tasks rather than as Python group targets, so they
receive no Python caller responsibility. This finite route neither invokes the
checker nor adds CI selections; it does not infer owners for other local
controls, tests or engineering paths. Without the discovered task, these paths
fall back to Python caller responsibility, which the Python group cannot
resolve, so planning still fails closed. A present coordinate with neither responsibility nor a native
consumer remains a planning failure, not a run-everything fallback. Actual
product/control consumption remains independently native.

Source-conformance responsibility for HK configuration comes from the
endpoint's native import graph of root `hk.pkl`: the scope job prepares the
locked mise `pkl` at each endpoint, and `pkl analyze imports` with the
checkout as its root directory names every repository-local module it loads.
Remote package and standard-library modules are not repository coordinates.
The graph is read only when the endpoint commits `hk.pkl`; a failed,
malformed or out-of-checkout read fails planning instead of dropping
responsibility. Directory names and a repository-local Pkl parser do not infer
this responsibility.

Two exact paths that GitHub reads natively own themselves. A present
`.github/CODEOWNERS` receives owner `github`, target `.github/CODEOWNERS` and
rule `native-codeowners-routing`; a present root `.git-blame-ignore-revs`
receives owner `github`, target `.git-blame-ignore-revs` and rule
`native-git-blame-ignore-revs`, because GitHub blame reads that file. Neither
rule matches another path or selects a retained job, and a deleted coordinate
keeps confirmed absence.

Five finite rules cover repository tooling configuration. `renovate.json`,
`.github/renovate/**` and `.github/workflows/renovate.yml` receive owner
`renovate`, target `.github/workflows/renovate.yml` and rule
`native-renovate-configuration`. The manual `.github/workflows/renovate-preview.yml`
controller targets its own workflow and also selects Renovate compatibility.
A present coordinate whose repository-relative path occurs as a complete path token in the endpoint's committed root
`hk.pkl` or `renovate.json` receives owner `conformance`, target
`.github/workflows/ci.yml#conformance` and rule `literal-tooling-reference`.
A complete token is not preceded or followed by a path character, so
`PklProject` does not match `PklProject.deps.json`. This is a literal
reference, not proof that a step reads the file, and it parses no shell
commands: native HK `check --plan --json` reports step status, reasons
and file counts but no per-step files. Imported HK modules keep their native
import route. A present direct child of the root `.github/workflows/` ending in
`.yml` or `.yaml` receives owner `conformance`, target
`.github/workflows/ci.yml#conformance` and rule `native-hk-workflow-lint` when
the endpoint commits root `hk.pkl` and `ci.yml`. HK's `actionlint` step checks
these files; its glob covers workflow YAML under any `.github/workflows/`
directory, and this rule is a fixed copy for the root directory only. A present `*.sh` or
`*.bash` file that the shared `shellcheck`/`shfmt` exclusions do not match
(`**/.github/**`, `**/.specify/**`, `**/generated/**` and the root-only
`.agents/**`) receives owner `conformance`, target
`.github/workflows/ci.yml#conformance` and rule `native-hk-shell-lint` under the
same `hk.pkl` and `ci.yml` condition. This is a fixed copy of those steps' shared
glob and exclusions. The rule adds to, and does not replace, a script's existing owner. A committed `*.py`
file whose first line is `# /// script` with a later closing `# ///` line (PEP
723 inline script metadata) has its `native-python-caller-responsibility`
reason replaced, never added to, by owner `conformance`, target
`.github/workflows/ci.yml#conformance` and rule `native-hk-python-lint` when the
file is not `conftest.py` or under `tests/`, nothing but its `.py` suffix would
give it a Python reason (no retained-job or Python input list, `tests/eng`,
AzureAuth input, enclosing non-root `pyproject.toml` or record task), the shared
`ruff`/`ruff_format` exclusions that can match a Python file (`**/.github/**`,
`**/.specify/**`, `**/generated/**`, the root-only `.agents/**` and
`src/private/lib/scan-restoration/skills/**`) do not match it, and the endpoint
commits `hk.pkl` and `ci.yml`. Other owners are kept. No rule selects a
retained job or adds Python execution.

The last three rules read one committed copy of their HK step names, globs and
exclusions, `Repository/resources/hk-scope-copies.json`, embedded in the control
application. The HK conformance step `hk-scope-drift`
(`eng/scripts/hk_scope_drift.py`, profile `small`, also run by `--all`)
evaluates root `hk.pkl` with the locked Pkl and fails unless each named `check`
step stays in a profile `ci.yml` runs, its glob still matches the copied
suffixes, and its exclusions that can match such a file equal the copied set.
That relevance is conservative and reads only the final segment: `**` counts, a
literal segment counts when it ends with a copied suffix, and a wildcard segment
counts unless the text after its last `.` is a literal ending other than a
copied suffix. Changes to `hk.pkl`, `src/private/lib/hk/**`, the copy, `ci.yml` or
the script select that step.

The Node group joins native PNPM membership and reasons before final owner
validation. Manifest/catalog reads used to
discover an owner do not themselves make those files product execution inputs.
Responsibility and actual product/control consumption remain distinct.

Compute the complete supported PNPM, product NBGV, declaration and control-input
relations at both endpoints, then select their reverse consumers and surviving
candidate work. A changed coordinate may be excluded from the fixture group only
when every relevant present endpoint has positive responsibility and neither
endpoint has a group consumer. Unknown ownership, unsupported relevant entries,
unresolved necessary inputs or failed native reads fail planning. Do not infer
nonselection from arbitrary Git subtraction, filename extensions or HK success.
Explicit full selects all supported adopted checks and retained Node owners; it
still rejects unresolved required facts. An empty plan retains its exact subject.

### Native Control-CLI Inputs

Build and distribute the exact candidate control before product execution. The
candidate must build successfully even when no product checks are selected.
A distinct basis requires its exact checkout and locked native restore, but no
fresh basis compilation or compiler-task log replay. Confirmed absence of the
basis CLI is supported; failed preparation or evaluation is not absence.

Use the endpoint-selected native MSBuild graph to bind the control project's
ordinary owned source region, evaluated file items, explicit reference HintPaths,
imports, locked restore and configuration candidates. Node's independent caller
uses the managed control project as its graph entry; the .NET group consumes the
control node from its existing complete root graph. Follow its evaluated project
references transitively: a file compiled by a referenced provider is a control
input, while an unreferenced project under the same directory is not. The CLI
requires one supported inner dimension. A dependency outside the supported
control projects requires a concrete adapter, not a directory-wide fallback.

Explicit native reference HintPaths retain committed files outside the control
region and use existing native SDK/package provider bindings for external files.
Unadapted response files, additional assembly search paths/modules, linked
resources and indirect key inputs fail explicitly. Native repository-target
validation retains concrete supported producers. The official target-produced
NBGV DLL is a native tool exception, with its existing package configuration and
cache helper contract; Workflow does not discover a business dependency from
that tool DLL or recreate its caching mechanism.

Only the concrete inert control `docs/` subtree and control `README.md` are
excluded from the ordinary native item region. Actual embedded resources, copy
items, package documentation, helper sources, declarations, configuration and
product version inputs retain their consumers. An owner relationship alone does
not make all project records executable inputs. The root record/conformance
checks still own affected architecture and documentation records.

Unused CLI self-version/source-link provenance does not create product edges
solely because a repository commit changes. Retain genuine source, configuration,
imports, helper and caller consumers, paired deletion/rename facts, complete
selected checks and exact candidate/control bindings. Binlogs may remain native
diagnostics; they are not a required input-fact carrier.

Control-test resources retain their separate default Debug native query under
the [.NET contract](dotnet.md#control-test-resource-consumer).
The complete root graph additionally uses CI and locked-restore globals, so it
cannot replace that query without a reviewed context change. Existing endpoint
root restore supplies prerequisites; do not separately restore the test project.
Produce each complete graph once in its own context, reusing its in-memory facts
only when revision, checkout and operation inputs coincide. This is ordinary
invocation reuse, not an artifact cache or replay contract.

### Workflow, Runtime Variants and Results

One static Ubuntu group job follows the existing Windows scope job. Its
uploads expose same-run immutable artifact IDs. The group downloads the scope
selection and the complete candidate control transfer by those IDs, relying on
the native download digest check. Its caller binds the scope comparison to the checked-out candidate before
planning and binds the resulting plan to that comparison. Add no signature,
admission mirror or producer download/readmission loop. Plan every change,
independently of the old coarse Node Boolean. The job runs the transferred
candidate control directly; it does not build the CLI again.

The retained Node matrix depends one-way on scope and this group. Successful
planning supplies explicit retained-member selections/reasons and applicability;
failed/missing group planning cannot become a skip. Exclude exactly the group-owned
fixture using PNPM's native negative directory filter for recursive
typecheck/test/build, while preserving full frozen installation, every eligible
workspace member, if-present typecheck/test behavior and the Hexo packed probe.
The plan supplies
the member list per Node selector; a selector with no retained members performs
no retained setup or execution.
Resolve any real generated-output prerequisite before crossing this boundary.
Do not execute an adopted check again through the retained aggregate owner.

Each selected member has complete build and source-test obligations on every
planned runtime admitted by its `engines.node` lower bound; source tests have
no build prerequisite. The adopted package must admit the configured packaging
runtime, which also requires npm pack after build, followed by contents and clean
installed-consumer checks. Work is projected per member, so variants can have
different check sets.

The Node group plans the runtime variants as described in
[Planned Runtime Matrix](#planned-runtime-matrix); the workflow does not
hard-code them. The committed mise Node tool selection determines the packaging
runtime; its major must occur in the planned matrix, or planning fails. Variants
are a finite nonempty unique ascending list of major `.x` selectors, with no
general matrix include/exclude or dynamic task graph. Keep exact native Node and
PNPM readback for the configured packaging context and major readback for moving
matrix contexts. The planned matrix is the only runtime roster; no second
application-owned roster or largest-major heuristic is permitted. Each runtime
receives the original complete plan and its selected context, but executes only
checks projected onto that runtime. The group omits adopted runtime executions
with no selected checks. Collect every projected required key without
substituting another runtime's success for missing or abnormal results.

Planning obtains lockfile-only native PNPM facts and metadata without installing
product dependencies at either endpoint. Selected execution retains its frozen
product installation. Tool preparation remains a separate prerequisite.

The Node job prepares the committed dotnet, Node and PNPM tools and invokes the
C# Node caller (`ci caller-node`) directly. Native automatic
installation is disabled within this job and the local group's child processes.
Each endpoint explicitly installs its own locked dotnet, Node and PNPM before
use; native version, SDK and verification semantics remain unchanged. This
bounds missing-tool installation, not visibility of other installed tools or
network effects. Preserve the separate retained Node matrix setup.

The configured packaging variant installs through its committed locked context.
Other declared moving matrix selectors have no committed tool lock; only their
finite native unconfigured installation disables locked mode. Subsequent native
execution retains the configured SDK/PNPM locks and automatic-install restriction.

Prepare separate exact candidate materializations, native dependency state and
external scratch for each declared runtime. A build can stamp its tracked
manifest without postpack reset; fresh scratch alone does not isolate source.
Use native checkouts, not application cleanup/recovery logic. An empty product
plan requires no product runtime execution. Root CI retains overall result
ownership; the group and retained executor remain required when applicable.

### Planned Runtime Matrix

This section realizes
[Issue #1508](https://github.com/hcoona/three/issues/1508) under the Delivery
Wave entry "Derive the Node.js CI matrix from declared engines". The owner
decided the rule: the matrix is every LTS major from the lowest version that
satisfies the declared `engines.node`, up to the newest release, plus the newest
Node.js major. Release-schedule data is committed and changes only through
reviewable pull requests, so planning never queries the network and one commit
always plans the same matrix.

**Schedule data.** `eng/node-release-schedule.json` is one UTF-8 JSON object:

```json
{
    "newestRelease": "26.0.0",
    "schedule": {
        "commit": "<40-hex nodejs/Release commit>",
        "releases": { "v24": { "start": "...", "lts": "...", "end": "..." } }
    }
}
```

- `newestRelease` is a released Node.js version, `MAJOR.MINOR.PATCH` with no
  prerelease. Its major is the newest Node.js major (the Current line). An
  announced or alpha line that has no release yet is never the newest major.
- `schedule.releases` is the verbatim `schedule.json` object of
  [nodejs/Release](https://github.com/nodejs/Release) at `schedule.commit`.
  Planning reads only keys matching `^v(0\.[0-9]+|[1-9][0-9]*)$` and whether a
  row has a nonempty `lts` member. It ignores dates, `codename`, `alpha` and
  other members.
- The C# reader is the typed contract. A missing file, invalid JSON, unknown
  top-level member, invalid version or commit, or a duplicate or invalid key
  fails planning.

The schedule alone cannot select the newest major without a clock, because it
lists majors before their first release. `newestRelease` records that fact as
committed data instead.

**Updates.** The existing self-hosted Renovate workflow updates the file. There
is no new scheduled workflow or write-capable token. `renovate.json` adds two
regex custom managers for this file:

- `newestRelease` uses the `node-version` datasource with `semver` versioning
  and a dependency-scoped `ignoreUnstable: false`. The datasource marks every
  non-LTS release `isStable: false`, and Renovate's update filter honors that
  flag independently of versioning, so `semver` alone would not propose the
  Current line until it enters LTS. An explicit `allowedVersions` of
  `/^v?\d+\.\d+\.\d+$/` keeps prereleases out; the datasource returns
  `v`-prefixed upstream versions. A Renovate contract case, using
  upstream-prefixed versions, proves that a released, not-yet-LTS major is
  proposed. Only major updates are proposed.
  They follow the existing rule for manually reviewed Node major updates, so
  they are not automerged.
- `schedule.commit` uses the `git-refs` datasource for branch `main` of
  `https://github.com/nodejs/Release` as a digest. A post-upgrade task, added to
  the global `allowedCommands` and the manager's file filters, downloads
  `schedule.json` at the new commit and rewrites `schedule.releases`. A monthly
  Renovate schedule bounds noise from unrelated upstream commits. These pull
  requests automerge through GitHub after the required `Validate` check
  qualifies the resulting matrix.

A successful Renovate run in the monthly window whose logs show that
`nodejs/Release` was checked and no update was found is the expected no-PR
outcome. The GitHub Actions run and its logs are the evidence; no separate
audit artifact or recurring manual review is required. If no successful run
occurs in the window, the run fails, or its logs do not establish that the
dependency was checked, investigate using the existing GitHub run record and
manually review the upstream schedule if needed.

Network access happens only inside Renovate at update time. The planned matrix
changes only when a reviewed data, engines or mise change merges, and that
pull request's CI qualifies the new matrix.

**Algorithm.** Planning reads the candidate commit only and evaluates no date or
wall-clock time:

1. Read the engines inputs and derive the lower-bound major `L` by the
   combination rule below.
2. Let `N` be the major of `newestRelease`.
3. Fail if `L > N`, or if any major `m` with `L <= m <= N` has no `v<m>` row.
4. The matrix is `{ m : L <= m <= N and v<m> has nonempty lts } ∪ {N}`, in
   ascending order. Major `m` is rendered as selector `m.x` and variant key
   `node<m>`.
5. Fail if the packaging major from mise is not in the matrix.

An LTS major is a major whose schedule row designates LTS. The decision does not
depend on whether the LTS date has already passed. Today this means even majors
before 27 and every major from 27, following the upstream schedule. Comparing
dates would need a "now" that the commit does not fix. It would also briefly
drop a line: for example, Node.js 25 was released before 24 entered LTS. An LTS
major stays in the matrix after its end of life while the declared engines still
admit it. Narrowing then requires an engines change. With today's data
(`L = 22`, `N = 26`) the matrix is `22.x`, `24.x`, `26.x`, which is identical
to the former literal workflow matrix.

**Engines inputs.** Inputs are the root `package.json` and every importer in the
candidate's native PNPM workspace facts. The roster is complete and independent
of change selection, so the matrix depends on the commit alone. Each input must
declare `engines.node` as exactly one `>=MAJOR[.MINOR[.PATCH]]` comparator. The
lowest satisfying major of that range is `MAJOR`. A missing `engines.node`, any
other range form, or an unreadable manifest fails planning. Supporting further
range grammar is a reviewed reader change, not a fallback.

Current inputs declare `>=22` (root, Hexo renderer, Steam exporter),
`>=22.6.0` (the three IM ACP gateway proofs of concept) and `>=24.0.0` (the
adopted npm fixture). The fixture is a selected member: it is the group's
adopted package, and its range excludes `22.x`, so it runs on `24.x` and
`26.x`.

**Combining differing ranges (owner decision recorded in
[Issue #1508](https://github.com/hcoona/three/issues/1508)).** The owner chose
C: the matrix uses the union rule, and each variant executes only workspace
members whose declared `engines.node` lower major it admits. Today the adopted
fixture's `>=24.0.0` excludes it from `22.x`; members declaring `>=22` or
`>=22.6.0` remain eligible for that variant.

- **A. Lowest minimum (union).** `L` is the smallest input major (22 today).
  Every member runs on every planned major. This keeps today's coverage,
  including the fixture on 22 outside its declared range.
- **B. Root manifest only.** `L` comes from the root `package.json` (22 today).
  Member ranges are not inputs. A member range below the root range is never
  qualified.
- **C. Union with per-member filtering (chosen).** The matrix is as in A, but
  each variant runs only members whose range admits it. The adopted package's
  configured packaging runtime must satisfy its own range.
- **D. Highest minimum (intersection).** `L` is the largest input major (24
  today). The matrix becomes `24.x`, `26.x` and drops the 22 coverage that most
  members declare.

**Plan and workflow.** The runtime readback keeps its variants and adds the
schedule commit, `newestRelease`, the global derived lower bound and each
workspace member's lower bound as provenance. Its
sources become `eng/node-release-schedule.json`, `mise.toml`, `mise.lock` and
the engines manifests, replacing the workflow matrix. The schedule file and
every manifest that contributes an `engines.node` range are shared Node inputs
for every member, like the other root inputs: under the union rule one
manifest can change the matrix for all members, so a change to any of them
selects every member and qualifies it on the new plan. A scenario test changes
one member's `engines.node` and asserts that all members are selected on the
resulting matrix, each only on eligible variants. `node-group`
always emits the complete runtime plan, including when no retained work is
applicable, as the single-line JSON output `node_versions`, the ordered
selector array. `node-tests` consumes it as
`matrix.node-version: ${{ fromJSON(needs.node-group.outputs.node_versions) }}`.
The group emits retained member directories keyed by selector; a matrix job
with an empty member list succeeds without setting up tools or executing
retained checks.
The reader requires that exact expression and rejects a literal list. A failed
group or a missing or malformed output fails matrix evaluation; it cannot
become a skip, and Validate observes the failure.

Job names keep the form `Test & Build (Node.js <selector>)`. These names change
with the plan, so no ruleset entry may name them. Every matrix job gates merge
only through Validate (Issue #1511), and the ruleset names no Node.js matrix
context.

Validate this section with algorithm cases: current data; a new Current major;
odd and even majors before 27 and the all-LTS schedule from 27; an end-of-life
lower bound; `L > N`; a missing row; an unsupported or missing range; a
packaging major outside the plan; and the chosen range combination. Add data
reader cases for each failure above and a workflow contract case for the
`fromJSON` consumer.

### Fixture Ownership and Changed-Source Qualification

The native member lives at
`tests/private/app/workflow-delivery/fixtures/products/hcoona-release-smoke-npm`
with its ordinary package coordinate, PNPM membership/importer, relative quality/
unit declarations and native version/operation inputs. The C# Node repository
reader (`NodeRepositoryReader.cs`), fixture-sensitive tests, MSBuild resources,
current ordinary Release callers and workflow environments use that location.
Changes update actual producers and consumers atomically, preserving script,
version, legal and configuration input roles and native endpoint identity.
There is no duplicate fixture, old-basis mapping or mutable compatibility alias.
Historical readers retain original bytes and Git-pinned producer identities.
A source-path change does not authorize Release execution; unresolved current
consumer mapping blocks the dependent change.

For affected changes, validate transitive/removed/native local inputs, dependency-edge
changes, source moves/deletions, selected unadopted members, explicit full/empty
plans, genuine shared/control inputs and unrelated owned Node/C#/Python/record
nonselection. Validate native NBGV helper/configuration classification, evaluated Reference HintPaths,
compiler file properties, analyzer/configuration inputs, generated/pinned input
classification and supported copy roles. Unsupported indirect control inputs must
fail explicitly. Qualify the retained endpoint graph and separate Debug resource
query under their actual SDK globals, including additions/deletions, unavailable
facts and cross-checkout original-plan execution. Then validate the changed-code
hosted transfer, retained filter and every planned obligation. These are changed-source
qualification conditions, not transferable acceptance from an earlier source or
permission to revive the stopped Node campaign. A necessary native capability gap
returns to the owner.

## npm Release and Destination Completion

The MLD's [post-publication completion](../design/release.md#post-publication-completion)
contract applies to these destinations; this table owns their concrete
conditions and observation.

| Existing destination/use  | Native completion conditions to preserve                                                                                         | Post-publication observation                                                                                                     |
| ------------------------- | -------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| GitHub Packages npm Buddy | Scoped package/version, intended repository association/access and original tarball; native non-overwrite/duplicate semantics    | Package control, version manifest naming the exact version, downloaded tarball size/SHA-256 equal to the original                |
| npmjs Official            | Exact public package/version metadata and original tarball or authoritative absence; native non-overwrite of a published version | Public version metadata naming the exact version, downloaded tarball size/SHA-256 equal to the original; dry run is hypothetical |

The [concrete npm Release integration](#concrete-npm-release-integration)
owns complete selected preparation,
native package-control/exact original-byte reads, Environment on the actual
publisher, one standard native upload, separate no-write registry readback and
complete common result. Its source-only validation does not qualify a new
hosted Live invocation. Historical acceptance readers retain their actual pinned
native producer source; they do not authorize replay.

## Concrete npm Release Integration

This section records the implemented npm Release behavior; it adds no
obligation beyond the code it cites.

- **Units and caller.** [`ReleaseUnitCatalog`](../../Ecosystems/ReleaseUnitCatalog.cs)
  discovers `hcoona-release-smoke-npm` and `hexo-renderer-asciidoc` from their
  committed `workflow-delivery.release-unit.yml` declarations. The
  product-neutral caller
  [`workflow-delivery-v3-npm-release.yml`](../../../../../../.github/workflows/workflow-delivery-v3-npm-release.yml)
  takes `registry` (`github-packages` or `npmjs`), `unit` and `dry-run` inputs
  and binds the unit through concurrency, preparation, observation, publication
  and verification. `ReleaseUnitCatalog.AdmitNpm` accepts GitHub Packages only as
  Buddy and npmjs only as Official, rejects live Official for the smoke unit and
  applies `ReleasePolicy.RequireEligible` before preparation, in the request job
  and in each publisher.
- **Channel package names.** The smoke unit keeps its committed scoped name on
  both registries. `hexo-renderer-asciidoc` commits the unscoped npmjs name; for
  Buddy, preparation runs `pnpm pkg set name=@hcoona/hexo-renderer-asciidoc`
  in the disposable checkout before packing, so the Buddy archive differs from
  the Official archive only in its `name`. The rename is never committed and
  there is no cross-channel equivalence check.
- **Unit recipes.** The smoke unit runs build then test and installs its
  dependency-free archive offline. `hexo-renderer-asciidoc` runs its adopted
  Vitest suite before its build (its packed-artifact test deletes `dist`), then
  packs once; NBGV's `prepack` stamps the `version.json` projection
  (`4.0.0-beta.<height>`) and `postpack` restores the placeholder. The
  contents check accepts its declared registry dependencies and peer, `main`
  `./dist/index.cjs` and the channel name. Its clean consumer installs the
  original with lifecycle scripts disabled and registry dependencies (and the
  `hexo` peer) resolved from the public npm registry without credentials, then
  imports the ESM entry, requires the CommonJS entry and renders one heading
  ([`NpmPreparation`](../../Release/NpmPreparation.cs)). It neither reopens the completed npm
  proving work nor authorizes publication, dispatch, authentication or access
  changes. Changes follow the
  [shared review core](../design/release.md#release-integration-review).

- **Endpoints.** GitHub Packages Buddy observes package control at
  `https://api.github.com/users/hcoona/packages/npm/<unscoped name>` and
  metadata and tarballs for `@hcoona/<unscoped name>` at `https://npm.pkg.github.com`
  ([GitHub npm observation](../../Destinations/GithubNpmObservation.cs)).
  It accepts only HTTPS port 443 on those hosts and the GitHub package storage
  hosts. [npmjs Official observation](../../Destinations/NpmjsObservation.cs)
  reads only `https://registry.npmjs.org`. Both enforce their chosen origins
  through the [shared destination HTTP session](../../Destinations/Http/DestinationHttp.cs).
  Read evidence identifies a resolved tarball location by its SHA-256
  fingerprint, not by a reusable URL.
- **Observation bounds.** Each observation has a 60-second operation deadline
  and a 20-second deadline per request including its body, with metadata bodies
  limited to 1,000,000 bytes. The GitHub reader attaches its Bearer credential
  only to `api.github.com` and `npm.pkg.github.com`; npmjs reads are public.
  Both use the shared registry client and redirect contract in the
  [MLD](../design/release.md#registry-observation-and-retention).
- **Preparation tools.** Node and PNPM follow the root
  [locked tool selection](common.md#locked-tool-selection)
  ([NpmPreparation](../../Release/NpmPreparation.cs);
  [NpmPreparationTests.cs](../../../../../../tests/private/app/workflow-delivery/Release/NpmPreparationTests.cs)).
- **Publication.** After a fresh observation finds the version absent and the
  original unchanged, each publisher runs one native upload with no inherited
  environment, then observes again. Exact state needs no write, other states
  block it, and an abnormal native outcome permits reads but never another
  upload. GitHub Packages runs
  `npm publish <original> --registry https://npm.pkg.github.com --tag buddy-sha-<revision> --ignore-scripts --fetch-retries=0`
  with a 120-second deadline and the job token
  ([GithubNpmPublication `PublishAsync`](../../Destinations/GithubNpmPublication.cs)).
  npmjs runs
  `npm publish <original> --registry https://registry.npmjs.org/ --access public --provenance --tag <tag> --ignore-scripts --fetch-retries=0`
  with a 180-second deadline and npm trusted publishing: it receives only the
  Actions OIDC request context and provenance variables, empty npm
  configuration and no registry token. The bundled npm CLI must be at least
  11.5.1 and Node at least 22.14.0, as npm trusted publishing requires. A stable
  version uses tag `latest`; a prerelease uses its first prerelease identifier
  (`beta` for `4.0.0-beta.<height>`) so it never moves `latest`
  ([NpmjsPublication `PublishAsync`, `DistTag`](../../Destinations/NpmjsPublication.cs)).
- **Permissions.** In the caller, only `publish-github-packages`, behind the
  `workflow-delivery-v3-npm-github-packages` Environment, has `packages: write`,
  only `publish-npmjs`, behind the `workflow-delivery-v3-npm-npmjs`
  Environment, has `id-token: write`, and only Official `publish-github-anchor`
  (serialized by `workflow-delivery-github-release-<unit>` after `publish-npmjs`
  acknowledges upload or `observe` establishes `npmjs` already exact) has
  `contents: write` to create `release/<unit>/v<version>` and attach
  `<unscoped-name>-<version>.tgz` with the bounded `CHANGELOG.md` body; Official
  preparation of public units fails closed when `CHANGELOG.md` lacks the
  required section, while Buddy creates neither tag nor GitHub Release. The
  observation and verification jobs
  have `packages: read` and pass the job token only for GitHub Packages (plus
  read-only `observe-github-anchor` on Official). The
  concurrency group is the registry/unit pair without cancellation. The npmjs
  trusted publisher must name this workflow file and Environment.
- **Non-overwrite.** GitHub Packages' and npmjs' native non-overwrite and
  duplicate semantics are relied on as stated in the completion table above;
  the application adds no reservation or replacement.
- **Validation cases.** Controlled tests cover single publication under current
  native state, an abnormal upload with observed business state and a
  substituted original
  ([GithubNpmPublicationTests.cs](../../../../../../tests/private/app/workflow-delivery/Release/GithubNpmPublicationTests.cs),
  [NpmjsPublicationTests.cs](../../../../../../tests/private/app/workflow-delivery/Release/NpmjsPublicationTests.cs),
  which also covers the trusted-publishing environment, tool minimums and tag);
  per-unit order, rename, metadata and consumer
  ([NpmPreparationTests.cs](../../../../../../tests/private/app/workflow-delivery/Release/NpmPreparationTests.cs));
  exact identity and original bytes, longer or different bytes, absence,
  incomplete metadata, oversized responses, deadlines and cancellation
  ([GithubNpmObservationTests.cs](../../../../../../tests/private/app/workflow-delivery/Release/GithubNpmObservationTests.cs),
  [NpmjsObservationTests.cs](../../../../../../tests/private/app/workflow-delivery/Release/NpmjsObservationTests.cs)).
- **Non-claims.** These checks do not establish current token reach, trusted
  publisher or Environment configuration, OIDC exchange, provenance,
  live registry behavior or a new publication. An npmjs dry run makes no live
  completion claim.
