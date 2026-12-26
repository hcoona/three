# From a run directory to an integrated proposal

The [runtime contract](../04-contracts/runtime.md) and
[organization design](../02-architecture/organization.md) describe the
peers, epochs, scopes and meter. These are the observable commit points
for [initialization](../03-requirements/organization.md#la-req-017)
and [integration](../03-requirements/organization.md#la-req-011).

## Admission

[RunAdmission](../../specs/RunAdmission.tla) begins with a fresh, invalid
or occupied request. The local probe starts with an existing Git base.
Parsing or refusing an occupied state root cannot admit a new run.
[Initialize](../../src/Storage/RunContext.cs) reserves the directory
before binding: that directory alone is **not** a runnable state.
After [creating the store and recording the run ID](../../src/Storage/RunStore.cs),
the binding commit persists configuration, goal and base. The
[worktree setup](../../src/Workspace/GitWorkspace.cs) records its own
inventory. The readiness commit publishes the initial peers, epoch and task.
Only then do the workspace and stream models apply. Interruptions can
leave evidence requiring inspection, not permission to resume initialization.
The finite model abstracts away directory disposal, Git errors, and
the contents of configuration. Check them through native scenarios
and the actual published command.

## Integration and recovery

[WorkspaceCas](../../specs/WorkspaceCas.tla) begins at one base.
A peer request is not integration. During verification the peer or
target can move. The candidate and integration commands check distinct
stages of one attempt even when their commits coincide. A failed guard
must not overwrite a competing advance or clear a different head's request.
A prepared Git update is still a stutter at the abstract workspace.
[EvaluateAdmittedAsync](../../src/Workspace/WorkspaceIntegrator.cs)
commits the proposal's `committing` metadata and event before telling
Git to commit. Once that happens, cancellation does not authorize
abandoning completion. A successful expected-old update implements
`ExecuteArtifactCas` and linearizes [AtomicIntegrate](../../specs/AtomicOrganization.tla).
`MappedProposals` projects pending metadata using ancestry. The row in
SQLite by itself does not tell whether the update happened.

After process death, recover from the actual target, not a guessed
outcome. The prepared **verify** must cover the ancestry operation
and the SQLite row-plus-event commit. A guard acquired only to label
the final verdict is too late ([#2586](https://github.com/hcoona/three/issues/2586)).
The [proxy](../../tests/lite_workspace/git_proxy.py) records Git's
prepare acknowledgment before delivering it, the guard transaction
and lock identity, ancestry arguments and outcome, and a separate WAL
snapshot before forwarding EOF or a release. These observations refer
to the disposable Linux files backend. A missing recovery acknowledgment
does not qualify; a wrong identity or release before settlement contradicts
the protocol. The read-only observers never delete a lock.

[GuardedTrace](../../specs/GuardedTrace.tla) conjoins the evidence with
[WorkspaceTrace](../../specs/WorkspaceTrace.tla). It projects a successful
recovery to one `RecoverAndReconcileStores` action. A busy verify or a
Git read error must fail the command and preserve `committing` with
the request and its single coordinator event. Those attempts stutter
for this projection. Sample the competing writer's lock after Git
acknowledges prepare, at the blocked verify and again before closing
the holder. Keep the original file descriptor open across the call
to prevent inode recycling. A missing or replaced lock fails the
observation even if the proposal is unchanged. The samples cover
the local files backend, not continuous surveillance of the ref.
After a successful retry, exit 1 from Git ancestry
means **not landed**, not an unreadable ref: reopen the proposal. Exit 0
means integrated. In both cases clear the request once, append one event,
and leave the target untouched. The interrupted epoch closes as
`FaultedClosed`; the public command returns a stored **Failed** verdict
even if the proposal landed. Repetition must preserve the attempt, target,
verdict and settlement. In the same WAL snapshots check the separate
publication guard: at prepare only `final_verdict = Unverified` may be
present; before release, the verdict, attempt and target must already
match the returned tuple. Publication outside either boundary is not
a witness, even if a repeated command returns the expected reply.

## Additional boundaries

These [controlled regressions](https://github.com/hcoona/three/issues/2588)
distinguish the following refinements:

- [ProtectedDiff](../../specs/WorkspaceCas.tla) compares the protected
  entries in the target and candidate trees. A rename into or out of the
  protected set changes one endpoint. A protected edit and its full
  withdrawal leave that entry unchanged, even with a public change still
  to land. Compare the actual approval decision, not the commit subjects.
- [Composed precommit](../../specs/AgenshOrganization.tla) cannot
  succeed once settling starts. In the opposite order, the observer
  pauses Git **after** SQLite publishes `committing` but **before**
  forwarding the commit command. The test driver invokes the real
  [epoch stop](../../src/Runtime/EpochState.cs), cancels the evaluator's
  lifetime token and acknowledges cancellation before Git proceeds.
  Fencing the cohort stutters for the workspace. Both the Git update
  and metadata settlement must still finish.
  [GuardedTrace](../../specs/GuardedTrace.tla) checks the four sampled
  cuts, not an arbitrary lifecycle trace. This wire pause comes too late
  to expose a cancellation check just before calling Git. Also use the
  [clock seam](../../tests/LiteAgensh.Tests/PrecommitCancellationTests.cs)
  to race cancellation with the conditional write under the prepared
  ref lock. A clean refusal before publishing is distinct from a lost
  completion after `committing` becomes durable.
  Independently, use a fixture-only SQLite trigger to expose the fenced
  `Settling` state as soon as the precommit event is durable, without
  cancelling the evaluator. This collapses two adjacent changes to
  test the pre-call phase predicate. It does not model the actual
  stop transaction; the wire schedule exercises that separately.
- [SpawnVerifyDescendant and VerifyDescendantExit](../../specs/OsScopeRefinement.tla)
  delimit the lifetime of a check's child. A file held exclusively by
  the child makes its survival visible. Parent exit alone cannot justify
  starting the next command. Check a normal return and a deadline;
  the latter must stop the attempt and record `TimedOut` without
  inventing a successful exit. The final verdict follows settlement
  of the verify scope. Finite host delays and an owned process tree are
  assumptions, not guarantees about unrelated or escaping processes.

## Local pipe lifetime

[LocalHandoff](../../specs/LocalHandoff.tla) starts after ownership and
recovery checks. A new, paused or interrupted eligible run begins
unbound. The model covers one coordinator listener or three root
channels, including partial acquisition, refusal after binding and
one explicit new call after a bind failure. Hard exit is not orderly
release. The next controller can replace its stale socket only under
the [usual host assumptions](../04-contracts/runtime.md#local-pipes).
There is no persisted ready flag.

- `Bind` reserves a slot. `Ready` means the set exists, not that a
  peer has connected. The coordinator constructs its first server
  synchronously. `Admit` for a run is [Activate](../../src/Runtime/EpochState.cs)'s
  SQLite commit, including the predecessor fence. Until then a queued
  connection cannot reach a handler. A rejected activation disposes
  the unused listener.
- For a root, all three streams in [ScopedProcess](../../src/Platform/EffectScopes.cs)
  precede entry into the existing launch protocol. The journal and
  [OS exit checks](../../specs/OsScopeRefinement.tla) remain necessary.
  Closing stdin after startup need not keep its socket visible. The
  directory lease remains until the last stream is disposed.
- `Accept` hands off a connection. For one otherwise valid peer
  operation, `Decide` observes the fence **at the transaction**, not
  at connection or reply. A later fence cannot undo a commit. The
  [coordinator](../../src/Transport/CoordinatorPipe.cs) still holds
  the prepared Git guard across [Call](../../src/Coordination/Collaboration.cs).
  A disconnected caller need not receive the result.
- The controller observes the serving task alongside runtime work.
  On stop it cancels waits and joins the accept loop and clients,
  including a silent client, before releasing their address. A
  completed task can stop using a stream before the modeled `Join`.
  Binding and release alone stutter with respect to the epoch;
  neither replaces settlement. `Concludes` assumes finite service,
  terminating I/O or cancellation and weak fairness of the next
  step. This is not a bound on OS latency or a proof of live SDK
  recovery.

[LocalPipeName](../../src/Platform/LocalPipeName.cs) preserves the
[.NET 11.0.1 leaf](https://github.com/dotnet/dotnet/blob/d203efbcc95e6e682202de9bfe890a1bfd20a3f9/src/runtime/src/libraries/System.IO.Pipes/src/System/IO/Pipes/PipeStream.Unix.cs#L185-L227).
For Linux x64, count UTF-8 bytes in the temp path with separator,
`CoreFxPipe_`, the full stem and suffix, plus a NUL. Direct addressing
requires at most 108 bytes **and** a path unchanged by lexical
normalization: binding follows physical links, but [socket cleanup](https://github.com/dotnet/dotnet/blob/d203efbcc95e6e682202de9bfe890a1bfd20a3f9/src/runtime/src/libraries/System.Net.Sockets/src/System/Net/Sockets/UnixDomainSocketEndPoint.cs#L149-L156)
also uses a full path. Otherwise each process opens the original
directory with `O_PATH | O_CLOEXEC` and addresses that same leaf via
`/proc/self/fd/<fd>/` (at most 80 bytes including the leaf, before
NUL). This is a static identity and length condition; descriptor
numbers need not agree. All listeners for one coordinator share
one lease because the runtime shares its listening socket by path
string. Keep the descriptor open through disposal so its number
cannot be reused for a different directory during cleanup.

## Final check settlement

For [LA-REQ-015](../03-requirements/organization.md#la-req-015),
[CommandSettlement](../../verification/CommandSettlement.tla) starts
after a controlled descendant of the first command has taken the lease.
Assume a paused quiescent epoch, exact metering, no unrelated effects or
crashes, a timely successful second command if admitted after settlement,
and eventual teardown. Weak fairness of the next step under these
finite schedules implies publication; it does not bound OS latency.

On Windows, [the wrapper](../../src/Platform/PlatformChild.cs) waits
for command return **and** both output pumps. [The runner](../../src/Platform/VerificationRunner.cs)
stops the command job before returning its result. A timely drain permits
success; a retained writer, a blocked parent and late observation can all
yield the same timeout. A drain after timeout cannot reverse that result.
POSIX can clear descendants before finishing capture. Do not transfer
that order to Windows. The [controlled comparison](https://github.com/hcoona/three/actions/runs/51897986801/job/160454549152)
showed a first-command timeout with default Windows redirection but
two successes with [restricted inheritance](https://github.com/dotnet/runtime/blob/ee358105ac01d75539f3b08a5afd8230664af4ff/src/libraries/System.Diagnostics.Process/src/System/Diagnostics/ProcessStartInfo.cs#L248-L293).
Redirecting the child's standard streams alone does not exclude
other inheritable handles. Isolate the returning-parent fixture,
not arbitrary user checks.

`ObserveEmpty` and `ObserveFree` separate absence of the child and
availability of its lease; the model does not prescribe an OS order
between those observations. `Continue` means admitting a successor:
[RunChecksAsync](../../src/Workspace/WorkspaceIntegrator.cs) inserts a
second final row before running it. The `continued` marker instead
requires the successor to have acquired the lease. An early failed open
can leave a row without a marker. The scope state sampled after
publication is not a timestamp for either event.

The child lifetime follows the pattern in [process scopes](../../specs/OsScopeRefinement.tla);
this is not a replay of an open epoch. Command steps stutter between
`BeginVerifyFinal` and `CompleteVerifyFinal` in the [lifecycle](../../specs/EpochLifecycle.tla).
Only the guarded SQLite verdict commit implements publication.
The [finite check and controls](../../tests/test_models.py) distinguish
return without drain, drain or lease release without settlement, and
continuation after expiry. Compare the [native observations](../06-acceptance/verification.md#command-observations)
separately; these schedules do not explain a particular host failure.

## Distinguishing failures

In [the equality control](../../verification/UseTip.cfg), two independent
branches land in sequence. A merge has both ancestors, but the second
head is not the tip. A crash before metadata settlement followed by
equality-based recovery violates the abstract workspace action. Check
the four [native ancestry scenarios](../../tests/LiteAgensh.Tests/ProposalRecoveryTests.cs)
with and without a further target advance. These start from a seeded
row, not a replayed process death. The [abandoned precommit](../../verification/AbandonPending.cfg)
control keeps fairness but replaces recovery with stuttering. A stranded
`committing` row violates `RequestResolutionLiveness`. The positive
[finite configuration](../../verification/WorkspaceCas.cfg) assumes
weak fairness and eventually no further crashes or requests. Real
progress needs a retrying operator or controller, settled predecessor
scopes, forward-moving history and available stores. No claim covers
permanent outages, power loss, force-rewritten refs or arbitrary schedules.
