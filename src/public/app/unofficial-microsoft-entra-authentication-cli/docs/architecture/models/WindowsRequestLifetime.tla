----------------------- MODULE WindowsRequestLifetime -----------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

CONSTANT Fault
VARIABLES mode, request
Vars == <<mode, request>>

Init ==
    /\ mode \in {"silentOnly", "interactiveIfNeeded", "forceInteractive"}
    /\ request = [phase |-> "discover", interactive |-> FALSE, ownedUi |-> FALSE,
                  brokerWindow |-> FALSE, outcome |-> "none", valid |-> FALSE,
                  aborted |-> FALSE, committed |-> FALSE, observed |-> FALSE,
                  status |-> "running"]

Advance(phase) == [request EXCEPT !.phase = phase]
Select(result) == [Advance("selected") EXCEPT !.outcome = result]

Discover(count) ==
    /\ request.phase = "discover"
    /\ count \in {0, 1, 2}
    /\ request' =
        CASE count = 2 -> Select("ambiguous")
          [] mode = "forceInteractive" -> Advance("eligible")
          [] count = 1 -> Advance("silent")
          [] OTHER -> Advance("eligible")

ProviderNeedsInteraction ==
    /\ request.phase = "silent"
    /\ request' = Advance("eligible")

HandleInteraction ==
    /\ request.phase = "eligible"
    /\ request' =
        IF mode = "silentOnly" /\ Fault # "silentPrompt"
        THEN Select("interactionRequired")
        ELSE [Advance("interactive") EXCEPT !.interactive = TRUE, !.ownedUi = TRUE]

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

CloseOwnedUi ==
    /\ request.ownedUi
    /\ request.phase \in {"validated", "selected", "writing", "written"}
    /\ request' = [request EXCEPT !.ownedUi = FALSE]

BeginWrite ==
    /\ request.phase \in {"validated", "selected"}
    /\ request' =
        IF request.phase = "validated"
        THEN [Advance("writing") EXCEPT !.outcome = "success", !.committed = TRUE]
        ELSE [Advance("writing") EXCEPT !.committed = TRUE]

ObserveWrite ==
    /\ request.phase = "writing"
    /\ request' = [Advance("written") EXCEPT !.observed = TRUE]

Terminate ==
    /\ request.phase \in {"selected", "writing", "written"}
    /\ request' =
        [Advance("exited") EXCEPT !.ownedUi = FALSE,
         !.status = IF request.observed /\ Fault # "rewriteExit"
                    THEN IF request.outcome = "success" THEN "0" ELSE "1"
                    ELSE "2"]

Done == request.phase = "exited" /\ UNCHANGED request

Next ==
    /\ UNCHANGED mode
    /\ \/ \E count \in {0, 1, 2} : Discover(count)
       \/ ProviderNeedsInteraction
       \/ HandleInteraction
       \/ BrokerPresentsWindow \/ BrokerClosesWindow
       \/ \E result \in {"valid", "mismatch", "denied"} : ProviderCompletes(result)
       \/ \E cause \in {"cancelled", "timeout"} : Abort(cause)
       \/ AcceptLateCandidate \/ CloseOwnedUi \/ BeginWrite \/ ObserveWrite \/ Terminate \/ Done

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
ExitedWithoutOwnedUi == request.phase = "exited" => ~request.ownedUi
CancelledBrokerWindowCloses ==
    (request.phase = "exited" /\ request.outcome = "cancelled") => ~request.brokerWindow
=============================================================================
