# Engineering authority and rollout

[ADR-0014](adr/0014-engineering-authority.md) separates the owner of a
promise from the software implementing it. This is the target architecture;
see the [audit](../../verification/engineering-boundaries.md) for what
runs now. For physical placement see [ADR-0015](adr/0015-use-recursive-scope-slots.md).

## Where to add behavior

| Question | Authority | Boundary |
| --- | --- | --- |
| What must be true? | The scope making the promise | Repository policy, component contract, group membership or joint guarantee. Do not copy policy into a caller. |
| What does this checkout declare? | Typed Pkl export | Configuration and generation; declarations do not establish native identity or coverage. |
| Who owns a path? What can be checked? | [eng](../../../scopes/eng/docs/02-architecture/platform.md) | Resolve facts from declarations and native observations. Only a complete catalog verdict can supply a verified inventory. |
| What actually ran? | Native tools, through adapters | Preserve the native selection, environment, per-case outcomes, output identity and exit. Do not reimplement a compiler or runner. |
| Did that cover the request? | [eng assess](#assessment-boundary) | Apply [CI-001 through CI-003](../03-requirements/ci.md) to the full plan and original selections. |
| When and with what permissions? | Hook or workflow host | Pass event identity, start the chosen operation, retain reports even on failure. No parallel decision policy in YAML or an inline program. |
| Is the change acceptable? | Independent reviewer and maintainer | Compare the previous commitment with the candidate, including checks changed together. A pass never grants permission. |

Repository is a first-class policy and evidence scope, not a product,
a group with implicit members or a fallback for unregistered paths. Its
own checks and original inputs remain repository assets. `eng`, authored
skills and hook packages remain normal components. A shared rule need not
be a new component. Participation does not transfer ownership.

## Bootstrap

The launcher must be usable before the catalog is valid and before an
installation exists. Resolve the checkout, preserve the caller's working
directory and choose the tool by [ENG-004](../../../scopes/eng/docs/04-contracts/execution.md).
Reuse a known match or explicitly build the checked-out project with its
locked dependencies in fresh private storage. A version, timestamp or
commit alone cannot establish a match. Never install on a branch switch.
Missing tools, failed builds and missing outputs are visible failures;
do not retry with whatever `eng` is on PATH. Retain independent findings.

A launcher has no knowledge of the catalog schema, owners, check selection
or verdict rules. Direct project build is the recovery path; it must not
require `eng verify` or a successful catalog check. A build can diagnose
a broken reader without running it. The [local task](../04-contracts/bootstrap.md)
supports a [bounded reuse profile](../05-design/bootstrap.md#reuse-profile),
not arbitrary build logic or installation discovery. The fast hook must
not silently acquire a build dependency. Host-only checks such as
cancelling a run remain outside the CLI.

## Trace boundary

[PLATFORM-003](../03-requirements/engineering-platform.md#platform-003)
requires the [trace workflow](../../../scopes/eng/docs/04-contracts/trace.md).
A file-only hook can match a heading in a **proposal** while the index
calls it a current rule. It also lacks verified suite ownership.
The [reader](../../scripts/trace_input.py) shares the hook's declaration
grammar and Python AST checks. Its private transport under
`check-acceptance` consumes the CLI's own owner and Git inventories.
The ordinary command would repeat catalog evaluation, resolve declared
suites and omit decision evidence. The adapter cannot accept a request
for a focus, decide inheritance or substitute its own verdict.

The CLI qualifies and projects the trace. The job checks its completeness
against separately inventoried declarations before binding execution
evidence. Neither an older two-step invocation nor the fast hook is an
alternate way to pass. Do not add a CLI build dependency to the hook.

## Planning boundary

[Impact and plan](../../../scopes/eng/docs/04-contracts/planning.md)
make [PLATFORM-004](../03-requirements/engineering-platform.md#platform-004)
concrete. File review hints omit ordinary source edits. Looking up one
path cannot expose both sides of a move, membership consumers of a shared
file, or a target a worker never dispatched. Reuse verified trace and
native discovery instead of treating either as a selection filter.

An optional clean-base observation supports [revision comparison](../03-requirements/groups.md#comparing-revisions)
without applying today's reader to yesterday's catalog. The [attempt](../05-design/planning.md)
does not require older revisions to speak today's protocol. It keeps
the earlier path review, complete current plan and all native witnesses.
No dependency closure or affected-only mode is approved.

## Pytest boundary

A complete phase list and exit zero can survive interruption inside
session finalization. Replacing the phase file with a previous run's
results can produce the same observations. Neither a plan nor a
catalog operation supervises the runner. [PLATFORM-005](../03-requirements/engineering-platform.md#platform-005)
therefore uses a separate [execution request](../../../scopes/eng/docs/04-contracts/pytest.md)
for the first native adapter. It consumes a bound project without
interpreting the catalog. A broken catalog cannot suppress independent
execution, or qualify an attempt that requires a verified plan.

The [job](../05-design/pytest.md) still selects environments, checks the
actual delivery and accounts for cases and subtests. The CLI supervises
the workers and decides session integrity. No Python execution path can
supply a passing session without that handoff. A session receipt
cannot judge the whole attempt.

## Node boundary

A Vitest process can fail with the correct test identities but leave
its only useful error in a file removed at job cleanup. A plan cannot
close those files and a pytest session cannot supervise a package
script. [PLATFORM-006](../03-requirements/engineering-platform.md#platform-006)
uses [one execution order](../../../scopes/eng/docs/04-contracts/node.md)
per selected member command. The adapter runs fixed pnpm operations
under the selected runtime and binds the output and exit before
returning. No catalog operation is required to launch a native check.

[The caller](../05-design/node.md) still owns workspace preparation,
native discovery and expansion, ordered dispatch, output projection
and the join to the original obligations. It keeps a bounded
[diagnostic](../03-requirements/engineering-platform.md#platform-007)
in the attempt, not a raw reporter file. The local and CI paths
share this check; an unverified run cannot supply a passing receipt.

## .NET boundary

Two inner builds may have different executable bytes but the same
assembly name and case IDs. A plan, pytest session or Node command
cannot tell whether the selected test executable ran.
[PLATFORM-008](../03-requirements/engineering-platform.md#platform-008)
therefore uses [one native test order](../../../scopes/eng/docs/04-contracts/dotnet.md)
per inner test target. The CLI verifies the launch inputs and closes
the process and TRX, without reading the catalog. The [driver](../05-design/dotnet.md)
keeps locked MSBuild setup, native discovery, source and case
interpretation, helper accounting and target-specific receipt checks.

## Assessment boundary

A plan cannot observe completion. An adapter cannot tell whether
another adapter ran. Removing a selected case and its outcome together
or forgetting a confirmed commit can leave the final lists consistent.
[PLATFORM-009](../03-requirements/engineering-platform.md#platform-009)
therefore uses [one assessment](../../../scopes/eng/docs/04-contracts/assessment.md)
against independent commitments for the whole automated attempt.

The driver supplies admitted observations and attributable negative
findings. It verifies the [handoff](../05-design/assessment.md), not
a second possible pass. Do not use a standalone check or saved verdict
when assessment is unavailable. The workflow still runs one job and
retains its report even on failure.

## Agent feedback boundary

The commit checks and original-input guard run before a possible
completion claim. A comparison against HEAD alone misses a commit
made during the session. Planning sees no execution and assessment
cannot see edits after publication. [PLATFORM-011](../03-requirements/engineering-platform.md#platform-011)
therefore adds [bounded lifecycle feedback](../05-design/agent-feedback.md).
The host supplies the event; the matching CLI observes the comparison,
the independently selected publication and a separate review reference.
The [manual query](../../../scopes/eng/docs/04-contracts/completion.md)
works without host activation. This is not approval, another CI verdict
or a requirement to execute a matrix at turn end.

## Cutover

Replace an observable capability, not a source file. Keep only one
authoritative answer per capability. A shadow comparison supplies
diagnostics, not another way to pass.

1. **Ownership first.** Compare the current document declarations with
   [verified scopes](../../../scopes/eng/docs/04-contracts/scopes.md). Preserve
   catalog failure diagnostics, empty inventories, shared suites, parent
   isolation and the default CLI wire format. Do not let the fast hook's
   declared paths stand in for resolved identities.
2. **Selection and bootstrap.** Demonstrate a fresh checkout, changed
   shared imports, same-version stale installations, an invalid catalog
   and a failed build with no fallback. Record the actual tool identity
   and compare local and CI callers before changing a hook.
3. **Guidance and traceability.** Move decision discovery, ADR and
   acceptance checks as one owner-aware workflow. Replay manual and
   automated routes, stale links, inherited rules and the same obligation
   under two owners. Keep language-specific symbol inspection native.
4. **Planning and execution.** Establish inputs, runtimes and cases
   before accepting outcomes. Compare the full existing matrix first;
   an impact hint cannot narrow it. Move one adapter at a time with the
   [native and delivery checks](../../tests/README.md).
5. **Evidence and retirement.** Compare checks, gaps, failures, attempt,
   artifact identities and exit codes on good and adverse candidates.
   Exercise broken processes, skipped cases, retries and stale inputs.
   Switch callers atomically, remove the old decision path and update
   scripts, hooks, workflows, docs and skills together. Roll back the
   whole change if needed, never by falling back during a failing run.

Keep the existing [script entry point](../01-governance/repository-checks.md#repository-scripts)
for compatibility and bootstrap needs while this work proceeds. Do not
create another runner, command framework, plugin system or catalog.
Before adding a new host operation, expose its need and failure case in
an architectural review. Record why an existing operation cannot serve it.
