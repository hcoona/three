# First-version requirements

Basis: [Maintainer CLI decision](../../../../repo/docs/02-architecture/adr/0004-package-eng-as-a-dotnet-tool.md#cli-review) and [catalog responsibilities](../../../../repo/docs/02-architecture/adr/0009-distinguish-groups-components-and-projects.md#decision).

The [agreed scope](../README.md#intent-and-constraints)
sets the two commands and the delivery format. The guarantees
below translate existing repository rules into observable outcomes.
Evaluate each command on one stable checkout. A complete catalog can
be empty. If [catalog evaluation](../04-contracts/catalog-evaluation.md)
fails or a read error could hide a competing claim, neither command
can establish uniqueness.
Distinguish this from a primary project that is known to be missing
or invalid and supplies no usable ID. Identify the failing input and
distinguish absence, unreadable data, invalid declarations and
unsupported formats in [diagnostics](../04-contracts/project-inspection.md#registration-and-diagnostics).

Use the [registered owners](../../../../repo/docs/02-architecture/repository-layout.md#registration)
and their [local suites](../../../../repo/docs/01-governance/component-classification.md#tests).
[Policy selection and comparisons](../../../../repo/docs/03-requirements/groups.md#group-005)
use these facts elsewhere. Neither requires another first-version command.

## Command outcomes

Both commands provide a [structured result](../04-contracts/command-results.md).
Exit successfully only for a complete answer or a passing verification.
Distinguish a definite rejection from an incomplete check. When evidence
is incomplete, retain established findings without guessing the rest.

A lookup can identify a configuration or deployment without a source
owner. This is a complete answer when all applicable guidance is known.
If guidance or the local test root cannot be supplied reliably, keep
an independently confirmed owner and identify the gap. Withhold the
owner when the missing evidence could change the ownership decision
itself. Check the [result scenarios](../06-acceptance/first-version.md#command-results).

## ENG-001

A contributor can use `eng context <path>` on source or a test to locate
its registered owner, the owner's local test root when present and
relevant guidance. Return a Component ID and its primary project for
a component, a Group Path for a group, or the root and participant IDs
for a [joint contract](../../../../repo/docs/03-requirements/joint-contracts.md#joint-001).
Preserve the owner type even when the identifiers are identical.
A component with no tests remains discoverable. A test lookup identifies
the owner of its suite, not the components it exercises.

For a project declaration, identify the [Project Path](../../../../repo/docs/01-governance/traceability.md#identifiers-and-references),
its owner and whether it supplies the Component ID. A group test returns the group,
even if it exercises several members. A suite without a separate
project still resolves through its local test root. A file under
`tests/` can support a suite without containing runnable tests.

### Path boundaries

Accept an existing file or directory in the current checkout. Resolve
relative arguments from the caller's working directory. An absolute
path to the same location yields the same answer. Use the spelling on
disk. A name that the filesystem cannot resolve is a failed lookup.

For this first version, use paths that stay inside the checkout without
crossing a symbolic link or Windows junction below its root. Check the
whole route, including the last segment. A later `..` cannot cancel a
missing segment, a link or an excursion outside the checkout. Report
the failing segment and withhold the owner and guidance. An ordinary
path to the target can still succeed. This keeps one location for both
ownership and inherited instructions. The [filesystem probes](../../verification/README.md#filesystem-observations)
show how these can diverge through an alias.

For ordinary files and directories, take the deepest registered root
enclosing the location, comparing whole path segments. Include the
queried directory itself. Establish that boundary before checking the
owner's identity. A broken or disputed child still separates its files
from the parent. A root with a [case collision](../../../../repo/docs/01-governance/component-classification.md#reviewing-an-identity)
cannot supply a unique owner even on a case-sensitive filesystem.
Only the owner's direct `tests/` in its asset directory is its local test
root. [ENG-007](layout.md#eng-007) adds explicit repository locations and
reserves unclaimed child slots; do not fall back to a parent there.

### Lookup outcomes

Use the complete catalog and the identities needed to establish
uniqueness. If a competing claim could be hidden or the requested
owner is missing or ambiguous, explain the failure and withhold the
owner. Otherwise return the owner and its usable local test root if
present. Report local problems such as an inaccessible test root.

An ordinary file needs only its [enclosing boundary](#path-boundaries).
Its name, extension and selection by a test runner do not determine
ownership. A lookup must work without independent discovery of unrelated
files. Adding an unregistered helper elsewhere leaves this answer
unchanged. Use [catalog verification](#eng-002) for checkout-wide findings.

Exercising another component does not change test ownership. For a
[configuration-only workspace manifest](#shared-configuration) or a known
[deployed copy](../../../../repo/docs/02-architecture/apm-packages.md#source-and-consumer),
report its role without an owner. If a workspace manifest
also declares a project, apply the normal registration and lookup
rules to that project.

For a missing, unregistered, multiply claimed or misplaced project,
identify the problem and withhold the owner even when the enclosing
directory has an unambiguous owner. Inspect that declaration and its
applicable evidence directly.

### Guidance

List authored `AGENTS.md` paths in order from the repository root down to
the queried directory or file's parent. Crossing into a child keeps
enclosing instructions. For a query at or below the owner's local test
root, also list its `tests/README.md` if present. Exclude sibling
instructions and those inside installed copies. If a guidance file is
linked or unreadable, identify the gap without following it or claiming
complete guidance. A guidance gap alone has no effect on catalog
verification. Report locations without running skills, hooks or review
tasks. Check the [path scenarios](../06-acceptance/first-version.md#path-boundaries)
and [paired lookups](../06-acceptance/first-version.md#eng-001).

## ENG-002

A reviewer can use `eng verify catalog` to identify missing registrations
or files, roots or declarations outside their scope, conflicting roots,
[duplicate Component IDs](../../../../repo/docs/01-governance/component-classification.md#reviewing-an-identity)
and misplaced test projects. Report the affected files or directories.
Distinguish a failed catalog evaluation from individual defects. Both
prevent successful verification.

A valid owner can have no tests. On a conforming checkout each existing
suite must resolve through ENG-001 to its unique owner.

Compare registered roots segment by segment without regard to case.
Compare Component IDs the same way after applying the ecosystem's identity
rules. Preserve the on-disk spelling and the Component ID in results. A
collision in either comparison invalidates both claims. A group and a
component may share a name at distinct roots. See the
[collision cases](../06-acceptance/first-version.md#case-collisions).

Check [nested boundaries](../../../../repo/docs/03-requirements/groups.md#group-004)
across the complete catalog. Reject any registered root at or below
another owner's direct `tests/`, using the same case-insensitive segment
comparison. Reject a component whose declared direct group disagrees with
its enclosing group or parent component. Keep the offending boundary visible
but withhold its owner. Report a test tree conflict to the enclosing
owner and omit that test root from its answer. Paths elsewhere in the
suite keep their owner and applicable guidance. Check the
[catalog boundary cases](../06-acceptance/first-version.md#catalog-boundaries).

Check that every joint participant ID identifies one unambiguous component.
Reject roots nested beneath a joint contract, including owners declared
through another catalog map. Never infer membership from references.
Check that each registered root is an existing directory, including a
group or joint contract with no projects. An owner's local test directory is optional.
Apply the [path boundary check](#path-boundaries) to both and to project
declarations. A link in any of these paths fails verification. A linked
primary project cannot supply an ID. A linked test root cannot supply
a suite. Do not descend into directory links during discovery or treat
an unrelated link as a catalog defect. See the [directory cases](../06-acceptance/first-version.md#directory-evidence).

### Test locations

Apply [owner-local placement](../../../../repo/docs/02-architecture/adr/0005-keep-tests-with-their-owner.md#decision)
before interpreting test names. An owner's direct `tests/` counts even
when it contains only manual cases. A second `tests/` within that suite
adds no test root. Even an invalid child registration marks a boundary
for lookups. Inspect candidate files independently in all of these locations.

Verify placement when a project explicitly declares itself a
test project, for example through `MSTest.Sdk` or an unconditional
`IsTestProject=true`. Require registration and placement within its
owner's local test tree. Check the declaration independently of other
files in the directory. A misplaced project cannot change their owner.

Leave selection to the native tools. A filename, a directory elsewhere
named `tests` or a search setting such as pytest `testpaths` supplies no
test project declaration. Review the [suite's actual purpose and
placement](../../../../repo/docs/01-governance/component-classification.md#tests)
against the requirement, including manual suites and loose test files.
Never execute a runner, import a test module or evaluate build logic to
decide ownership. See the [placement scenarios](../06-acceptance/first-version.md#test-locations).

### Discovery

Compare the [registered projects](../../../../repo/docs/03-requirements/groups.md#discovery)
with projects observed independently in the checkout. Inspect
authored `*.csproj`, `*.gemspec`, `pyproject.toml`, `package.json` and `apm.yml`
files, including nested declarations, tracked files and non-ignored local
additions. Check the whole snapshot so an omission stays visible after
the introducing change.

Use the current files even when staged contents differ. A tracked path
can have been deleted. An ignore rule cannot hide a tracked file or
excuse checking an explicit registration. Apply ordinary ignore rules
to other local additions. Keep [direct queries](#lookup-outcomes)
independent of this enumeration, including queries of ignored deployments.
Check the [inventory cases](../06-acceptance/first-version.md#checkout-inventory).

Establish what each file represents independently of its registration.
Report the path and the evidence behind any failure.

| Finding | Effect on verification |
| --- | --- |
| Project | Require exactly one registration at its owner. Report a missing registration even inside a registered parent. |
| Configuration only or verified deployment | Reject a registration that points here, even if the file contains a usable name. |
| Unresolved | Fail verification as incomplete. Identify unreadable, malformed, unsupported or conflicting evidence. Neither adding a registration nor ignoring the file resolves the uncertainty. |

If enumeration fails, identify the affected scope and fail verification
as incomplete. Only a complete scan can report missing registered files.
An observed but unresolved file is present. Its direct lookup
withholds the owner. Follow the [lookup rules](#lookup-outcomes) for
other paths.

### Project declarations

Apply these criteria to authored files after accounting for
[copies and fixtures](#copies-and-fixtures). Discovery covers the
formats below. A successful check makes no claim about projects declared by
other means. The [native tool probes](../../verification/native-discovery.md)
show why a name, a private flag or a dependency reference alone cannot
settle ownership.

| File | Evidence for a project | Cases to distinguish |
| --- | --- | --- |
| `*.gemspec` | A [literal specification constructor](../04-contracts/project-inspection.md#ruby-gems). | A dynamic or unsupported declaration remains unresolved. An adjacent Gemfile configures the bundle, not a second component. |
| `*.csproj` | An MSBuild `Project` document, even without an SDK attribute or an incoming reference. | A malformed document or unexpected root is unresolved. |
| `pyproject.toml` | A `[project]` table unless it describes only a shared tool environment. An application or build target counts even when uv skips installation. | Tool settings or dependency groups alone are configuration. A build backend alone leaves the project's purpose unresolved. |
| `package.json` | A named package, including a private one, unless it only manages workspace members. An entry point such as `exports`, `main` or `bin` also identifies a package. | A `type` setting alone is configuration. A workspace root can also ship its own package. |
| `apm.yml` | The manifest belongs to an authored bundle with a sibling `SKILL.md` or authored APM primitives. | A workspace that only selects dependencies and deployment targets is a consumer. A bundle can have dependencies too. |

Check the owner against the local boundary, including suites owned by a
group or joint contract. Reject a claim by a parent across a nested component boundary.
Only a primary project must supply a [Component ID](../../../../repo/docs/01-governance/component-classification.md#component-identity).
Registration uses the same list for helpers and test projects. Neither
command selects tests to run. Discovery must leave the checkout unchanged
and must not execute candidate project code.

### Shared configuration

Treat tool settings alone as configuration. For a named environment,
require positive evidence of shared use.

| Shared use | Observable evidence |
| --- | --- |
| [Repository scripts](../../../../repo/docs/01-governance/repository-checks.md#repository-scripts) | The [environment](../../../../pyproject.toml) supplies development groups and shared tool settings, disables packaging and limits project metadata to name, version and interpreter constraint. |
| Node.js workspace | A private workspace explicitly selects members and supplies only workspace configuration and development tooling. |
| [APM consumer](../../../../repo/docs/02-architecture/apm-packages.md#source-and-consumer) | The manifest selects dependencies and deployment targets. The authored bundles live elsewhere. |

Check for independent project use first. A package export, application
entry point or authored bundle keeps its registration obligation.
Location, `private` and `package = false` alone grant no exemption.
Report unresolved evidence when the role cannot be established.

The maintainer reviews uses that the checkout cannot distinguish, such
as running an application from a shared environment through an external
command. An unchanged manifest can acquire a new purpose. Express that
use in the project and update its registration together. A
successful scan cannot establish exclusive use outside its observations.

### Copies and fixtures

Both commands assume a valid [APM lockfile](../../../../apm.lock.yaml) when
using its `deployments` records. [APM](../../../../repo/docs/02-architecture/apm-packages.md#install-and-update)
validates the lock and deployment ownership separately. Neither command
requires an APM installation or audit to interpret those records.

For a file in the workspace, look up its exact `project-relative` path
in `deployments` and compare its current SHA-256 digest with the
recorded `content_hash`.

| Evidence at this path | Result |
| --- | --- |
| No file record | Apply ordinary discovery, even if the directory or an identical file elsewhere has a record. |
| Both digests available and equal | Identify a deployed copy. Independent evidence of project use at this path makes the result unresolved. |
| File record present but either digest is unavailable or the digests differ | Report the file as unresolved. |

An ignored deployment need not exist for catalog verification. Apply
the same matching rule when querying an installed file directly. See the
[deployment cases](../06-acceptance/first-version.md#deployment-records).

Keep test inputs such as [`Project.csproj.in`](../../../../repo/tests/fixtures/Project.csproj.in)
outside the [supported filename patterns](#discovery). A suite can create the
native file in a temporary directory. Reviewers check how the suite
uses its data. A file named `Orders.csproj` in `tests/fixtures/` still
undergoes ordinary discovery, even if a test
[embeds it as a resource](../../verification/native-discovery.md#msbuild).

Check the [discovery cases](../06-acceptance/first-version.md#discovery)
independently of agreement between commands.

## ENG-003

A contributor can install the packaged [.NET tool](../../../../repo/docs/02-architecture/adr/0004-package-eng-as-a-dotnet-tool.md#decision)
and use both commands without running the CLI from its source project.
For local development, a contributor can
install and run an uncommitted edit without changing the package version
or publishing it. The [installation experiments](../../../../repo/docs/02-architecture/adr/0004-package-eng-as-a-dotnet-tool.md#confirmation)
show why the check needs to observe which build actually runs.
Check the [installed command](../06-acceptance/first-version.md#eng-003)
in a clean environment.

## ENG-004

Both commands read the selected [checkout](../../../../repo/docs/02-architecture/adr/0010-evolve-the-catalog-and-eng-together.md#decision)
on each invocation. Include local edits in development. In CI use the
exact revision under test, including a merge revision when applicable.

Use an existing matching `eng`, including an installed tool. Switching
commits or worktrees and editing ordinary projects or registrations
require no build or installation while the tool's effective inputs stay
the same. Reevaluate the catalog and inspect the current files even
when the same executable runs twice.

A change to the reader, validation rules or a build dependency can
require a different executable even at the same Git revision and
package version. A matching local build can run directly without
replacing the installation. Neither command implicitly installs,
updates or publishes a package.

If a matching executable is unavailable or cannot be identified or
started, report the problem. A failed build must never cause a retry
with a stale installation. Check the [reuse and failure cases](../06-acceptance/first-version.md#eng-004).

## Open questions

- Which other shared paths and guidance sources should ENG-001 recognize
  beyond the [initial cases](#guidance)?
- What happens if the checkout changes during a command?
