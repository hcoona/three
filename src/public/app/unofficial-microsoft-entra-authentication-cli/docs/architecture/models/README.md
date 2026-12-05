# Windows request lifetime models

[EntraProcessContract](EntraProcessContract.tla) models one authentication
invocation. `StartInteraction` records the start of owned UI opening.
`DispatchInteractive` separately records entry into the provider's interactive
method. The first step can occur without the second. Silent-only requests
permit neither step, and forced-interactive success requires dispatch.
[V2-REQ-014](../../product/requirements/strategy-interaction-and-host.md#v2-req-014-explicit-per-request-interaction-permission)

`Commit(outcome)` fixes the result for delivery and changes the abstract stage
to `writing`. In the process, commitment precedes native stdout I/O. Bytes may
reach the caller later, in whole or in part. `Observe` records the host's
observation that the complete frame was written. `Exit` records 0 for observed
success, 1 for an observed typed failure, or 2 for unobserved delivery.
[Result requirements](../../product/requirements/result-and-process-protocol.md)

[WindowsRequestLifetime](WindowsRequestLifetime.tla) projects these transitions
from the request lifetime. Worker classification, host readiness and the
lifetime's provisional selection remain private. The projected delivery first
contains the result at commitment. Neither the public nor the lifetime model
tracks the number of bytes visible to the reader. The separate output model below examines
the writer and watchdog handoff that the lifetime specification assumes.
[Refinement mappings in Lamport, sections 8–10](https://lamport.azurewebsites.net/tla/proving-safety.pdf#page=38).

| Source boundary                                                          | Concrete action and abstraction                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| ------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [RequestCoordinator](../../../Authentication.Core/RequestCoordinator.cs) | The worker records zero, one or many matching accounts before applying strategy. Many always yields ambiguity. One starts silent acquisition except in forced-interactive mode. Zero goes directly to eligibility, which refuses silent-only requests. Discovery failure ends the strategy. A silent interaction requirement can advance to interaction eligibility. The model starts at admitted requests. Opening owned UI authorizes no token. A successful nonzero parent readiness result permits the coordinator to check its token and invoke the interactive provider. Creation can fail or be cancelled before dispatch. |
| Provider return and validation                                           | A raw return reaches the post-await token check. Selection has cancelled the worker token, so a return arriving afterward is discarded. A worker already past the check can finish classifying its local candidate. Validation aggregates the account, tenant, operation, scope, type and lifetime checks. Provider exceptions are classified independently of candidate validation.                                                                                                                                                                                                                                              |
| [RequestLifetime](../../../Authentication.Core/RequestLifetime.cs)       | Selection cancels the worker token. Publishing the worker result and handling a host fault consult ready caller cancellation first and an expired entry budget second for pending work. The timer callback can itself win the lock and select timeout. A selected failure is stable. A selected success can still yield to caller cancellation or a host fault before commitment. Deadline expiry alone cannot replace a selected success.                                                                                                                                                                                        |
| [OwnedRequestHost](../../../Authentication.Windows/OwnedRequestHost.cs)  | Open, close initiation (which arms the shutdown bound), close request completion, native destruction and thread drain are distinct. Failure to request closure suppresses provisional success. An already selected outcome can trigger closure while the worker is still pending. External broker UI can survive process exit.                                                                                                                                                                                                                                                                                                    |
| [WindowsProcess](../../../Authentication.Windows/WindowsProcess.cs)      | Commitment samples the owned host under its lock, including local user cancellation or a fault whose callback has not yet forwarded it. It also rechecks caller cancellation. Watchdog expiry can terminate a stalled operation after a bound is armed, including while close initiation is blocked. Process exit ends local work at its last observed phase. Only the external broker can change afterward.                                                                                                                                                                                                                      |

The public outcome names match the [Protocol 1 result schema](../../../contracts/v1/result.schema.json)
and the [core serializer](../../../Authentication.Core/ResultProjection.cs).
The lifetime starts with an admitted request, so the public admission outcome
`invalid_request` is outside its reachable results. Source names and phase
labels project to wire names at the result boundary.

At discovery, silent acquisition and interactive acquisition, the coordinator
preserves seven provider failures: interaction required, ambiguous account,
identity validation failure, cancellation, denial, mechanism unavailable and
temporary unavailability. A provider's reported timeout, invalid request,
unknown failure, or an unexpected exception yields internal failure. Only a
silent interaction challenge makes the worker eligible for a fallback. A
challenge during discovery or interactive acquisition remains a failure.
The coordinator attempts owned closure before publishing an interactive worker
result. If the lifetime has already selected an outcome and cancelled the
worker token, the next token check stops fallback and the worker's final return
cannot replace the selection. Provider-reported cancellation can also be a
typed failure without an external caller signal. The model groups causes that
have the same public outcome and omits diagnostic reason text.

The coordinator's last cancellation check and the following interface call run
without the lifetime lock. The worker retains the arguments it has prepared.
This applies to account discovery, silent acquisition after a unique match,
the host-open request, and interactive acquisition using a published nonzero
HWND. Selection can cancel the request token in this gap. The result can even
be committed and written before the worker enters the interface with that
cancelled token. The model's `Invoke` step records this late entry.
[LocalWindowsProvider.PrepareOperation](../../../Authentication.Windows/LocalWindowsProvider.cs)
checks cancellation first for discovery, silent acquisition and interactive
acquisition. If it delegates the call, the
[MSAL provider](../../../Authentication.Windows/MsalAuthenticationProvider.cs)
checks the token again. The host checks it before starting owned work. Thus a raw interface call does not itself start broker
UI, publish another result, or change the chosen exit status. Process exit ends
worker execution.

For owned UI, the hidden-parent thread can already be in native creation when
the lifetime ends. The model hides native allocation and checks the final host
readiness gate separately from publication under the host lock. A successful
task result retains its HWND even if local window cancellation is queued before
the coordinator resumes. The next coordinator token check determines whether
an interactive call is prepared. The [owned host scenarios](../../../../../../../tests/public/app/unofficial-microsoft-entra-authentication-cli/Authentication.Windows.Scenarios/OwnedHostScenarios.cs)
exercise caller cancellation during pending creation. The [owned process fixture](../../../../../../../tests/public/app/unofficial-microsoft-entra-authentication-cli/Authentication.Windows.Scenarios/OwnedProcessChild.cs)
also injects a synchronous close on the creating thread before readiness.
Ordinary native message pumping starts after readiness publication. Visibility
and timing of an external WAM window are outside these interface-call checks.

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

## Windows stdout handoff

The [process design](../../designs/windows-ado-authentication.md#result-diagnostics-and-compatibility)
allows a caller-readable frame with exit 2 when the bound wins before the host
observes successful completion of the stdout operation. After that observation, V2-REQ-030 requires the
typed status even if cleanup stalls.

[WindowsOutputHandoff](WindowsOutputHandoff.tla) models the independent writer
and watchdog in [WindowsProcess](../../../Authentication.Windows/WindowsProcess.cs)
for one committed success or one representative typed failure. Native transfer
can make the frame visible before [Write](../../../Authentication.Windows/WindowsStandardHandles.cs)
returns true. The worker then publishes the typed status. A separate event
marks expiry of the applicable bound. The watchdog can run later, detect the
expired bound, sample the published status, and terminate. The writer can still
run between any two of those operations. An ordinary drained exit before expiry follows
the published success (0) or typed failure (1). A failed stdout operation may leave zero bytes, a prefix, or
a complete frame. For example, a final file-position update can fail after an
asynchronous disk transfer. Only a successful return can publish a typed
status. If ordinary cleanup finishes before cutoff, the process exits 2 without waiting for cutoff. A zero-progress
retry stutters at the current transfer extent. The model represents
event order without a clock or a scheduling fairness assumption.

Two source schedules disagree with the required handoff.

- The worker observes a complete write **before expiry**. The watchdog then
  reads an empty published status and terminates with 2. This violates
  V2-REQ-030 and the Windows design. Publication after the watchdog's read,
  even before actual termination, cannot repair that snapshot.
- The bound expires **before the worker observes completion**. Even after
  `ExceededBound` has returned true, the worker can observe a complete write
  and publish before the watchdog reads the status. The resulting typed exit
  violates the Windows design's explicit exit-2 rule. V2-REQ-030 alone does
  not define precedence for an already expired bound and late observation.

A complete frame alone fixes neither ordering. If the bound wins before
observation and the watchdog reads before publication, exit 2 is permitted
even when the reader sees a complete frame before termination. The lifetime
refinement assumes the required handoff. The independent source model exposes
these two discrepancies without assuming an atomic native write, publication
or watchdog decision.

## Checking the model

Run each example from the repository root using the [locked TLC wrapper](../../../../../../../docs/engineering/workspaces.md#tla).
To run another row, replace the configuration filename in that group's command.
Each group's first configuration must pass. For a witness, TLC must violate the
configured property and show the described reachable behavior. A mutation must
violate the property it challenges. A parse error or undefined operator is a
setup failure. For a refinement violation, TLC may identify the source line of
the public action in the counterexample.

### WindowsLifetimeChecks

```sh
model=src/public/app/unofficial-microsoft-entra-authentication-cli/docs/architecture/models
mise run tla:tlc -- -workers 1 -config "$model/WindowsRequestLifetime.cfg" "$model/WindowsLifetimeChecks.tla"
```

| Configurations                                                                 | Expected TLC result                                                                                                                                                                  | Expected violated property (in configuration order)                             |
| ------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------- |
| WindowsRequestLifetime                                                         | Pass. Checks public refinement, stable failures, cleanup ordering and ready-event priorities.                                                                                        | None                                                                            |
| DiscoveryTransientWitness, SecondInteractionChallengeWitness                   | Discovery can return a transient failure. A second challenge delivers interaction required after the owned close attempt finishes, even if it fails.                                 | `NoDiscoveryTransientResult`, `NoSecondChallengeResult`                         |
| AmbiguousDiscoveryCounterexample                                               | Routing a many-match discovery observation to silent acquisition violates the strategy policy.                                                                                       | `DiscoveryPolicy`                                                               |
| ForcedDispatchSuccessWitness                                                   | Forced mode can dispatch the provider, deliver validated success and exit 0.                                                                                                         | `NoForcedDispatchSuccess`                                                       |
| LateInteractiveEntryWitness, LateEntryRewritesResultCounterexample             | A prepared interactive provider call can enter after a failure has been written. Replacing that failure on late entry violates public refinement.                                    | `NoInteractiveEntryAfterDelivery`, `RefinesProcessContract`                     |
| OpeningWithoutDispatchCounterexample                                           | A forced-interactive success produced after opening the UI without dispatching the provider violates public refinement.                                                              | `RefinesProcessContract`                                                        |
| CallerCancellationDuringOpeningWitness, DispatchDuringLocalCancellationWitness | Propagated caller cancellation can end a pending open without dispatch. After readiness, a local window cancellation can precede provider dispatch while forwarding remains pending. | `NoCallerCancellationDuringOpening`, `NoDispatchDuringLocalCancellation`        |
| SilentPromptCounterexample, ExitStatusCounterexample                           | A prohibited prompt or rewritten status violates the public contract.                                                                                                                | `RefinesProcessContract`                                                        |
| LateCandidateCounterexample, SelectedFailureCounterexample                     | A mutation overwrites a selected abort or another selected failure.                                                                                                                  | `AbortIsTerminal`, `SelectedFailureIsStable`                                    |
| DiscoveryFallbackCounterexample, UnrequestedUiCloseCounterexample              | A mutation opens interaction after discovery failure or commits success before closure was requested.                                                                                | `DiscoveryFailurePreventsInteraction`, `CloseRequestedBeforeInteractiveSuccess` |
| ProviderFailureCancelWitness, ProviderFailureDeadlineWitness                   | Interactive denial is still provisional during close initiation. Caller cancellation or deadline wins selection there.                                                               | `CancelWitness`, `DeadlineWitness`                                              |
| HostFaultRawReturnWitness, HostFaultWorkerWitness                              | A pending worker sees the host failure committed and written before the raw result returns, or before an already-started validation finishes.                                        | `HostFaultPreventsRawReturn`, `HostFaultPreventsWorkerCompletion`               |
| LocalHostFaultAtCommitWitness                                                  | With the local fault recorded before the provider returns, the worker can still publish provisional success. Commitment samples the fault and writes internal failure.               | `NoCommitWithPendingLocalFault`                                                 |
| OwnedCreationFailureWitness, OwnedCreationCancelWitness                        | A failed parent creation delivers mechanism unavailability. Local cancellation can deliver a typed abort while the opening worker is still pending.                                  | `CreationCannotFail`, `CreationCannotBeCancelled`                               |
| StalledCleanupWitness                                                          | Normal close initiation arms the process bound before worker publication. A stalled close ends with exit 2 and no result.                                                            | `ValidatedCleanupCannotEndInTransportFailure`                                   |
| PendingCloseAbortWitness, PostAbortCloseWitness                                | A typed abort can be written before closure begins. Closure can begin after the write.                                                                                               | `PendingClosePreventsAbortDelivery`, `ObservedAbortPreventsCloseRequest`        |
| PendingOwnedDrainWitness, BrokerWindowWitness                                  | A completed success retains exit 0 while thread drain is pending. External broker UI can remain open after cancellation and exit.                                                    | `PendingOwnedDrainPreventsSuccessfulExit`, `CancelledBrokerWindowCloses`        |

### WindowsOutputChecks

The two race configurations exercise the unmodified source model and expose its disagreements with the required handoff.

```sh
model=src/public/app/unofficial-microsoft-entra-authentication-cli/docs/architecture/models
mise run tla:tlc -- -workers 1 -config "$model/WindowsOutputHandoff.cfg" "$model/WindowsOutputChecks.tla"
```

| Configurations                                                             | Expected TLC result                                                                                                                                    | Expected violated property (in configuration order)                           |
| -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------- |
| WindowsOutputHandoff                                                       | Pass. Typed exits require a complete frame, normal completion matches the outcome, and termination uses the sampled publication.                       | None                                                                          |
| OutputPublicationRace                                                      | The unmodified source behavior violates the public refinement after a successful observed write and before publication.                                | `RefinesProcessContract`                                                      |
| LateObservationPublicationRace                                             | The watchdog detects expiry, then the worker observes and publishes before the status read. The resulting typed exit violates the Windows cutoff rule. | `ExpiredBeforeObservationYieldsTransport`                                     |
| EmptyFailedWriteWitness, PartialFailedWriteWitness, FullFailedWriteWitness | A failed stdout operation can leave zero bytes, a prefix, or a complete frame and exit 2 before cutoff.                                                | `NoEmptyTransportExit`, `NoPartialTransportExit`, `NoFullFailedTransportExit` |
| PromoteFailedWriteCounterexample                                           | Inferring a successful return from a complete frame after the write failed violates failed-write safety.                                               | `FailedWriteCannotDeliver`                                                    |
| StaleWatchdogSampleWitness                                                 | An in-time observation is published after an empty watchdog read but before termination with 2.                                                        | `LaterPublicationRepairsSample`                                               |
| WatchdogBeforeWriteWitness, VisibleFrameBeforeReceiptWitness               | A complete frame can accompany exit 2 when the cutoff precedes host observation.                                                                       | `NoReadableFrameAfterCutoff`, `NoReadableFrameBeforeCutoff`                   |
