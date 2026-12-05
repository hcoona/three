----------------------- MODULE WindowsRequestLifetime -----------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

CONSTANT Fault
VARIABLES mode, request
Vars == <<mode, request>>

Init ==
    /\ mode \in {"silentOnly", "interactiveIfNeeded", "forceInteractive"}
    /\ request = [phase |-> "discover", ownedUi |-> FALSE,
                  uiClose |-> "notNeeded", brokerWindow |-> FALSE,
                  discoveryFailed |-> FALSE, outcome |-> "none", aborted |-> FALSE,
                  delivery |-> "idle", status |-> "running"]

Advance(phase) == [request EXCEPT !.phase = phase]
Select(result) == [Advance("selected") EXCEPT !.outcome = result]
HasCandidate == request.phase = "validated"
AcquisitionFinished == request.phase \in {"validated", "selected"}
Interactive == request.uiClose # "notNeeded"

Discover(count) ==
    /\ request.phase = "discover"
    /\ count \in {0, 1, 2}
    /\ request' =
        IF count = 2 THEN Select("ambiguous")
        ELSE IF count = 1 /\ mode # "forceInteractive" THEN Advance("silent")
        ELSE Advance("eligible")

DiscoveryNeedsInteraction ==
    /\ request.phase = "discover"
    /\ LET resolution == IF Fault = "fallbackAfterDiscoveryFailure"
                         THEN Advance("eligible")
                         ELSE Select("interactionRequired")
       IN request' = [resolution EXCEPT !.discoveryFailed = TRUE]

ProviderNeedsInteraction ==
    /\ request.phase = "silent"
    /\ request' = Advance("eligible")

HandleInteraction ==
    /\ request.phase = "eligible"
    /\ request' =
        IF mode = "silentOnly" /\ Fault # "silentPrompt"
        THEN Select("interactionRequired")
        ELSE [Advance("interactive") EXCEPT !.ownedUi = TRUE,
                                            !.uiClose = "pending"]

BrokerPresentsWindow ==
    /\ request.phase = "interactive"
    /\ ~request.brokerWindow
    /\ request' = [request EXCEPT !.brokerWindow = TRUE]

BrokerClosesWindow ==
    /\ request.brokerWindow
    /\ request' = [request EXCEPT !.brokerWindow = FALSE]

ProviderCompletes(result) ==
    /\ request.phase \in {"silent", "interactive"}
    /\ result \in {"valid", "mismatch", "denied"}
    /\ request' =
        CASE result = "valid" -> Advance("validated")
          [] result = "mismatch" -> Select("invalidCandidate")
          [] OTHER -> Select("denied")

Abort(cause) ==
    /\ \/ request.phase \in {"discover", "eligible", "silent", "interactive", "validated"}
       \/ Fault = "replaceFailure" /\ request.phase = "selected"
    /\ cause \in {"cancelled", "timeout"}
    /\ request' = [Select(cause) EXCEPT !.aborted = TRUE]

AcceptLateCandidate ==
    /\ Fault = "acceptLate"
    /\ request.phase = "selected"
    /\ request.aborted
    /\ request' = Advance("validated")

RequestOwnedUiClose(result) ==
    /\ request.uiClose = "pending"
    /\ AcquisitionFinished
    /\ request.delivery = "idle"
    /\ result \in {"requested", "failed"}
    /\ LET completion == IF result = "failed" /\ HasCandidate
                         THEN Select("internalFailure")
                         ELSE request
       IN request' = [completion EXCEPT !.uiClose = result]

CompleteOwnedUi ==
    /\ request.ownedUi
    /\ request.uiClose = "requested"
    /\ AcquisitionFinished
    /\ request' = [request EXCEPT !.ownedUi = FALSE]

ObserveOwnedUiFault ==
    /\ request.uiClose = "requested"
    /\ AcquisitionFinished
    /\ LET completion == IF request.delivery = "idle" /\ HasCandidate
                         THEN Select("internalFailure")
                         ELSE request
       IN request' = [completion EXCEPT !.uiClose = "failed"]

