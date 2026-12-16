# Windows request lifetime models

[EntraProcessContract](EntraProcessContract.tla) models one authentication
invocation. `StartInteraction` records the start of owned UI opening.
`DispatchInteractive` separately records entry into the provider's interactive
method. The first step can occur without the second. Silent-only requests
permit neither step, and forced-interactive success requires dispatch.
[V2-REQ-014](../../product/requirements/strategy-interaction-and-host.md#v2-req-014-explicit-per-request-interaction-permission)

`Commit(outcome)` fixes the result for delivery and changes the abstract stage
to `writing`. In the process, commitment precedes native stdout I/O. Bytes may
reach the caller later, in whole or in part. `Confirm` records the exit
controller's acceptance of the full-write report after checking the monotonic
budget strictly before cutoff. Reaching cutoff independently sets `expired`.
`Exit` records 0 for confirmed success, 1 for a confirmed typed failure, or 2
for unconfirmed delivery.
[Result requirements](../../product/requirements/result-and-process-protocol.md)

[WindowsRequestLifetime](WindowsRequestLifetime.tla) projects these transitions
from the request lifetime. Worker classification, host readiness and the
lifetime's provisional selection remain private. The projected delivery first
contains the result at commitment. Neither the public nor the lifetime model
tracks the number of bytes visible to the reader. The separate output model below examines
the writer and watchdog handoff that the lifetime specification assumes.
[Refinement mappings in Lamport, sections 8–10](https://lamport.azurewebsites.net/tla/proving-safety.pdf#page=38).

| Source boundary                                                                      | Concrete action and abstraction                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| ------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [RequestCoordinator](../../../Hcoona.EntraAuthUnofficial.Core/RequestCoordinator.cs) | The worker records zero, one or many matching accounts before applying strategy. Many always yields ambiguity. One starts silent acquisition except in forced-interactive mode. Zero goes directly to eligibility, which refuses silent-only requests. Discovery failure ends the strategy. A silent interaction requirement can advance to interaction eligibility. The model starts at admitted requests. Opening owned UI authorizes no token. A successful nonzero parent readiness result permits the coordinator to check its token and invoke the interactive provider. Creation can fail or be cancelled before dispatch. |
| Provider return and validation                                                       | A raw return reaches the post-await token check. Selection has cancelled the worker token, so a return arriving afterward is discarded. A worker already past the check can finish classifying its local candidate. Validation aggregates the account, tenant, operation, scope, type and lifetime checks. Provider exceptions are classified independently of candidate validation.                                                                                                                                                                                                                                              |
| [RequestLifetime](../../../Hcoona.EntraAuthUnofficial.Core/RequestLifetime.cs)       | Selection cancels the worker token. Publishing the worker result and handling a host fault consult ready caller cancellation first and an expired entry budget second for pending work. The timer callback can itself win the lock and select timeout. A selected failure is stable. A selected success can still yield to caller cancellation or a host fault before commitment. Deadline expiry alone cannot replace a selected success.                                                                                                                                                                                        |
| [OwnedRequestHost](../../../Hcoona.EntraAuthUnofficial.Windows/OwnedRequestHost.cs)  | Open, close initiation (which arms the shutdown bound), close request completion, native destruction and thread drain are distinct. Failure to request closure suppresses provisional success. An already selected outcome can trigger closure while the worker is still pending. External broker UI can survive process exit.                                                                                                                                                                                                                                                                                                    |
| [WindowsProcess](../../../Hcoona.EntraAuthUnofficial.Windows/WindowsProcess.cs)      | Commitment samples the owned host under its lock, including local user cancellation or a fault whose callback has not yet forwarded it. It also rechecks caller cancellation. Watchdog expiry can terminate a stalled operation after a bound is armed, including while close initiation is blocked. Process exit ends local work at its last observed phase. Only the external broker can change afterward.                                                                                                                                                                                                                      |

The public outcome names match the [Protocol 1 result schema](../../../contracts/v1/result.schema.json)
and the [core serializer](../../../Hcoona.EntraAuthUnofficial.Core/ResultProjection.cs).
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
be committed, written and confirmed before the worker enters the interface with that
cancelled token. The model's `Invoke` step records this late entry.
[LocalWindowsProvider.PrepareOperation](../../../Hcoona.EntraAuthUnofficial.Windows/LocalWindowsProvider.cs)
checks cancellation first for discovery, silent acquisition and interactive
acquisition. If it delegates the call, the
[MSAL provider](../../../Hcoona.EntraAuthUnofficial.Windows/MsalAuthenticationProvider.cs)
checks the token again. The host checks it before starting owned work. Thus a raw interface call does not itself start broker
UI, publish another result, or change the chosen exit status. Process exit ends
worker execution.

For owned UI, the hidden-parent thread can already be in native creation when
the lifetime ends. The model hides native allocation and checks the final host
readiness gate separately from publication under the host lock. A successful
task result retains its HWND even if local window cancellation is queued before
the coordinator resumes. The next coordinator token check determines whether
an interactive call is prepared. The [owned host scenarios](../../../../../../../tests/public/app/unofficial-microsoft-entra-authentication-cli/Hcoona.EntraAuthUnofficial.Windows.Scenarios/OwnedHostScenarios.cs)
exercise caller cancellation during pending creation. The [owned process fixture](../../../../../../../tests/public/app/unofficial-microsoft-entra-authentication-cli/Hcoona.EntraAuthUnofficial.Windows.Scenarios/OwnedProcessChild.cs)
also injects a synchronous close on the creating thread before readiness.
Ordinary native message pumping starts after readiness publication. Visibility
and timing of an external WAM window are outside these interface-call checks.

The existing [lifetime scenarios](../../../../../../../tests/public/app/unofficial-microsoft-entra-authentication-cli/Hcoona.EntraAuthUnofficial.Scenarios/RequestLifetimeScenarios.cs)
exercise delayed timer dispatch, pending dependencies, precommit cancellation
and host failure. The [owned-process scenarios](../../../../../../../tests/public/app/unofficial-microsoft-entra-authentication-cli/Hcoona.EntraAuthUnofficial.Windows.Scenarios/OwnedProcessScenarios.cs)
exercise close initiation, faults around commitment and actual thread drain.
The model represents event order without elapsed durations, serialized bytes,
platform scheduling or a fairness assumption. These checks establish finite
safety and reachability. The raw-return and post-check witnesses inject a core host fault through
`RequestLifetime.FailHost`. The local-fault-at-commit witness uses the owned
host observation sampled by the Windows process. Source correspondence and real-host behavior require
separate evidence.

## Windows stdout handoff

[WindowsOutputHandoff](WindowsOutputHandoff.tla) refines the public process
contract for one committed success or one representative typed failure. The
writer can transfer a prefix, make a complete frame visible, observe the native
return and post its typed report only after the entire stdout operation succeeds.
A failed operation may leave zero bytes, a prefix, or a complete frame. For
example, a final file-position update can fail after an asynchronous disk transfer.
The failed sample abstracts worker completion with exit 2. It carries no typed
report. A zero-progress retry stutters at the current transfer extent.
The exit controller can read the report and sample the monotonic budget in
separate steps. Its budget sample decides whether a complete report is
confirmed. The cutoff transition represents equality with the earliest effective
process bound; time thereafter stays expired. A poll with an empty report and
budget remaining leaves the decision open.

The projection maps the actual controller confirmation to the public confirmation
and maps the concrete cutoff to the public expiry. Native transfer, posting,
polling and authentication commitment alone cannot confirm delivery. Under
the [Windows design](../../designs/windows-ado-authentication.md#result-diagnostics-and-compatibility),
an early complete report may lose if the controller reads it or samples time
too late. Once confirmed, later cutoff and drain cannot change the typed exit.
With the controller scheduled after cutoff, at most three controller steps
remain: read a report, check the budget, and finish. The safety model checks
this bound on controller work without making a wall-clock scheduling guarantee.

The [earlier source model](https://github.com/hcoona/three/blob/9ee2bb4b1172dce2ee93679dd35020072804ef05/src/public/app/unofficial-microsoft-entra-authentication-cli/docs/architecture/models/WindowsOutputHandoff.tla)
records how independently reading a published status could lose a successful
write observation or accept a late publication. The current design assigns
the delivery decision to one controller. The model checks that design; native
process scenarios establish correspondence with the implementation.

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
| LateInteractiveEntryWitness, LateEntryRewritesResultCounterexample             | A prepared interactive provider call can enter after a failure has been confirmed. Replacing that failure on late entry violates public refinement.                                  | `NoInteractiveEntryAfterDelivery`, `RefinesProcessContract`                     |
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
| ForcedDispatchSuccessWitness                                                   | Forced mode can dispatch the provider, deliver validated success and exit 0.                                                                                                         | `NoForcedDispatchSuccess`                                                       |
| OpeningWithoutDispatchCounterexample                                           | A forced-interactive success produced after opening the UI without dispatching the provider violates public refinement.                                                              | `RefinesProcessContract`                                                        |
| CallerCancellationDuringOpeningWitness, DispatchDuringLocalCancellationWitness | Propagated caller cancellation can end a pending open without dispatch. After readiness, a local window cancellation can precede provider dispatch while forwarding remains pending. | `NoCallerCancellationDuringOpening`, `NoDispatchDuringLocalCancellation`        |

### WindowsOutputChecks

```sh
model=src/public/app/unofficial-microsoft-entra-authentication-cli/docs/architecture/models
mise run tla:tlc -- -workers 1 -config "$model/WindowsOutputHandoff.cfg" "$model/WindowsOutputChecks.tla"
```

| Configurations                                                             | Expected TLC result                                                                                               | Expected violated property (in configuration order)                           |
| -------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| WindowsOutputHandoff                                                       | Pass. Public refinement, timely confirmation, stable exit, failed-write safety and bounded controller steps hold. | None                                                                          |
| TimelySuccessWitness, TimelyTypedFailureWitness                            | A confirmed success retains exit 0 after cutoff. A confirmed failure exits 1 before cutoff.                       | `NoTimelySuccess`, `NoTimelyFailure`                                          |
| EarlyReportMissesCutoffWitness, ReportAfterCutoffWitness                   | A complete report posted before or after cutoff yields exit 2 if the controller misses its confirmation window.   | `NoEarlyReportLoses`, `NoLateReportLoses`                                     |
| SampleAcrossCutoffWitness                                                  | The controller can read a complete report before cutoff and still reach cutoff before checking the budget.        | `NoSampleStraddlesCutoff`                                                     |
| LateConfirmationCounterexample, LostConfirmationCounterexample             | Confirming after cutoff or losing a confirmed status violates public refinement.                                  | `RefinesProcessContract`                                                      |
| EmptyFailedWriteWitness, PartialFailedWriteWitness, FullFailedWriteWitness | A failed stdout operation can leave zero bytes, a prefix, or a complete frame and exit 2 before cutoff.           | `NoEmptyTransportExit`, `NoPartialTransportExit`, `NoFullFailedTransportExit` |
| PromoteFailedWriteCounterexample                                           | Inferring a successful return from a complete frame after the write failed violates failed-write safety.          | `FailedWriteCannotDeliver`                                                    |
