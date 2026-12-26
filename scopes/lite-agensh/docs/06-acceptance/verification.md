# Verify LiteAgensh

The [inherited Linux and Windows obligations](https://github.com/hcoona/three/blob/a13e978b7edc5e41c6ba9cd688ef5a8462c0fd7e/src/private/app/lite-agensh/docs/verification.md)
apply to the same source, including shared build inputs. Lost checks
are not excused by a green Linux report. No step in this guide starts
a live Copilot session.

## Reproduce

From the repository root, use the [locked toolchain](../../../../README.md#local-checks).
On Linux x64 with Git and the .NET SDK:

```sh
mise exec -- uv run --locked pytest scopes/lite-agensh/tests
mise exec -- uv run --locked pytest scopes/lite-agensh/tests/supplemental.py::test_controlled
mise exec -- uv run --locked -m repo.scripts test-dotnet
```

Use a short, private, normalized absolute process `TMPDIR` for test
tools. Microsoft.Testing.Platform has a separate 103-byte monitor path
limit on this host. That limit does not define the [product contract](../04-contracts/runtime.md#local-pipes).

The first command includes SANY, whitespace, locked restore, delivery,
all seven [original model checks](../../tests/test_models.py), admission,
command, local pipe and recovery controls, and Git/SQLite replay. The second runs
just this component's controlled .NET scenarios. The third runs all
native .NET suites through
the [repository adapter](../../../../repo/tests/README.md#native-net-suites).
The application, scenario project and replay host must all build.
Compare discovery identities with the executed TRX rows; a skipped
case or a missing report is not a successful comparison.

### Controlled selection and delivery

Use the [pinned scenario inventory](../../tests/controlled-cases.json) with
the locked MSTest SDK. Linux includes every row. Windows omits only the
two rows of `ProposalDetailKeepsImmutableLabelsOrRejectsWithoutDelivery`:
the [diff barrier](../../tests/LiteAgensh.Tests/ProposalInterleavingTests.cs)
requires a POSIX executable shim and is marked Linux-only. The two
prepared-guard scenarios in the same class still apply on Windows.
Use the same exact method exclusion for listing and execution, never
a general skip allowance.

The [controlled check](../../tests/controlled.py) fixes the applicable
UID-to-method map before dispatch. Compare sets regardless of report
order. A row substitution, a missing or duplicate ID, a skip, a
nonzero exit or an incomplete TRX cannot qualify. Require one physical
result per UID, even though [general CI](../../../../repo/docs/04-contracts/ci.md)
counts identical observations once. A missing report leaves a gap
even if the process also failed. Keep both findings. Requalify the [identity mapping](https://github.com/microsoft/testfx/blob/v4.5.3/src/Platform/Microsoft.Testing.Extensions.CtrfReport/PACKAGE.md)
when changing SDK, assembly, methods or data rows: a UID with the same
row index cannot prove its arguments are unchanged. Compare the
[actual filtered discoveries](../../tests/test_controlled.py) on Linux;
this does not exercise Windows execution.

For a focused Linux crash case:

```sh
mise exec -- uv run --locked pytest 'scopes/lite-agensh/tests/lite_workspace/test_trace.py::test_workspace_trace[after_cas_retry]'
```

### Local pipe observations

Exercise the Linux [delivery cases](../../tests/test_delivery.py)
with private temporary directories of 51, 52, 53, 61 and 62 bytes,
a 51-character 52-byte path, a longer path and a short spelling
where a symlink followed by `..` distinguishes physical from lexical
resolution. A blocked listener must leave the pending pause and
epoch intact; remove the blocker and check explicit recovery. Also
hold the SQLite writer through an activation refusal. A connection
may queue at the OS, but no request may receive a reply. Require
the real check log, target, stopped scope and verdict.

Independently inspect socket names, owner and mode at the physical
directory. Require all three channels during the first final check
and at the [controlled runtime barrier](../../tests/LiteAgensh.WorkspaceTrace/Program.cs)
before releasing stdin. At that barrier, match all three names to the
full bootstrap ID of the active root. Check its parent and start tick
in Linux procfs before reading its arguments. Retain only the comparison
result. Require child echo and exit.

The inert runtime in the published `run` case can see stdin already
closed; require the other two channels and coordinator reply. It never
publishes an SDK listener, so require fault settlement, not a healthy
epoch. Require removal after teardown and preservation of same-named
controls in the other directory. These checks use no live Copilot.

### Command observations

The [command scenarios](../../tests/LiteAgensh.Tests/CheckTreeTests.cs)
use a new run per case. Inspect `receipt.json` → `checkTree`, keyed by
method within `CheckTreeTests`. Match each with its discovered UID and
TRX outcome. Before the verdict assertion, record readiness, the first
three final command rows in ID order (the third already contradicts
the two-command fixture), the continuation marker, final verdict, verify
scope and lease availability. Require readiness, `Stopped` and a released
lease in all three cases:

- With the first parent blocked, require one `TimedOut` row with null
  exit, no continuation and a failed verdict.
- With the first parent returning, require two `Passed` rows with exit
  zero, continuation and a passed verdict. The descendant must hold
  the lease but not the parent's output pipes. Redirect its output
  and error; on Windows also set `InheritedHandles` to an empty list.
  Linux keeps its default launch. Apply the same assertions to a
  separate run with explicit isolation on both platforms.

The [pipe probe](../../tests/LiteAgensh.Tests/CheckTreeProbe.cs) takes
its own wait handle for the live descendant before letting the parent
exit. After the parent exits, sample stdout and stderr EOF in that order
while the child still holds its exclusive lease. Require both with
explicit isolation and neither when deliberately connected. Record the
default pair without predicting it. Release the child, wait for both
processes and both streams, and check the lease again. A failed signal still requires
a bounded wait. `ReleaseFailureStillWaitsForOwnedWork` uses an
unwritable destination and a pending join to require the original,
signal and wait failures together, without starting a child.

On Windows the two positive finalizer cases now use the same isolation.
Compare default and restricted inheritance in the pipe probe, not
between those two runs. A pending read after two seconds alone cannot
identify a writer. A second-command timeout or failed verdict alone
cannot explain first-command settlement. No sample excuses a failed UID.
The [receipt reader](../../tests/settlement.py) accepts only bounded
fields. Missing or invalid observations and disagreement with a
passing case are gaps, not substitutes for native outcomes.

## Candidate checks

The [PR workflow](../../../../.github/workflows/ci.yml) requires the complete
Linux matrix, including .NET, the [TLC configurations](../../verification/)
and workspace replay. On main pushes and manual dispatch the
[component workflow](../../../../.github/workflows/lite-agensh.yml)
runs the component suite on Linux. The same workflow requires the
controlled .NET suite on Windows on all three events. Windows is a separate
platform check. Do not infer its result from `eng assess` or a local run.
Host protection and permission to merge are separate.

Both supplemental jobs retain a separate native artifact for seven
days, including available files on failure. Under `native/`, compare
`discovery.json`, `controlled.trx` and `receipt.json` for the attempt,
candidate, SDK, assembly, selection, exits and case outcomes. The TRX
is a projection of the report checked by the native adapter: keep
definition and execution IDs, outcomes, counters and assembly agreement,
not host paths, process output or stacks. Keep the [current result tree](../../../../repo/docs/05-design/dotnet.md#transfer-and-closure)
for conflicting inner records. Retain only a child unit's test ID,
execution ID and outcome. Exclude unrelated branches even if they
reuse result tags. Never credit inner records as passes. Replaying
the sanitized report must reproduce the receipt's case outcomes. Count
even identical inner repeats for the physical UID check. Record original byte digests
separately. Inspect the failed stage even if later files are missing.
For a local copy set `LITEAGENSH_EVIDENCE` as below before the controlled
command. Never reuse its native directory. Local dirty inputs are
working-tree observations, not results for the recorded HEAD. The
workflow requires a clean checkout of the supplied candidate.

The Linux workflows set `LITEAGENSH_EVIDENCE` to a fresh external directory
per candidate and run attempt. To retain local results, export the variable
as an absolute path to an unused directory outside the checkout **before**
running the complete component suite. With that same value, check the
retained evidence again:

```sh
mise exec -- uv run --locked pytest scopes/lite-agensh/tests/supplemental.py::test_evidence
```

Inspect the [required names, categories and calibration](../../tests/lite_workspace/evidence.py).
The original case report has exactly the 18 [adopted IDs](https://github.com/hcoona/three/blob/a13e978b7edc5e41c6ba9cd688ef5a8462c0fd7e/src/private/app/workflow-delivery/Repository/verification-presets/dotnet/lite-agensh-verification-v1.json).
The seven exhaustive checks have private output directories; the host
publishes model and workspace diagnostics, including available outputs
on failure, separately from CI JSON. Expect synthetic traces, bounded
TLC diagnostics and explicit case results. Missing or stale output cannot
supply a result. A partial archive is diagnostic only.

Under `extensions/`, the [settling case](../05-design/settlement.md#additional-boundaries)
runs the controller's stop transaction after durable precommit.
The test-side evaluator acknowledges lifetime cancellation while
Git is blocked. Reject a late stop, an absent cancellation or a
missing cohort fence. This is not a live controller session.
The two death points also run under `extensions/` with a busy Git
prepare, an unreadable ancestry query and a successful retry. Repeating
finalization must return the same failed verdict, attempt and target.
An absent recovery acknowledgment remains incomplete even with a final
guard. A changed transaction, wrong OID, early release, lost event,
premature settlement or second publication must be rejected.
Move the verdict tuple to before its guard, delay it past release
or report a different stored attempt. Reject all three histories. At both
crash cuts require the competing writer's lock to survive the failed
call. Reject a lost lock or a blocked verify reporting another lock.

Bind the receipt to the exact immutable NDJSON bytes supplied to
[replay](../../tests/lite_workspace/replay.py), not the contents first
found at teardown. Substitute the after-CAS trace for the before-CAS
trace between classification and sealing: even though both were accepted,
publication must fail. Changing an already sealed file must also fail
the retained-evidence check.

## Projection checks

For each [organization projection](../../specs/AgenshOrganization.tla),
check the initial predicate and every step. The locked TLC tries the
action first in `[A]_v`. On the property side we test `UNCHANGED v`
first: `[UNCHANGED v \/ A]_v` allows exactly the same steps. Use the
**entire** projected tuple. For example, changing only a peer's channel
from zero to `-1` after initialization is neither a stream nor a lifecycle
stutter. Looking only at `streamOnlyVars` or `lifecycleOnlyVars` would
miss the shared fence. Do not add a self-loop to the generator: that
could hide a deadlock.

The four `ProjectionIsExact` theorems in the organization [proofs](#deductive-checks)
compare the three horizontal projections
with each plane's `SafetySpec` and the atomic projection with
`HighOrg!Spec`, including its fairness conjunct. These equivalences
do not prove progress. Run both organization configurations. As in
`EpochLifecycle`, the locked checker uses two temporal branches for
atomic fairness refinement and bounded termination. Removing either
can leave the state count unchanged. Require the [final scan](../../tests/lite_workspace/evidence.py)
over both branches and its finish before success, in the native output
and the retained diagnostic. An [earlier partial finish](../../tests/lite_workspace/test_retention.py)
does not count. Check the actual formulas too: branch counts cannot
identify the actions subject to fairness.

The [causal stream](../../specs/CausalStream.tla) also tests for a
stutter before trying the atomic stream actions. A stutter must preserve
the log, each peer's acknowledged indices and each peer's bootstrap
status. For example, moving a durable cursor past a visible immediate
message can change the acknowledgment set without changing the log.
The [strict proof](../../verification/CausalStreamProof.tlaps)
`AtomicStreamProjectionIsExact` compares the entire checked projection,
including initialization, with `HighStream!StreamSafetySpec`.
Check `EventualCausalConvergence` separately in the same
[configuration](../../verification/CausalStream.cfg).

## Deductive checks

These remain separate [project proof jobs](../../../../.github/workflows/lite-agensh-deductive-proofs.yml)
on changes to their inputs. Both require Linux x64 and access to the
pinned public tools. The pinned `tlapm` binary needs `GLIBC_2.42`;
use Ubuntu 26.04 or a compatible host for model proofs. The scalar
verifier needs the .NET 10 consumer runtime.
Run either explicitly; the default pytest selection does not make these
downloads or count the jobs as passed.

```sh
mise exec -- uv run --locked pytest -s scopes/lite-agensh/tests/supplemental.py::test_model_proofs
mise exec -- uv run --locked pytest -s scopes/lite-agensh/tests/supplemental.py::test_scalar_proofs
```

The [proof fixtures](../../tests/supplemental.py) check the pinned
tools in private directories. Require proof-module SANY and a fresh
strict TLAPS run on each of the twelve modules. Check the shipping
scalar source, clean PAL-CS translation diagnostics, exact generated
module set, postconditions and both F*/Pulse results without admissions.

## Evidence by boundary

- **System safety.** Under the organization parameters, every reachable
  scheduler step either performs one atomic organization action or leaves
  its abstract state unchanged. The proof covers the coupled publication of
  a turn's acknowledgments and cost, and the crash that can clear a pending
  integration request.
  [Reachable states](../../verification/OrganizationReachabilityProof.tlaps) ·
  [Whole-system safety theorem](../../verification/OrganizationSafetyProof.tlaps) ·
  [Turn actions](../../verification/OrganizationTurnProof.tlaps) ·
  [Crash and recovery actions](../../verification/OrganizationWorkspaceAtomicProof.tlaps)
- **Composition.** Each combined scheduler action projects onto each
  component protocol. The two organization TLC configurations also check
  refinement of the abstract fairness specification and eventual settlement.
  [Lifecycle projection](../../verification/OrganizationRefinementProof.tlaps) ·
  [Stream projection](../../verification/OrganizationStreamProof.tlaps) ·
  [Workspace projection](../../verification/OrganizationWorkspaceProof.tlaps)
- **Observation.** Cursor coherence is inductive. A completed turn adds the
  visible indices to the abstract acknowledgment set, including immediate
  messages received after the turn started.
  [Stream safety theorem](../../verification/CausalStreamProof.tlaps)
- **Workspace.** Committing the expected-old Git ref update linearizes integration.
  The invariants cover changes to the target, both crash windows and the
  ancestry test that determines the recovered proposal status.
  [CAS and recovery actions](../../verification/WorkspaceCasProof.tlaps) ·
  [Workspace safety theorem](../../verification/WorkspaceCasSafetyProof.tlaps)
- **Epoch and process scopes.** Every lifecycle step preserves the
  running-peer invariant and matches an abstract action or stutter. The
  process-scope model implements the lifecycle safety protocol under the
  published scope-name assumptions.
  [Epoch safety](../../verification/EpochLifecycleRefinementProof.tlaps) ·
  [Process-scope safety](../../verification/OsScopeRefinementProof.tlaps)
- **C# arithmetic contracts.** Pulse checks that `Reserve` produces a fresh
  positive channel within its input bounds and that `Account` applies the
  cumulative delta or returns the indeterminate sentinel for invalid readings
  and overflow. These contracts apply to the source compiled into the executable.
  [Shipping transitions](../../src/Kernel/Transitions.cs)
- **Adapter execution.** Controlled scenarios exercise real WAL transactions,
  Git ref locks and ancestry, the CLI, stdio MCP, process containment and
  recovery. Controller scenarios supply turn outcomes and cumulative costs
  through the peer-session interface. Separate tests pass typed SDK journal
  pages through the production recovery qualifier. They cover dispatch and
  reply identity, page continuity, terminal evidence and outstanding work.
  Live SDK event ordering and host accounting belong to the operational audit.
  [Scenarios](../../tests/LiteAgensh.Tests/)

### How an implementation step becomes visible

The SQLite write transaction owns both the state mutation and its causal
notification. The peer's helper launch identity and current `turn_snap`
gate delivery. A qualified turn completion installs the cursor pair and
updates the saved session's meter in the same commit. An abort discards
provisional delivery. When the soft limit is reached, the same transaction
fences all peer tokens. SQL constraint-failure tests independently regress
each cursor and check rollback of the charge, session and both cursors.

Git and SQLite have distinct commit points. The coordinator prepares a Git
transaction against the observed target, then verifies the current proposal
and review in SQLite. A successful expected-old ref update linearizes
integration. The durable `committing` row projects to `integrated` precisely
when the target contains the proposal head. Recovery reads that relation and
never replays the ref update. The receipt for a completed native dispatch
likewise belongs to its original session and dispatch nonce.

### Workspace trace replay

The driver opens a fresh public `init` run, supplies two controlled peer
channels, and submits the proposal, exact-head approval and integration request
through the runtime's collaboration entry point. The production evaluator
runs both configured check commands in its verification process. An external
observer pauses the Git protocol before or after an acknowledgment, reads
SQLite over a separate read-only connection, resolves refs and asks real Git
whether the target contains the proposal head. Each NDJSON row carries the run
identity, sequence, ref OIDs, linked review, request and verification attempts.
Each completed check supplies both its intended SQLite commit and the actual
HEAD that Git printed from the command's working directory.
The old and new OIDs in a ref command come directly from its stdin.
The shipping runtime has no trace hook. [Capture driver](../../tests/lite_workspace/capture.py)

| Linux scenario          | Observation checked against the model                                                                                                |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| Normal integration      | Exact-head checks pass in one attempt, SQLite enters `committing`, Git commits the expected-old update, then metadata settles.       |
| Death before Git commit | The evaluator is killed as it sends `commit`, before Git receives it. Public `finalize` reopens the proposal.                        |
| Death after Git commit  | The evaluator is killed after Git commits and before it sees Git's reply. Public `finalize` marks the proposal integrated.           |
| Competing target writer | A separate writer advances the target during verification. Git rejects the stale expected-old OID and the competing commit survives. |
| Approved head replaced  | A peer updates the proposal during verification. The old review and request clear, and the evaluator releases its prepared update.   |

Replay assigns small integers to observed OIDs while preserving identity. The
TLA+ wrapper calls the existing workspace actions and checks the observed
post-state on every row. Git prepare acknowledgments constrain a stuttering
step. Both crash windows require an [acknowledged recovery guard](../05-design/settlement.md#integration-and-recovery)
observed through Git's ref-update interface. A count across the entire
command cannot distinguish the unrelated guard on verdict publication.
Count attempted mutations on the same interface.
A calibration moves a separate disposable ref through the observer and checks
that the new OID and the mutation record are both visible.
The required replay retains the observations, named controls, TLC logs, case
report and the calibration's before, expected and observed OIDs with the
observer event. Look for `lite-agensh-workspace-traces` in the GitHub Actions
candidate run. Reruns append the attempt number to the artifact name.
[TraceSpec](../../specs/WorkspaceTrace.tla) · [Replay](../../tests/lite_workspace/replay.py)

A trace is accepted only when TLC reaches its explicit final observation.
Exhausting the finite search yields a rejection. Truncated input, mixed run
identities, or a missing recovery guard yield an incomplete result. A checker error fails the case, even for a negative input. The suite exercises
these distinctions with altered copies, including early ref publication, a
missing expected-old OID, mixed verification attempts, wrong check worktrees,
failed checks becoming successful, extra checks, retained stale approval,
a lost competing update, incorrect recovery status and a recovery write.
See the [controls](../../tests/lite_workspace/test_trace.py).
For a fresh focused run use the [pytest node above](#reproduce).
To inspect one retained synthetic NDJSON file, set `LITEAGENSH_TRACE`
to its path and run:

```sh
mise exec -- uv run --locked pytest -qs scopes/lite-agensh/tests/lite_workspace/inspect_trace.py::test_recording
```

Only an accepted witness passes this diagnostic. Older recordings without
the guard observations lack the required evidence. A replay on a copy or a
partial run cannot qualify the original artifact set or a new attempt.

#### Extending trace coverage

- When capturing a divergent candidate (`C != H`), peer-side `PeerSyncMerge`,
  concurrent authors or proposals, or a parent first observed after its child,
  revisit how replay binds Git OIDs to model commits.
  [Commit graph and replay cases (#2078)](https://github.com/hcoona/three/issues/2078)
- When adding a second runtime trace driver, for example for `CausalStream` or
  `EpochLifecycle`, consolidate the C# driver under the existing `tests/` tree.
  [Shared test host and subprocess checks (#2079)](https://github.com/hcoona/three/issues/2079)

### Scope and trusted operations

The abstract model uses bounded histories, unit cost observations and explicit
fairness assumptions. The concrete meter admits arbitrary nonnegative integral
nano-AIU deltas within its representation and preserves indeterminate spend.
The TLAPS safety theorems quantify over their stated parameters. The temporal
progress results run under the finite TLC configurations. The SQLite adapter,
Git, OS kernel, native SDK, compiler, PAL translation and proof backends lie
in the trusted boundary for their respective results. The five original cases, two retries and settling trace sample
one fast-forward proposal, two controlled peers and a killed evaluator on
Linux. Divergent merges, arbitrary interleavings, power loss, Windows process
death and cross-component liveness need their own evidence. Live native
evidence belongs to the separate
[operational audit](https://github.com/hcoona/three/issues/1552).

The previous generated scalar-to-model lemmas have been retired. The twelve
TLAPS modules establish model-level safety and refinement. SQLite transactions
and runtime admission and publication predicates are covered by the scenarios
and, for the workspace paths above, finite trace witnesses. A proof covering
every execution of the C# runtime remains open.

The replay consumes independent observations from multiple processes. We tried
the same NDJSON with the pinned TlaLink document reader. It requires its own
trace envelope; a semantic comparison in TlaLink would also need a binding and
capture integration. Reusing the locked TLC and workspace actions keeps that
additional integration outside the application.
[TlaLink trace document](https://github.com/microsoft/tlalink/blob/22d301426a5feb3ff53e47445dc669e1853345ea/src/tlalink/Common/TraceContracts.cs#L16-L28)
