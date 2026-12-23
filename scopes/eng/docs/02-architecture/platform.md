# Engineering CLI: responsibilities and use cases

[Repository policy](../../../../repo/docs/02-architecture/engineering-platform.md)
sets the obligations. The CLI turns one request and one checkout into
facts, a plan or a verdict with evidence. It is a single installable tool,
not a collection of scripts translated to C#. Keep the existing name and
installation contract. This page distinguishes shipped behavior from
design work; a design row is not a command to run.

## Start with the caller's question

| Caller and question | Result and limit | Availability |
| --- | --- | --- |
| Agent before an edit: who owns this path and what guidance applies? | Local identity, test location and instruction order. A local answer does not verify unrelated files. | [context](../03-requirements/first-version.md#eng-001) |
| Reviewer: is the entire catalog valid? | Checkout-wide diagnostics. The optional [verified view](../04-contracts/scopes.md) gives consumers eligible suites without guessing from paths. | [verify catalog](../03-requirements/first-version.md#eng-002), ENG-005/006 and [verify layout](../04-contracts/layout.md) |
| Developer: which decisions and obligations should I inspect? | Enclosing guides and accepted constraints, direct and reverse links with evidence owners. | [trace and verify trace](../04-contracts/trace.md), ENG-008 |
| Agent planning a change: what else could be affected? | Resolve owner, ancestors, decisions, participant links, old and new locations, reasons and unknowns. Missing inventory is not an empty change set. | [impact](../04-contracts/planning.md), ENG-009; review-scope remains a hint. |
| Developer: what checks will run and why? | A plan names the subject, obligations, native discovery and manual work. A quick run makes no full claim. | [plan](../04-contracts/planning.md), full discovery; no affected-only verdict. |
| Developer or CI: did the selected checks actually complete? | A verdict joins the plan to observations. A failed check and incomplete coverage can coexist. | [execute pytest](../04-contracts/pytest.md) for worker sessions, [execute node](../04-contracts/node.md) for member commands and [execute dotnet](../04-contracts/dotnet.md) for test assemblies; [assess](../04-contracts/assessment.md) decides the automated verdict. |
| Agent handing back work: what evidence or review remains? | Relate a supplied job and review reference to the current change without judging it again. | [agent status](../04-contracts/completion.md) and [host feedback](../../../../repo/docs/04-contracts/agent-feedback.md) |
| Maintainer investigating a regression: what evidence is still valid? | Reopen the exact attempt and its immutable inputs, identify invalidated evidence, preserve the distinguishing failure and rerun. | General reuse is not supported; inspect [per-attempt records](../../../../repo/docs/05-design/ci.md#case-evidence). |

## Internal boundaries

Keep these as responsibilities inside one component. A dependency points
from a use case to a contract for observations, not from the decision
logic to a shell, a workflow environment or a test framework.

- **Command boundary.** Parse intent and scope, select the use case,
  serialize one complete result and set the matching exit code. No tool
  discovery or ownership algorithm in argument parsing.
- **Workspace and catalog.** [Checkout](../../src/Checkout.cs) obtains
  observations. [Registrations](../../src/Registration.cs) preserves
  competing claims. [Ownership](../../src/Ownership.cs) decides identity
  and placement. Reuse that decision in projections; do not build a
  second resolver from Markdown, build dependencies or file names.
- **Rules and traceability.** Consume typed scope facts, rules and
  owner-local acceptance IDs. Preserve the difference between a declared
  link, a verified boundary, a named check and an observed execution.
- **Planning.** Record expected obligations keyed by scope and use, tool,
  project, runtime and native case. Ask the native adapter for discovery.
  Seal that selection before consuming its results. When inputs are
  missing, widen to the full baseline or report the gap. Never let an
  adapter's returned results define the denominator.
- **Execution.** Supply a stable checkout, tool identities and isolated
  output paths. Invoke native tools directly with argument lists. An
  adapter reports observations, process exit and diagnostics, never
  edits the plan, calls the top-level verifier or decides overall success.
- **Assessment.** Join only matching observations. Check every case and
  process, retain failures despite missing evidence, distinguish manual
  obligations and publish the result once. A host uploads evidence; it
  cannot fill a missing result with its own successful exit.

The job uses [full assessment](../05-design/assessment.md) after collection.
[Native expansion](../../../../repo/docs/05-design/planning.md),
execution outside [pytest batches](../05-design/pytest.md),
[Node member steps](../05-design/node.md), [.NET test targets](../05-design/dotnet.md)
and [RSpec suites](../04-contracts/ruby.md), and publication
remain with the existing job. These responsibilities
are not new packages or projects. Use existing Git, Pkl and native
interfaces. Split a component only for an independent consumer contract.

## Request lifecycle

The [caller](../04-contracts/execution.md) selects a known build before
dispatch. Pin the intended checkout or candidate and attempt. A local
query may stop after the necessary claims and path observations. A
catalog projection needs the complete verification branch of the
[command protocol](command-protocol.md). A full run additionally needs
all of the following handoffs:

| Handoff | Minimum information | Invalidating event |
| --- | --- | --- |
| Request to plan | Operation, basis, checkout or merge parents, candidate, attempt, rules and selected tool | Different checkout, unknown build or changed effective inputs |
| Plan to adapter | Check and scope IDs, required inputs, targets, case selection, output destination and completion conditions | Empty required selection, missed files or failed discovery |
| Adapter to assessment | Subject, check, case or process, outcome, exit and retained evidence reference | Other attempt, missing exit, conflicting observations or truncated output |
| Assessment to caller | Verified failures, coverage gaps, manual obligations, report location and exit | A changed subject requires reassessment, not reuse of a green result |

For example, a Node test and its delivery check are different obligations.
A successful package build does not supply the missing runtime's test
outcomes. A native process can fail after reporting passing cases. Preserve
both. [CIProtocol](../../../../repo/specs/CIProtocol.tla) models the assessment
boundary and [CheckoutExecution](../../specs/CheckoutExecution.tla) models
build selection; neither proves all end-to-end behavior. Only change
the caller after the [cutover criteria](../../../../repo/docs/02-architecture/engineering-platform.md#cutover)
hold. Avoid a cycle such as `hk → eng → hk` or `eng → CI → eng`:
invoke leaf checks, never the trigger that invoked this operation.
