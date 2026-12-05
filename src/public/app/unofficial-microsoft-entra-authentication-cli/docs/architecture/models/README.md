# Windows request lifetime models

A caller can authorize interaction, observe one terminal result on stdout, and
observe process exit. [EntraProcessContract](EntraProcessContract.tla) models
these obligations for one invocation. Starting a write commits its result.
Before a complete write has been observed, exit reports transport failure
(`2`). Afterward it reports success (`0`) or a typed failure (`1`). A
silent-only invocation cannot open interaction. A forced-interactive success
requires interaction. The public vocabulary comes from the
[result requirements](../../product/requirements/result-and-process-protocol.md).

[WindowsRequestLifetime](WindowsRequestLifetime.tla) separates three decisions
that can happen at different times. The coordinator classifies the provider's
response and attempts owned cleanup. The lifetime selects an outcome. The
process commits that outcome for delivery. Its projection hides the worker,
readiness and selected value until commitment. Entering interaction, committing,
observing the write and exiting each take one public step. Other steps leave
the projection unchanged. This use of a refinement mapping follows
[Lamport, sections 8–10](https://lamport.azurewebsites.net/tla/proving-safety.pdf#page=38).

| Source boundary                                                          | Concrete action and abstraction                                                                                                                                                                                                                                                                                                                                                                                                            |
| ------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| [RequestCoordinator](../../../Authentication.Core/RequestCoordinator.cs) | Discovery partitions the number of matching accounts into zero, one or many. Discovery failure ends the strategy. A silent interaction requirement can advance to interaction eligibility. The model starts at admitted requests. Opening owned UI marks the public interaction attempt. Parent creation can fail or be cancelled before the worker dispatches an interactive provider call.                                               |
| Provider return and validation                                           | A raw return reaches the post-await token check. Selection has cancelled the worker token, so a return arriving afterward is discarded. A worker already past the check can finish classifying its local candidate. Validation aggregates the account, tenant, operation, scope, type and lifetime checks. Provider exceptions can produce a local denial directly.                                                                        |
| [RequestLifetime](../../../Authentication.Core/RequestLifetime.cs)       | Selection cancels the worker token. Publishing the worker result and handling a host fault consult ready caller cancellation first and an expired entry budget second for pending work. The timer callback can itself win the lock and select timeout. A selected failure is stable. A selected success can still yield to caller cancellation or a host fault before commitment. Deadline expiry alone cannot replace a selected success. |
| [OwnedRequestHost](../../../Authentication.Windows/OwnedRequestHost.cs)  | Open, close initiation (which arms the shutdown bound), close request completion, native destruction and thread drain are distinct. Failure to request closure suppresses provisional success. An already selected outcome can trigger closure while the worker is still pending. External broker UI can survive process exit.                                                                                                             |
| [WindowsProcess](../../../Authentication.Windows/WindowsProcess.cs)      | Commitment samples the owned host under its lock, including local user cancellation or a fault whose callback has not yet forwarded it. It also rechecks caller cancellation. Watchdog expiry can terminate a stalled operation after a bound is armed, including while close initiation is blocked. Process exit ends local work at its last observed phase. Only the external broker can change afterward.                               |

The existing [lifetime scenarios](../../../../../../../tests/public/app/unofficial-microsoft-entra-authentication-cli/Authentication.Scenarios/RequestLifetimeScenarios.cs)
exercise delayed timer dispatch, pending dependencies, precommit cancellation
and host failure. The [owned-process scenarios](../../../../../../../tests/public/app/unofficial-microsoft-entra-authentication-cli/Authentication.Windows.Scenarios/OwnedProcessScenarios.cs)
exercise close initiation, faults around commitment and actual thread drain.
The model represents event order without elapsed durations, serialized bytes,
platform scheduling or a fairness assumption. These checks establish finite
safety and reachability. The raw-return and post-check witnesses inject a core host fault through
`RequestLifetime.FailHost`. The local-fault-at-commit witness uses the owned
host observation sampled by the Windows process. Source correspondence and real-host behavior require
separate evidence.

## Checking the model

From the repository root, run the [locked TLC wrapper](../../../../../../../docs/engineering/workspaces.md#tla)
with one configuration at a time. [WindowsLifetimeChecks](WindowsLifetimeChecks.tla)
imports the ordinary specification and supplies the assertions, witnesses and
independent mutation actions used by TLC.

```sh
model=src/public/app/unofficial-microsoft-entra-authentication-cli/docs/architecture/models
mise run tla:tlc -- -workers 1 -config "$model/$name.cfg" "$model/WindowsLifetimeChecks.tla"
```

`WindowsRequestLifetime.cfg` must finish successfully. It checks public
refinement, stable failures, cleanup ordering and ready-event priorities.
Each configuration below must instead produce its specified violation.
Witnesses run the ordinary model and negate the indicated reachable behavior.

| Configurations                                                    | Expected counterexample                                                                                                                                                |
| ----------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| SilentPromptCounterexample, ExitStatusCounterexample              | A prohibited prompt or rewritten status violates the public contract.                                                                                                  |
| LateCandidateCounterexample, SelectedFailureCounterexample        | A mutation overwrites a selected abort or another selected failure.                                                                                                    |
| DiscoveryFallbackCounterexample, UnrequestedUiCloseCounterexample | A mutation opens interaction after discovery failure or commits success before closure was requested.                                                                  |
| ProviderFailureCancelWitness, ProviderFailureDeadlineWitness      | Interactive denial is still provisional during close initiation. Caller cancellation or deadline wins selection there.                                                 |
| HostFaultRawReturnWitness, HostFaultWorkerWitness                 | A pending worker sees the host failure committed and written before the raw result returns, or before an already-started validation finishes.                          |
| LocalHostFaultAtCommitWitness                                     | With the local fault recorded before the provider returns, the worker can still publish provisional success. Commitment samples the fault and writes internal failure. |
| OwnedCreationFailureWitness, OwnedCreationCancelWitness           | A failed parent creation delivers mechanism unavailability. Local cancellation can deliver a typed abort while the opening worker is still pending.                    |
| StalledCleanupWitness                                             | Normal close initiation arms the process bound before worker publication. A stalled close ends with exit 2 and no result.                                              |
| PendingCloseAbortWitness, PostAbortCloseWitness                   | A typed abort can be written before closure begins. Closure can begin after the write.                                                                                 |
| PendingOwnedDrainWitness, BrokerWindowWitness                     | A completed success retains exit 0 while thread drain is pending. External broker UI can remain open after cancellation and exit.                                      |
