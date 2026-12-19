# Implementing the first two commands

A [local lookup](../02-architecture/ownership.md#where-the-commands-diverge)
needs all potential identity claims but no checkout-wide discovery.
The two command paths reflect that distinction.

## Projects and dependencies

[eng.csproj](../../src/eng.csproj) builds the [private .NET tool](../../../../repo/docs/02-architecture/adr/0004-package-eng-as-a-dotnet-tool.md#decision).
[Eng.Tests.csproj](../../tests/Eng.Tests/Eng.Tests.csproj) references it
and runs [MSTest](../../../../repo/docs/02-architecture/adr/0006-select-the-initial-ecosystem-toolchains.md#decision)
without shipping tests in the package. Both belong to [eng](../../../../repo/repoCatalog.pkl).

Follow the [version policy](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_03_dependency-version-management.md)
in the project files. Commit the [application](../../src/packages.lock.json)
and [test](../../tests/Eng.Tests/packages.lock.json) locks and use
[locked restore](https://learn.microsoft.com/en-us/nuget/consume-packages/package-references-in-project-files#restore-behavior-with-lock-file)
for checks. See the [parser probes](../../verification/catalog-inputs.md#file-format-parsers)
for the behavior of the selected dependencies.

## C# boundaries

[Program.Main](../../src/Program.cs) parses the command and owns stdout
and the process exit. `RunAsync` accepts the original working directory
and injectable process and filesystem operations so tests can supply failures.

| Operation | Inputs and return value | Permitted effects |
| --- | --- | --- |
| `Checkout.OpenAsync` | Caller directory → worktree root and caller location, or a diagnostic | Ask Git for the root. Keep the working directory of the parent process unchanged. |
| `CatalogReader.ReadAsync` | Checkout → accepted catalog or evaluation failure | Run the [typed export](../04-contracts/catalog-evaluation.md#evaluation-result) once. |
| `ProjectInspector.Inspect` | File bytes and supporting observations → role, identity evidence, explicit test declaration and diagnostics | Parse in memory. Keep registration out of classification. |
| `Checkout.ReadClaims` | [Registrations](../../src/Registration.cs) → primary observations | For context, read the registered primaries and their supporting files without enumerating the checkout. |
| `Checkout.ReadLocal` | Catalog, primary observations and raw argument → route, file evidence, local test directory and guidance | Inspect the requested location, relevant ancestors and supporting files. |
| `Checkout.ReadInventoryAsync` | Catalog → file observations, registered directories and enumeration coverage | Enumerate the checkout and inspect the union with registered paths. |
| `Ownership.Context` | Claims and local observations → command result | Pure. Its signature has no inventory parameter. |
| `Ownership.Verify` | Claims and inventory → command result | Pure. Keep the scan findings and directory failures together. |

The decision methods implement [`LocalResponse` and `VerifyResponse`](../../specs/CommandProtocol.tla).
Both use the same [registration and identity rules](../../specs/CatalogOwnership.tla).
Apply [`CheckPlacement`](../../specs/ContextPaths.tla) to the queried
declaration or the full inventory respectively. Verification derives
identity claims from the inventory, including failed reads. Never build
a collision index from one read and verify a different observation.
For a context query, validate the caller's route before reusing a
primary observation, including a failed read.

### Representing the observations

- [Scope](../../src/Registration.cs) gives every owner a root, kind
  and direct project list. [RepositoryScope](scopes.md#navigation) is
  the navigation root, not a project owner. Only a `RegisteredScope`
  can register projects. Only `ComponentScope` has a primary or a
  direct `GroupScope` reference. `JointContractScope` carries references,
  not members. Keep invalid children visible as boundaries. In
  [CheckParticipants](../../src/Ownership.cs), resolve the canonical IDs
  after indexing conflicting roots, identities and illegal nesting.
  A reference never contributes another identity or instruction path.

- Keep the raw argument until [segment traversal](../04-contracts/checkout-access.md#checkout-and-path)
  finishes. Represent a resolved `RepoPath` by its slash-separated spelling
  and compare whole segments. Keep owner-relative `ProjectPath` separate.
  Resolve group members against the group and projects against their owner
  exactly once. Use ordinal equality for resolved paths and separate
  `OrdinalIgnoreCase` indexes for root and normalized ID conflicts.
- Keep every catalog declaration, including invalid owners. Index roots,
  typed owner identities and manifest paths to **lists** of claims. Select
  the deepest declared boundary before checking its identity. A project
  claim retains its owner declaration, relative path and primary flag.
  The [identity rules](../../../../repo/docs/01-governance/component-classification.md#component-identity)
  apply to primaries. Return the ecosystem's ID, including Python name
  normalization. Keep comparison keys internal.
- [`Location`](../../src/Paths.cs) records the path and any traversal failure.
  [`Inspection`](../../src/ProjectInspector.cs) records the role or a diagnostic
  for a file. A missing map entry means unknown.
  For a primary, keep [identity evidence](../04-contracts/project-inspection.md#classification-and-identity)
  separately as a name, a confirmed lack of an ID or an unknown claim.
  Only the last makes [`CompleteClaims`](../../specs/CatalogInputs.tla)
  false after an accepted export.

### Choosing a manifest or lockfile reader

Start with the fact the command needs. Prefer an ecosystem's read-only
API or structured command output when it supplies that fact within the
[execution contract](../04-contracts/execution.md). Keep inspection local
to the permitted paths. Do not execute project code, restore dependencies
or change the checkout to obtain an answer.

For example, a list of installed packages cannot establish whether one
deployed file still matches its locked digest. When an interface leaves
a gap, document it and read only the fields needed for that observation.
Compare the result with [native tools](../../verification/native-discovery.md)
on controlled inputs. XML, JSON, TOML and YAML parsers establish syntax.
The [classification rules](../04-contracts/project-inspection.md#classification-and-identity)
determine how the repository uses the evidence.

### Reading the checkout

Check the entire [export](../04-contracts/catalog-evaluation.md#exported-data)
with [strict JSON settings](../../verification/catalog-inputs.md#reader-behavior)
and explicit validation of map values and list elements. Reject an invalid
catalog before inspecting files.

Match [deployment records](../03-requirements/first-version.md#copies-and-fixtures)
against the original bytes before text decoding. For APM, require one
YAML document and validate the [fields consumed](../04-contracts/project-inspection.md#classification-and-identity).

Apply the [project criteria](../03-requirements/first-version.md#project-declarations)
to candidate files. Pass an in-memory XML reader with DTD processing
prohibited and external resolution disabled to
[`ProjectRootElement.Create`](https://learn.microsoft.com/en-us/dotnet/api/microsoft.build.construction.projectrootelement.create).
Read direct SDK declarations, including explicit SDK imports, and
unconditional properties from the construction model. A condition on
an import or its group prevents that import alone from establishing
a test declaration. Parse SDK references with
[`SdkReference.TryParse`](https://learn.microsoft.com/en-us/dotnet/api/microsoft.build.framework.sdkreference.tryparse).
Do not evaluate the project, load imports or resolve SDKs.

Read Node.js metadata with `System.Text.Json`. Validate TOML with
`SyntaxParser.ParseStrict(text, validate: true)` before reading the same
text into a `TomlTable`. Keep invalid, unsupported and unreadable inputs
distinct for diagnostics.

Split [Git output](../04-contracts/checkout-access.md#candidate-inventory)
on NUL bytes, retaining whitespace, newlines and complete names before
a truncated record. Report [scan gaps](../04-contracts/checkout-access.md#completeness)
without discarding findings.

## ENG-001 guidance refinement

The [user-facing result](../04-contracts/command-results.md#context)
comes from one stable checkout. In [ContextPaths](../../specs/ContextPaths.tla)
a directory is a sequence of path segments. Map a successfully resolved
query to its final directory and the visited directories to `via`. In
`Checkout.ReadLocal`, reading a file or testing a prefix has no externally
visible effect. Ancestor collection corresponds to `Instructions`; a suite
README corresponds to `SuiteGuidance`. `Ownership.Context` retains the
ordered paths and selected owner. [Publication](../02-architecture/command-protocol.md#mapping-to-a-single-result)
is the abstract commit. Reads before publication stutter. Failure to
resolve the owner must not yield a parent answer.

[GuidanceOracle](../../verification/GuidanceOracle.tla) exercises successful
snapshots only. It does not model a changing filesystem or guarantee
completion of a hung evaluator. The [protocol model](../../verification/CheckProtocol.tla)
treats publication separately; `Refines` does not by itself prove guidance
order or that the C# implementation conforms.

## From collection to publication

| [Protocol step](../02-architecture/command-protocol.md#mapping-to-a-single-result) | Implementation boundary |
| --- | --- |
| `Init` | One command, one caller directory and fresh invocation state. |
| `Collect` | After a successful export, collect the [observations for that command](#c-boundaries). A diagnostic completes a failed observation. Sequential inspection is sufficient. |
| `Publish` | Serialize one immutable result privately. Write and flush the document, then return the exit code derived from the same [status](../04-contracts/command-results.md#process-boundary). |
| `Finished` | The process has exited. No additional output, retry or persistent state. |

Start Git and Pkl with `ProcessStartInfo.ArgumentList` and an explicit
working directory. [Drain both redirected streams concurrently](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo.redirectstandardoutput).
Join both drains with `WaitForExitAsync` before accepting child output.
If launch fails, complete the observation with the launch error immediately.
Map a failed root lookup to `checkout-unavailable` and a failed export to
`catalog-evaluation`. Keep stderr separate. An informational Pkl message
can accompany a valid export. A Git warning can indicate omitted files. Test both
[completion orders](../../verification/catalog-inputs.md#process-completion).

The caller observes the abstract `Commit` once it has a complete document,
EOF and the matching process exit. Writing bytes to a pipe and exiting
cannot be atomic. A crash, broken pipe or interrupted write can leave no
usable result. Do not append another document after a failed write. A fresh invocation
reads the checkout again. Concurrent invocations share no mutable state.
The [stable checkout and progress assumptions](../02-architecture/command-protocol.md)
still apply.

## Build selection and tests

For [ENG-004](../04-contracts/execution.md#repository-checks), the caller
needs evidence for both comparisons before relying on a result.

1. For [`SameTool`](../../specs/CheckoutExecution.tla), keep the effective
   SDK, build options and resolved dependency identities with the build.
   Compare the set of compiled sources, project and effective imports by
   logical path and content digest. Include added and removed inputs.
   A catalog edit alone changes the input to `CatalogReader`.
2. Compare the selected files with that build's output by relative path
   and digest, including the entry assembly and dependencies. A matching
   [launcher](../../verification/README.md#execution-probe) cannot establish
   this comparison. Pass the original checkout and arguments to the
   selected tool, even when the build came from another revision.

A developer or job can establish both comparisons by construction for
a fresh build and reuse it while those inputs and outputs remain known.
Report uncertainty if the evidence is unavailable. The
[repository bootstrap](../../../../repo/docs/05-design/bootstrap.md)
covers a specific SDK recipe. Automated discovery of arbitrary MSBuild
inputs and shared cache management remain open.

Use the [test guide](../../tests/README.md) to run the automated checks.

| Evidence to obtain | Check on the implementation |
| --- | --- |
| [ENG-001 and ENG-002 outcomes](../../verification/README.md#command-protocol) | Supply the finite scenarios to the decision methods. Compare results with independently stated expectations, including project paths, test roots, retained findings and exit status. |
| [Local work and failure boundaries](../06-acceptance/first-version.md#local-answer-and-checkout-verdict) | Record attempted reads in tests. Fail on inventory access during lookup, inspection after rejected export or reads past a blocked segment. |
| [Process contract](../06-acceptance/first-version.md#command-results) | Exercise both commands in temporary worktrees with controlled children. Check stdout, stderr and exit independently, including interruption. |
| [ENG-003 installation](../06-acceptance/first-version.md#eng-003) and [ENG-004 reuse](../06-acceptance/first-version.md#eng-004) | Compare the packaged and running files, observe behavior and count builds and installs across edits and switches. |

Section 8 of final assistant response `c703d10f-a3e2-52d2-9c2f-6390b17f9144`
in the [workflow export](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_tla-to-csharp-workflow.json)
informed the mapping from model state to C# data, effects and failure
handling. The [scope and intent](../README.md#intent-and-constraints) govern
the commands.
