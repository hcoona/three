# Engineering CLI

From a Git worktree with a [matching installation or build](04-contracts/execution.md),
run these commands with Git and the checkout's Pkl CLI on the search path.

```sh
eng context scopes/review-adr/tests/test_install.py
eng verify catalog
eng verify layout
```

Without a known match, use the [checkout launcher](../../../repo/docs/04-contracts/bootstrap.md).
For example, run `mise run --quiet --raw eng -- verify layout`.

The first example locates the test's owner, local suite and guidance.
The second checks registration; the third checks the [physical layout](04-contracts/layout.md)
and returns the verified scope view. Each returns
one [JSON result](04-contracts/command-results.md). A nonzero exit can
still carry useful findings.

- app: [ENG-001](06-acceptance/first-version.md#eng-001) — [test_guidance_oracle](../tests/test_eng_cli.py)
- app: [ENG-002](06-acceptance/first-version.md#eng-002) — [test_partial_inventory](../tests/test_eng_cli.py)
- app: [ENG-003](06-acceptance/first-version.md#eng-003) — [test_installed_eng](../tests/test_eng_delivery.py)
- app: [ENG-004](06-acceptance/first-version.md#eng-004) — [test_revision_and_worktree_selection](../tests/test_eng_delivery.py)
- app: [ENG-005](06-acceptance/scopes.md#eng-005) — [test_scope_view](../tests/test_eng_cli.py)
- app: [ENG-006](06-acceptance/scopes.md#eng-006) — [test_scope_tree](../tests/test_scope_tree.py)
- app: [ENG-007](06-acceptance/layout.md#eng-007) — [test_layout_oracle](../tests/test_layout.py)
- app: [ENG-008](06-acceptance/trace.md#eng-008) — [test_trace_oracle](../tests/test_trace.py)
- app: [ENG-009](06-acceptance/planning.md#eng-009) — [test_impact_oracle](../tests/test_impact.py)
- app: [ENG-010](06-acceptance/pytest.md#eng-010) — [test_worker_oracle](../tests/test_execution.py)
- app: [ENG-011](06-acceptance/node.md#eng-011) — [test_node_oracle](../tests/test_node_execution.py)
- app: [ENG-012](06-acceptance/dotnet.md#eng-012) — [test_dotnet_oracle](../tests/test_dotnet_execution.py)
- app: [ENG-013](06-acceptance/assessment.md#eng-013) — [test_assessment_oracle](../tests/test_assessment.py)
- app: [ENG-014](06-acceptance/pytest.md#eng-014) — [test_enrollment_oracle](../tests/test_enrollment.py)
- app: [ENG-015](06-acceptance/completion.md#eng-015) — [test_completion_oracle](../tests/test_completion.py)
- app: [ENG-016](06-acceptance/ruby.md#eng-016) — [test_ruby_oracle](../tests/test_ruby_execution.py)
- app: [ENG-017](06-acceptance/pytest.md#eng-017) — [test_companion_oracle](../tests/test_companion.py)

For a [verified scope view](04-contracts/scopes.md) use
`eng verify catalog --include-scopes`. See the [CLI design](02-architecture/platform.md)
for the boundary between current operations and planned capabilities.

For a trusted checkout, run `eng trace repo/tests/test_apm.py` to see
the shared obligations behind one witness, or `eng verify trace` to
check all decisions and mappings. These commands use the checkout's
Python reader. See the [trace contract](04-contracts/trace.md) and
[refinement](05-design/trace.md).

Use `eng impact --base HEAD` for current edits or `eng plan --base HEAD`
to include full discovery work. Read [the limits and prior-side option](04-contracts/planning.md)
before interpreting a missing historical comparison.

For pytest use the [job driver](../../../repo/docs/05-design/pytest.md).
It sends an already selected project to [execute pytest](04-contracts/pytest.md).
That operation does not evaluate the catalog or decide the whole job.

For a committed pnpm workspace the [Node driver](../../../repo/docs/05-design/node.md)
uses [execute node](04-contracts/node.md) for each selected member command.

For a registered [Ruby gem](../../../repo/tests/README.md#ruby-gems)
the [job](../../../repo/docs/05-design/ruby.md) uses [execute ruby](04-contracts/ruby.md)
for the preselected RSpec suite.

The [.NET driver](../../../repo/docs/05-design/dotnet.md) uses
[execute dotnet](04-contracts/dotnet.md) for a discovered test assembly.

[eng assess](04-contracts/assessment.md) is the full job's decision
boundary, not a way to admit an old report or launch tests.

Before handing back work, run [eng agent status --base REV](04-contracts/completion.md).
The [lifecycle bindings](../../../repo/docs/04-contracts/agent-feedback.md)
are optional and use host-native JSON. They do not replace verification.

## Intent and constraints

Items 1–2 of [Initial idea, Wave 1](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_initial-idea.md#2026-12-14-wave-1)
require an installable tool with its own requirements and traceable
checks. The [agreed scope](../../../repo/docs/02-architecture/adr/0004-package-eng-as-a-dotnet-tool.md#cli-review)
is a C# tool on .NET 11 with context lookup and checkout verification.
The commands `eng context` and `eng verify catalog` use
[registered owners](../../../repo/docs/02-architecture/adr/0009-distinguish-groups-components-and-projects.md#decision),
[joint contracts](../../../repo/docs/02-architecture/adr/0013-separate-joint-contracts-from-groups.md#decision)
and [local tests](../../../repo/docs/02-architecture/adr/0005-keep-tests-with-their-owner.md#decision).

The [division of responsibilities](../../../repo/docs/01-governance/repository-checks.md#where-a-rule-belongs)
applies to all commands. In the [workflow export](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_tla-to-csharp-workflow.json),
final assistant response `9a09e9e8-9c75-5ff8-b220-8851a753db17`, sections
4.3 and 6.2, proposes finding applicable guidance by path.
[Nested ownership](../../../repo/docs/03-requirements/groups.md#group-004)
and [rule inheritance](../../../repo/docs/01-governance/document-governance.md#scope-and-inheritance)
both apply. Sections 6.2 and 6.3 of the same assistant response suggest
JSON examples and structured diagnostics for agents. See the [result format](04-contracts/command-results.md) and
[path boundaries](03-requirements/first-version.md#path-boundaries) for
the first version.

Agent summary of the 2026-12-16 ownership review. The maintainer
accepted local context without a whole-checkout verification verdict.
The maintainer also accepted separate comparison keys for the
[case-insensitive checks](../../../repo/docs/01-governance/component-classification.md#reviewing-an-identity).
Ordinary files follow their paths. Reviewers judge the purpose and
placement of suites. The tool still checks project registration and
explicit test project declarations. The maintainer accepted templates
for test inputs and a valid [APM lockfile](../../../apm.lock.yaml) as the
authority for deployments. All commands match copies by path and
digest. APM validates deployment ownership.

The [registration requirement](../../../repo/docs/03-requirements/groups.md#group-005)
covers every project. In the [Orders example](../../../repo/docs/06-acceptance/groups.md#project-registrations)
the test suites and their shared library resolve to the same Component ID.
Deciding which projects to run as tests is outside these commands.

[ADR-0010](../../../repo/docs/02-architecture/adr/0010-evolve-the-catalog-and-eng-together.md#decision)
makes the selected checkout authoritative for the catalog and the
reader's rules.

Agent summary of the 2026-12-16 execution review. The maintainer wants
to keep using an installed `eng` across commits and build or install it
only when needed. [ENG-004](03-requirements/first-version.md#eng-004)
distinguishes changes to the tool from changes to the files it reads.

Agent summary of the 2026-12-17 review. The maintainer prefers each
ecosystem's own interfaces for interpreting manifests and lockfiles
when available. See [reader selection](05-design/first-version.md#choosing-a-manifest-or-lockfile-reader).

## Current work

The [development workflow](../../../repo/docs/01-governance/traceability.md#from-intent-to-acceptance)
starts with the intent and constraints above (L0). The
[logical architecture](02-architecture/ownership.md) (L3)
maps the [requirements](03-requirements/first-version.md) and
behavioral checks below to the responsibilities of each command.
The L4 contracts cover [tool reuse](04-contracts/execution.md),
[checkout access](04-contracts/checkout-access.md),
[catalog evaluation](04-contracts/catalog-evaluation.md),
[project inspection](04-contracts/project-inspection.md) and
[command results](04-contracts/command-results.md).
The [L5 protocol](02-architecture/command-protocol.md) combines these
contracts for one invocation. Its [interaction checks](../verification/README.md#command-protocol)
build on the [outcome checks](../verification/README.md#command-results).
The [L6 design](05-design/first-version.md) maps the protocol to
C# projects, data and operations. Its [isolated reader and process probes](../verification/catalog-inputs.md#file-format-parsers)
inform the design. The table pairs each guarantee with an example test.
See the [test guide](../tests/README.md) for the wider suite and platform
limits. Acceptance scenarios also include manual checks.

| L1 guarantee | Behavioral evidence | Implementation and regression | Acceptance scenarios |
| --- | --- | --- | --- |
| [ENG-001 · Context](03-requirements/first-version.md#eng-001) | [Path boundaries and guidance](../verification/README.md#path-queries), [case collisions](../verification/README.md#case-collisions), [catalog consistency](../verification/README.md#catalog-boundaries) and [local answers](../verification/README.md#ownership-and-verification) | [`ReadLocal`](../src/Checkout.cs) → [`Ownership.Context`](../src/Ownership.cs). [`InvalidNestedOwnerNeverFallsBackToTheParent`](../tests/Eng.Tests/BoundaryTests.cs) checks a child with invalid group membership. | [Filesystem observations](06-acceptance/first-version.md#path-boundaries), [installed copies and command output](06-acceptance/first-version.md#eng-001) |
| [ENG-002 · Catalog verification](03-requirements/first-version.md#eng-002) | [Test locations](../verification/README.md#test-locations), [candidate evidence](../verification/README.md#candidate-evidence), [inventory](../verification/README.md#checkout-inventory), [discovery](../verification/README.md#declaration-discovery) and [verification verdict](../verification/README.md#ownership-and-verification) | [`ReadInventoryAsync`](../src/Checkout.cs) → [`Ownership.Verify`](../src/Ownership.cs). [`test_partial_inventory`](../tests/test_eng_cli.py) checks an incomplete scan. | [Classify real files](06-acceptance/first-version.md#candidate-evidence), [resolve registrations and report problems](06-acceptance/first-version.md#eng-002) |
| [ENG-003 · Installed tool](03-requirements/first-version.md#eng-003) | [Package and launcher observations](../verification/README.md#execution-probe) | [Tool package](../src/eng.csproj) → [`Program.Main`](../src/Program.cs). [`test_installed_eng`](../tests/test_eng_delivery.py) compares both installations on the same input. | [Exercise the packaged CLI](06-acceptance/first-version.md#eng-003) at one version |
| [ENG-004 · Repository execution](03-requirements/first-version.md#eng-004) | [Tool and checkout selection](../verification/README.md#checkout-execution) and [execution probes](../verification/README.md#execution-probe) | [Caller selection](04-contracts/execution.md#repository-checks) → [`Program.RunAsync`](../src/Program.cs). [`test_installed_eng`](../tests/test_eng_delivery.py) reuses one executable across commits and worktrees. | [Check reuse and failure](06-acceptance/first-version.md#eng-004), including how the caller establishes a match |
| [ENG-005 · Verified scopes](03-requirements/scopes.md#eng-005) | [Scope projection](../verification/README.md#verified-scope-view) | [`Ownership.VerifiedScopes`](../src/Ownership.cs) → [`test_scope_view`](../tests/test_eng_cli.py) compares eligible suites and suppressed results. | [Check direct and shared suites](06-acceptance/scopes.md#eng-005) |
| [ENG-006 · Scope navigation](03-requirements/scopes.md#eng-006) | [Scope tree](../verification/README.md#scope-tree) | [`Registrations.Parents`](../src/Registration.cs) → [`Ownership.VerifiedScopes`](../src/Ownership.cs). [`test_scope_tree`](../tests/test_scope_tree.py) compares independent links. | [Check navigation and project roles](06-acceptance/scopes.md#eng-006) |
| [ENG-007 · Placement](03-requirements/layout.md#eng-007) | [Repository placement model](../../../repo/specs/PhysicalLayout.tla) | [`Topology`](../src/Topology.cs) → [`test_layout_oracle`](../tests/test_layout.py) | [Check repository assets and child slots](06-acceptance/layout.md#eng-007) |
| [ENG-008 · Trace](03-requirements/trace.md#eng-008) | [Scoped trace oracle](../verification/README.md#trace-qualification) | [Traceability.Resolve](../src/Traceability.cs) → [real CLI](../tests/test_trace.py) | [Cross-owner decisions and links](06-acceptance/trace.md#eng-008) |
| [ENG-009 · Planning](03-requirements/planning.md#eng-009) | [Change impact and full selection](../verification/README.md#impact-and-planning) | [Impact.Analyze](../src/Impact.cs) → [CLI comparison](../tests/test_impact.py) | [Prior and current scopes](06-acceptance/planning.md#eng-009) |
| [ENG-010 · Pytest](03-requirements/pytest.md#eng-010) | [Worker batches](../verification/README.md#worker-batches) | [Supervision](05-design/pytest.md) → [native comparison](../tests/test_execution.py) | [Session closure](06-acceptance/pytest.md#eng-010) |
| [ENG-011 · Node](03-requirements/node.md#eng-011) | [Member step](../verification/README.md#node-steps) | [Supervision](05-design/node.md) → [process comparison](../tests/test_node_execution.py) | [Runtime and output](06-acceptance/node.md#eng-011) |
| [ENG-012 · .NET](03-requirements/dotnet.md#eng-012) | [Test target](../verification/README.md#dotnet-targets) | [Supervision](05-design/dotnet.md) → [process comparison](../tests/test_dotnet_execution.py) | [Inner build and TRX](06-acceptance/dotnet.md#eng-012) |
| [ENG-013 · Assessment](03-requirements/assessment.md#eng-013) | [Attempt verdict](../verification/README.md#assessment) | [Decision](05-design/assessment.md) → [case and process probes](../tests/test_assessment.py) | [Complete evidence](06-acceptance/assessment.md#eng-013) |
| [ENG-014 · Model enrollment](03-requirements/pytest.md#eng-014) | [Gate](../verification/README.md#model-enrollment) | [Admission](05-design/pytest.md#admission-refinement) → [orders](../tests/test_enrollment.py) | [Authorization](06-acceptance/pytest.md#eng-014) |
| [ENG-015 · Agent status](03-requirements/completion.md#eng-015) | [Current evidence](../verification/README.md#completion-feedback) | [Correlation](05-design/completion.md) → [CLI probes](../tests/test_completion.py) | [Completion feedback](06-acceptance/completion.md#eng-015) |
| [ENG-016 · Ruby](03-requirements/ruby.md#eng-016) | [Suite](../specs/RubySuite.tla) | [Execution](../src/RubyExecution.cs) → [native observations](../tests/test_ruby_execution.py) | [Attendance and closure](06-acceptance/ruby.md#eng-016) |
| [ENG-017 · Second wave](03-requirements/pytest.md#eng-017) | [Both pairs](../verification/README.md#second-wave) | [Join](05-design/pytest.md#second-wave) → [worker](../tests/test_companion.py) and [verdict comparisons](../tests/test_companion_verdict.py) | [Separate completion](06-acceptance/pytest.md#eng-017) |
