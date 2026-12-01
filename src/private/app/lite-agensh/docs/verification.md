# Verify LiteAgensh

Workflow Delivery v3 requires seven finite TLC configurations, controlled .NET
scenarios on Linux and Windows, and Linux Git and SQLite boundary trace replay
in the candidate's `Validate` gate. The test project enables the native Linux
variant and selects the preset that registers the model checks and replay.
[Quality selection](../../../../../tests/private/app/lite-agensh/workflow-delivery.quality.yml) ·
[Verification preset](../../workflow-delivery/Repository/verification-presets/dotnet/lite-agensh-verification-v1.json)

The project-owned workflow checks twelve model-level TLAPS proofs and two
signed-arithmetic C# contracts. Its triggers cover the model modules, proof
scripts, scalar transition source and their tool inputs. Workflow Delivery's
native .NET graph selects the scenarios on changes to inherited build inputs,
including `tests/Directory.Build.props`.
[Deductive proofs workflow](../../../../../.github/workflows/lite-agensh-deductive-proofs.yml)

## Reproduce

From the repository root, with Git, curl, mise, the repository .NET SDK
and the .NET 10 runtime installed:

```sh
app=src/private/app/lite-agensh
tools="$HOME/.cache/lite-agensh-proof"
mise install --locked java github:tlaplus/tlaplus
bash "$app/verification/install.sh" "$tools" model
mise exec -- bash "$app/verification/verify.sh" "$tools" model
bash "$app/verification/install.sh" "$tools" scalar
mise exec -- bash "$app/verification/verify.sh" "$tools" scalar
dotnet test --project tests/private/app/lite-agensh/LiteAgensh.Tests.csproj
traces=$(mktemp -d)
mise exec -- bash "$app/verification/workspace/verify.sh" "$traces"
```

The model job installs pinned TLAPS, runs SANY on the proof modules and uses a
fresh strict proof cache. The scalar job builds PAL-CS from a fixed commit,
checks translation diagnostics and verifies exactly the two expected generated
modules with the pinned F\*/Pulse release. Either job can run on its own.
The trace suite needs Git, .NET, Python 3.11 or newer, Java and the repository's locked TLC.

To rerun the seven finite safety and liveness configurations:

```sh
spec="$PWD/src/private/app/lite-agensh/specs"
for suite in AtomicOrganization CausalStream WorkspaceCas EpochLifecycle OsScopeRefinement AgenshOrganization AgenshOrganizationWorkspace
do
    module=${suite%Workspace}
    mise run tla:tlc -- -workers 4 -lncheck final -config "$spec/$suite.cfg" "$spec/$module.tla" || exit 1
done
```

## Evidence by boundary

- **System safety.** Under the organization parameters, every reachable
  scheduler step either performs one atomic organization action or leaves
  its abstract state unchanged. The proof covers the coupled publication of
  a turn's acknowledgments and cost, and the crash that can clear a pending
  integration request.
  [Reachable states](../verification/OrganizationReachabilityProof.tlaps) ·
  [Whole-system safety theorem](../verification/OrganizationSafetyProof.tlaps) ·
  [Turn actions](../verification/OrganizationTurnProof.tlaps) ·
  [Crash and recovery actions](../verification/OrganizationWorkspaceAtomicProof.tlaps)
- **Composition.** Each combined scheduler action projects onto each
  component protocol. The two organization TLC configurations also check
  refinement of the abstract fairness specification and eventual settlement.
  [Lifecycle projection](../verification/OrganizationRefinementProof.tlaps) ·
  [Stream projection](../verification/OrganizationStreamProof.tlaps) ·
  [Workspace projection](../verification/OrganizationWorkspaceProof.tlaps)
- **Observation.** Cursor coherence is inductive. A completed turn adds the
  visible indices to the abstract acknowledgment set, including immediate
  messages received after the turn started.
  [Stream safety theorem](../verification/CausalStreamProof.tlaps)