BeginWrite ==
    /\ AcquisitionFinished
    /\ request.delivery = "idle"
    /\ \/ request.uiClose # "pending"
       \/ request.aborted
       \/ Fault = "skipUiCloseRequest" /\ HasCandidate
    /\ request' = [request EXCEPT !.delivery = "writing",
                                  !.outcome = IF HasCandidate THEN "success" ELSE @]

ObserveWrite ==
    /\ request.delivery = "writing"
    /\ request' = [request EXCEPT !.delivery = "observed"]

Terminate ==
    /\ \/ request.delivery # "idle"
       \/ request.phase = "selected"
       \/ HasCandidate /\ request.uiClose = "pending"
    /\ request' =
        [request EXCEPT !.ownedUi = FALSE,
         !.status = IF request.delivery = "observed" /\ Fault # "rewriteExit"
                    THEN IF request.outcome = "success" THEN "0" ELSE "1"
                    ELSE "2"]

Acquire ==
    /\ request.delivery = "idle"
    /\ \/ \E count \in {0, 1, 2} : Discover(count)
       \/ DiscoveryNeedsInteraction
       \/ ProviderNeedsInteraction
       \/ HandleInteraction
       \/ BrokerPresentsWindow
       \/ \E result \in {"valid", "mismatch", "denied"} : ProviderCompletes(result)
       \/ \E cause \in {"cancelled", "timeout"} : Abort(cause)
       \/ AcceptLateCandidate

Next ==
    /\ UNCHANGED mode
    /\ \/ BrokerClosesWindow
       \/ request.status # "running" /\ UNCHANGED request
       \/ /\ request.status = "running"
          /\ \/ Acquire
             \/ \E result \in {"requested", "failed"} : RequestOwnedUiClose(result)
             \/ CompleteOwnedUi \/ ObserveOwnedUiFault
             \/ BeginWrite \/ ObserveWrite \/ Terminate

Spec == Init /\ [][Next]_Vars

Commitment == IF request.delivery = "idle" THEN "none" ELSE request.outcome

Abstract == INSTANCE EntraProcessContract WITH
    mode <- mode,
    interaction <- Interactive,
    commitment <- Commitment,
    observation <- IF request.delivery = "observed" THEN request.outcome ELSE "none",
    exit <- request.status

RefinesProcessContract == Abstract!Spec
SelectedFailureIsStable ==
    [][(request.phase = "selected" /\ request.delivery = "idle"
        /\ request.status = "running") => request'.outcome = request.outcome]_Vars
SuccessIsValidated == request.outcome = "success" => HasCandidate
AbortedCannotSucceed == request.aborted => request.outcome # "success"
DiscoveryFailureIsTerminal ==
    request.discoveryFailed =>
        /\ request.phase = "selected"
        /\ request.outcome = "interactionRequired"
DiscoveryFailurePreventsInteraction == request.discoveryFailed => ~Interactive
CloseRequestedBeforeInteractiveSuccess ==
    [][(request.delivery = "idle" /\ request'.delivery = "writing" /\ Interactive'
        /\ request'.outcome = "success") => request.uiClose = "requested"]_Vars
ExitedWithoutOwnedUi == request.status # "running" => ~request.ownedUi
CancelledBrokerWindowCloses ==
    (request.status # "running" /\ request.outcome = "cancelled") => ~request.brokerWindow
ValidatedCleanupCannotEndInTransportFailure ==
    ~(HasCandidate /\ request.uiClose = "pending"
      /\ request.delivery = "idle" /\ request.status = "2")
PendingClosePreventsAbortDelivery ==
    ~(request.aborted /\ request.uiClose = "pending"
      /\ request.delivery = "observed" /\ request.status = "1")
PendingOwnedDrainPreventsSuccessfulExit ==
    [][(request.delivery = "observed" /\ request.ownedUi /\ request.outcome = "success"
        /\ request'.status # "running") => request'.status # "0"]_Vars
=============================================================================
