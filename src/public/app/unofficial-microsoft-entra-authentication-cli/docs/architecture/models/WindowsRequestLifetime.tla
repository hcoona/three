----------------------- MODULE WindowsRequestLifetime -----------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

CONSTANT Fault
VARIABLES mode, request
Vars == <<mode, request>>

Init ==
    /\ mode \in {"silentOnly", "interactiveIfNeeded", "forceInteractive"}
    /\ request = [phase |-> "discover", interactive |-> FALSE, ownedUi |-> FALSE,
                  uiCleanup |-> "notNeeded", brokerWindow |-> FALSE,
                  discoveryFailed |-> FALSE, outcome |-> "none", valid |-> FALSE,
                  aborted |-> FALSE, committed |-> FALSE, observed |-> FALSE,
                  status |-> "running"]

Advance(phase) == [request EXCEPT !.phase = phase]
Select(result) == [Advance("selected") EXCEPT !.outcome = result]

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
        ELSE [Advance("interactive") EXCEPT !.interactive = TRUE, !.ownedUi = TRUE,
                                            !.uiCleanup = "pending"]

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
        CASE result = "valid" -> [Advance("validated") EXCEPT !.valid = TRUE]
          [] result = "mismatch" -> Select("invalidCandidate")
          [] OTHER -> Select("denied")

Abort(cause) ==
    /\ \/ request.phase \in {"discover", "eligible", "silent", "interactive", "validated"}
       \/ Fault = "replaceFailure" /\ request.phase = "selected"
    /\ cause \in {"cancelled", "timeout"}
    /\ request' = [Select(cause) EXCEPT !.valid = FALSE, !.aborted = TRUE]

AcceptLateCandidate ==
    /\ Fault = "acceptLate"
    /\ request.phase = "selected"
    /\ request.aborted
    /\ request' = [Advance("validated") EXCEPT !.valid = TRUE]

CloseOwnedUi(result) ==
    /\ request.uiCleanup = "pending"
    /\ request.phase \in {"validated", "selected"}
    /\ result \in {"closed", "failed"}
    /\ LET completion == IF result = "failed" /\ request.phase = "validated"
                         THEN [Select("internalFailure") EXCEPT !.valid = FALSE]
                         ELSE request
       IN request' = [completion EXCEPT !.ownedUi = (result = "failed"),
                                         !.uiCleanup = result]

BeginWrite ==
    /\ request.phase \in {"validated", "selected"}
    /\ \/ request.uiCleanup # "pending"
       \/ Fault = "skipUiCleanup" /\ request.phase = "validated"
    /\ request' =
        IF request.phase = "validated"
        THEN [Advance("writing") EXCEPT !.outcome = "success", !.committed = TRUE]
        ELSE [Advance("writing") EXCEPT !.committed = TRUE]

ObserveWrite ==
    /\ request.phase = "writing"
    /\ request' = [Advance("written") EXCEPT !.observed = TRUE]

Terminate ==
    /\ \/ request.phase \in {"selected", "writing", "written"}
       \/ request.phase = "validated" /\ request.uiCleanup = "pending"
    /\ request' =
        [Advance("exited") EXCEPT !.ownedUi = FALSE,
         !.status = IF request.observed /\ Fault # "rewriteExit"
                    THEN IF request.outcome = "success" THEN "0" ELSE "1"
                    ELSE "2"]

Done == request.phase = "exited" /\ UNCHANGED request

Next ==
    /\ UNCHANGED mode
    /\ \/ \E count \in {0, 1, 2} : Discover(count)
       \/ DiscoveryNeedsInteraction
       \/ ProviderNeedsInteraction
       \/ HandleInteraction
       \/ BrokerPresentsWindow \/ BrokerClosesWindow
       \/ \E result \in {"valid", "mismatch", "denied"} : ProviderCompletes(result)
       \/ \E cause \in {"cancelled", "timeout"} : Abort(cause)
       \/ \E result \in {"closed", "failed"} : CloseOwnedUi(result)
       \/ AcceptLateCandidate \/ BeginWrite \/ ObserveWrite \/ Terminate \/ Done

Spec == Init /\ [][Next]_Vars

Commitment == IF request.committed THEN request.outcome ELSE "none"

Abstract == INSTANCE EntraProcessContract WITH
    mode <- mode,
    interaction <- request.interactive,
    commitment <- Commitment,
    observation <- IF request.observed THEN request.outcome ELSE "none",
    exit <- request.status

RefinesProcessContract == Abstract!Spec
SelectedFailureIsStable ==
    [][request.phase = "selected" => request'.outcome = request.outcome]_Vars
SuccessIsValidated == request.outcome = "success" => request.valid
AbortedCannotSucceed == request.aborted => request.outcome # "success"
DiscoveryFailureIsTerminal ==
    request.discoveryFailed =>
        /\ request.phase \in {"selected", "writing", "written", "exited"}
        /\ request.outcome = "interactionRequired"
DiscoveryFailurePreventsInteraction == request.discoveryFailed => ~request.interactive
InteractiveSuccessRequiresClosedUi ==
    (request.interactive /\ request.outcome = "success") => request.uiCleanup = "closed"
ExitedWithoutOwnedUi == request.phase = "exited" => ~request.ownedUi
CancelledBrokerWindowCloses ==
    (request.phase = "exited" /\ request.outcome = "cancelled") => ~request.brokerWindow
ValidatedCleanupCannotEndInTransportFailure ==
    ~(request.phase = "exited" /\ request.valid /\ request.uiCleanup = "pending"
      /\ ~request.committed /\ request.status = "2")
=============================================================================