- **Workspace.** Committing the expected-old Git ref update linearizes integration.
  The invariants cover changes to the target, both crash windows and the
  ancestry test that determines the recovered proposal status.
  [CAS and recovery actions](../verification/WorkspaceCasProof.tlaps) ·
  [Workspace safety theorem](../verification/WorkspaceCasSafetyProof.tlaps)
- **Epoch and process scopes.** Every lifecycle step preserves the
  running-peer invariant and matches an abstract action or stutter. The
  process-scope model implements the lifecycle safety protocol under the
  published scope-name assumptions.
  [Epoch safety](../verification/EpochLifecycleRefinementProof.tlaps) ·
  [Process-scope safety](../verification/OsScopeRefinementProof.tlaps)
- **C# arithmetic contracts.** Pulse checks that `Reserve` produces a fresh
  positive channel within its input bounds and that `Account` applies the
  cumulative delta or returns the indeterminate sentinel for invalid readings
  and overflow. These contracts apply to the source compiled into the executable.
  [Shipping transitions](../Kernel/Transitions.cs)
- **Adapter execution.** Controlled scenarios exercise real WAL transactions,
  Git ref locks and ancestry, the CLI, stdio MCP, process containment and
  recovery. Controller scenarios supply turn outcomes and cumulative costs
  through the peer-session interface. Separate tests pass typed SDK journal
  pages through the production recovery qualifier. They cover dispatch and
  reply identity, page continuity, terminal evidence and outstanding work.
  Live SDK event ordering and host accounting belong to the operational audit.
  [Scenarios](../../../../../tests/private/app/lite-agensh/)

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
The shipping runtime has no trace hook. [Capture driver](../verification/workspace/capture.py)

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
step. Both crash cases require a target guard observed through Git's ref-update
interface during public recovery and count mutations on that same interface.
A calibration moves a separate disposable ref through the observer and checks
that the new OID and the mutation record are both visible.
The required replay retains the observations, named controls, TLC logs, case
report and the calibration's before, expected and observed OIDs with the
observer event. Look for `lite-agensh-workspace-traces` in the GitHub Actions
candidate run. Reruns append the attempt number to the artifact name.
[TraceSpec](../specs/WorkspaceTrace.tla) · [Replay](../verification/workspace/replay.py)

A trace is accepted only when TLC reaches its explicit final observation.
Exhausting the finite search yields a rejection. Truncated input, mixed run
identities, a missing recovery guard and tool errors yield an incomplete result. The suite exercises
these distinctions with altered copies, including early ref publication, a
missing expected-old OID, mixed verification attempts, wrong check worktrees,
failed checks becoming successful, extra checks, retained stale approval,
a lost competing update, incorrect recovery status and a recovery write.
To inspect one trace, run `mise exec -- python3 "$app/verification/workspace/replay.py" "$traces/before_cas.ndjson"`.
[Controls](../verification/workspace/check_suite.py)

#### Extending trace coverage

- When capturing a divergent candidate (`C != H`), peer-side `PeerSyncMerge`,
  concurrent authors or proposals, or a parent first observed after its child,
  revisit how replay binds Git OIDs to model commits.
  [Commit graph and replay cases (#2078)](https://github.com/hcoona/three/issues/2078)
- When adding a second runtime trace driver, for example for `CausalStream` or
  `EpochLifecycle`, consolidate the C# driver under `tests/private/app/lite-agensh/`.
  [Shared test host and subprocess checks (#2079)](https://github.com/hcoona/three/issues/2079)

### Scope and trusted operations

The abstract model uses bounded histories, unit cost observations and explicit
fairness assumptions. The concrete meter admits arbitrary nonnegative integral
nano-AIU deltas within its representation and preserves indeterminate spend.
The TLAPS safety theorems quantify over their stated parameters. The temporal
progress results run under the finite TLC configurations. The SQLite adapter,
Git, OS kernel, native SDK, compiler, PAL translation and proof backends lie
in the trusted boundary for their respective results. The five traces sample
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
