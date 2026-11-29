# Verify LiteAgensh

The executable compiles the [annotated transitions](../Kernel/Transitions.cs)
as ordinary C#. The proofs and the controlled scenarios exercise different
boundaries of the same runtime. CI runs the proofs, all seven model configurations and the controlled Linux scenarios. The Windows .NET job exercises the same runtime against Git for Windows, SQLite and native process containment.

## Reproduce

From the repository root, with Git, curl, mise, the repository .NET SDK
and the .NET 10 runtime installed:

```sh
app=src/private/app/lite-agensh
tools="$HOME/.cache/lite-agensh-proof"
mise install --locked java github:tlaplus/tlaplus
bash "$app/verification/install.sh" "$tools"
mise exec -- bash "$app/verification/verify.sh" "$tools"
dotnet test --project tests/private/app/lite-agensh/LiteAgensh.Tests.csproj
```

The installer verifies SHA-256 digests of the TLAPS and F\*/Pulse releases and
builds PAL-CS from a fixed Git commit. The runner translates the production
file, checks translation diagnostics, enumerates its methods, and asks F\* to
verify each generated Pulse implementation. In a separate temporary directory
it materializes the `.tlaps` proof modules with their TLA+ module names and
runs SANY on the entire proof set, then TLAPS in strict mode with a fresh proof cache. This gives proofs access
to the prover's standard library. The six executable model modules continue
to use the repository's locked SANY and TLC toolchain.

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
- **Workspace.** The prepared Git update is the integration commit point.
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
- **C# component contracts.** The bridge reads PAL postconditions from the
  shipping class. TLAPS relates its channel tokens, cursor decisions,
  metering, admission, Git precommit and final verdict to TLA+ actions.
  Pulse checks the translation of the eight methods compiled into the
  executable, including their signed 64-bit arithmetic.
  [Contract bridge](../verification/KernelRefinementProof.tlaps) ·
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
fences all peer tokens. SQLite invokes the C# cursor and fence functions
registered on the connection.

Git and SQLite have distinct commit points. The coordinator prepares a Git
transaction against the observed target, then verifies the current proposal
and review in SQLite. A successful expected-old ref update linearizes
integration. The durable `committing` row projects to `integrated` precisely
when the target contains the proposal head. Recovery reads that relation and
never replays the ref update. The receipt for a completed native dispatch
likewise belongs to its original session and dispatch nonce.

### Scope and trusted operations

The abstract model uses bounded histories, unit cost observations and explicit
fairness assumptions. The concrete meter admits arbitrary nonnegative integral
nano-AIU deltas within its representation and preserves indeterminate spend.
The TLAPS safety theorems quantify over their stated parameters. The temporal
progress results run under the finite TLC configurations. The SQLite adapter,
Git, OS kernel, native SDK, compiler, PAL translation and proof backends lie
in the trusted boundary for their respective results. The SQL projections
and protocol-to-adapter correspondence above are supported by code review
and executable scenarios. Live native evidence belongs to the separate
[operational audit](https://github.com/hcoona/three/issues/1552).

The SDK's Roslyn parser supplies the C# syntax tree. The bridge accepts the scalar Boolean, comparison and
integer operations used in the PAL predicates and emits the corresponding
TLA+ relations. It rejects unknown syntax. Review it together with the
[PAL-CS translation](https://github.com/FStarLang/pal-csharp/blob/68787f0d828dea85434e6ff75eab0c19f3fa17dc/doc/translation.md)
when extending the kernel beyond this fragment. The selected F\* release
includes Pulse. The compiled scalar fragment uses its standard integer and
Boolean operations. PAL's full upstream suite, including features that require
its source-built F\* configuration, is outside the application proof run.
