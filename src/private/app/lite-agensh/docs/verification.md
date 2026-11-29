# Verify LiteAgensh

The executable compiles the [annotated transitions](../Kernel/Transitions.cs)
as ordinary C#. The proofs and the controlled scenarios exercise different
boundaries of the same runtime. CI runs the proofs, all seven model configurations and the controlled Linux scenarios. The Windows .NET job exercises the same runtime against Git for Windows, SQLite and native process containment.

## Reproduce

From the repository root, with Git, curl, the repository .NET SDK
and the .NET 10 runtime installed:

```sh
app=src/private/app/lite-agensh
tools="$HOME/.cache/lite-agensh-proof"
bash "$app/verification/install.sh" "$tools"
bash "$app/verification/verify.sh" "$tools"
dotnet test --project tests/private/app/lite-agensh/LiteAgensh.Tests.csproj
```

The installer verifies SHA-256 digests of the TLAPS and F\*/Pulse releases and
builds PAL-CS from a fixed Git commit. The runner translates the production
file, checks translation diagnostics, enumerates its methods, and asks F\* to
verify each generated Pulse implementation. In a separate temporary directory
it materializes the `.tlaps` proof modules with their TLA+ module names and
runs TLAPS in strict mode with a fresh proof cache. This gives proofs access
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

| Boundary            | Checked statement                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| ------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Observation         | The [stream proof](../verification/CausalStreamProof.tlaps) establishes inductive cursor coherence and maps every concrete stream step and stutter to the atomic observation protocol under the model's peer domain.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| Workspace           | The [CAS proof](../verification/WorkspaceCasProof.tlaps) maps prepared updates, concurrent target advancement, both recovery windows and ancestry-based completion to the atomic workspace interpretation. The [workspace safety proof](../verification/WorkspaceCasSafetyProof.tlaps) establishes those premises by induction and proves that the full concrete safety specification implements atomic workspace safety.                                                                                                                                                                                                                                                                                                                                 |
| Epoch               | The [epoch proof](../verification/EpochLifecycleRefinementProof.tlaps) proves initialization, preservation of the running-peer invariant, and a matching abstract action or stutter for every lifecycle step.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| Process scopes      | The [scope proof](../verification/OsScopeRefinementProof.tlaps) proves the Tier 2 safety specification implements the Tier 1 lifecycle safety specification under the published scope-name assumptions.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| Composition         | The [lifecycle](../verification/OrganizationRefinementProof.tlaps), [stream](../verification/OrganizationStreamProof.tlaps) and [workspace](../verification/OrganizationWorkspaceProof.tlaps) proofs project every combined scheduler action onto the corresponding component safety protocol. The [turn proof](../verification/OrganizationTurnProof.tlaps) maps a completed turn to the atomic publication of its cursor and cost. The [crash proof](../verification/OrganizationWorkspaceAtomicProof.tlaps) maps crash and recovery to the atomic workspace interpretation. The two composed TLC configurations additionally check all three plane projections, the atomic organization specification and settlement under their fairness assumptions. |
| Component contracts | [The bridge proof](../verification/KernelRefinementProof.tlaps) uses PAL postconditions read directly from the shipping class. It relates token reservation, fencing, cursor decisions, metering, admission, Git precommit and the final verdict to their TLA+ definitions. Pulse checks those actual C# method bodies with signed 64-bit arithmetic.                                                                                                                                                                                                                                                                                                                                                                                                     |
| Adapter execution   | [Controlled scenarios](../../../../../tests/private/app/lite-agensh/) exercise real WAL transactions, Git ref locks, Git ancestry, the CLI, stdio MCP, process containment and recovery. A controlled provider supplies session events and cumulative costs.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |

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
