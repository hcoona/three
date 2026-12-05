----------------------- MODULE WindowsRequestLifetime -----------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

VARIABLES mode, worker, selected, ready, ui, broker, writeStage, exit, called, expired

LifetimeVars == <<mode, worker, selected, ready, ui, broker, writeStage, exit>>
Vars == <<LifetimeVars, called, expired>>
Aborts == {"cancelled", "timeout"}
ProviderFailures == {"interactionRequired", "ambiguous", "invalidCandidate", "cancelled",
                     "denied", "mechanismUnavailable", "temporarilyUnavailable"}
ProviderReports == ProviderFailures \cup {"internalFailure", "invalidRequest", "timeout", "unknown", "unexpected"}
Classify(report) == IF report \in ProviderFailures THEN report ELSE "internalFailure"
Failures == ProviderFailures \cup {"internalFailure", "timeout"}
CandidateChecks == {"success", "invalidCandidate"}
WorkerOutcomes == ProviderFailures \cup {"success", "internalFailure"}
Wire == [success |-> "success", interactionRequired |-> "interaction_required", ambiguous |-> "account_ambiguous",
         invalidCandidate |-> "identity_validation_failed", cancelled |-> "cancelled", denied |-> "denied",
         mechanismUnavailable |-> "mechanism_unavailable", temporarilyUnavailable |-> "temporarily_unavailable",
         timeout |-> "timeout", internalFailure |-> "internal_failure", invalidRequest |-> "invalid_request"]
\* The continuation owns the call arguments after the last coordinator token
\* check. Later lifetime selection cancels the token; it cannot unschedule an
\* interface call. The Windows implementations check this token at entry.
CallPhase == [callDiscovery |-> "discover", callSilent |-> "silent",
              callHost |-> "opening", callInteractive |-> "interactive"]
MatchCounts == {"zeroMatches", "oneMatch", "manyMatches"}
LocalSignals == {"localCancel", "localFault"}
Interactive == ui # "absent"
Interaction == IF called THEN "dispatched" ELSE IF Interactive THEN "opening" ELSE "none"
Delivery == [stage |-> writeStage, outcome |-> IF writeStage = "idle" THEN "none" ELSE Wire[selected]]
Abstract == INSTANCE EntraProcessContract WITH interaction <- Interaction, delivery <- Delivery
RefinesProcessContract == Abstract!Spec

Init ==
    /\ mode \in Abstract!Modes /\ worker = "start" /\ selected = "none"
    /\ expired = FALSE /\ called = FALSE /\ ready = {} /\ ui = "absent" /\ broker = FALSE /\ writeStage = "idle" /\ exit = "running"

\* The worker records its local observation even if the lifetime has already ended.
Move(next) == worker' = next /\ UNCHANGED <<selected, ready, ui, broker, writeStage, exit>>
Open ==
    /\ ui' = "open" /\ worker' = "opening"
    /\ UNCHANGED <<selected, ready, broker, writeStage, exit>>
ProviderException(report) ==
    /\ worker \in {"discover", "silent", "interactive"}
    /\ Move(IF worker = "silent" /\ report = "interactionRequired"
            THEN "silentInteractionRequired" ELSE Classify(report))
WorkerStep ==
    \/ worker = "start" /\ selected = "none" /\ Move("callDiscovery")
    \/ selected = "none" /\ worker = "discover"
       /\ \E observation \in MatchCounts : Move(observation)
    \/ worker \in MatchCounts
       /\ Move(CASE worker = "manyMatches" -> "ambiguous"
                 [] worker = "oneMatch" /\ mode # "forceInteractive" -> "callSilent"
                 [] OTHER -> "eligible")
    \/ selected = "none" /\ worker = "silentInteractionRequired" /\ Move("eligible")
    \/ selected = "none" /\ worker = "eligible"
       /\ IF mode = "silentOnly" THEN Move("interactionRequired") ELSE Move("callHost")
    \/ worker = "opening" /\ selected = "none"
       /\ IF "localCancel" \in ready THEN Move("cancelled") ELSE Move("mechanismUnavailable")
    \/ worker = "opening" /\ ui = "open" /\ selected = "none" /\ Move("readyToPublish")
    \/ worker = "readyToPublish" /\ Move("parentReady")
    \/ worker = "parentReady" /\ selected = "none" /\ Move("callInteractive")
    \/ worker \in {"silent", "interactive"} /\ Move("rawReturn")
    \/ worker = "rawReturn" /\ IF selected = "none" THEN Move("pastTokenCheck") ELSE Move("discarded")
    \/ worker = "pastTokenCheck" /\ \E outcome \in CandidateChecks : Move(outcome)
    \/ \E report \in ProviderReports : ProviderException(report)
    \/ selected # "none" /\ worker \in {"start", "discover", "opening", "parentReady", "eligible", "silentInteractionRequired"}
       /\ Move("discarded")

Signal(cause) ==
    /\ cause \notin ready /\ ready' = ready \cup {cause}
    /\ UNCHANGED <<worker, selected, ui, broker, writeStage, exit>>

\* ObserveOperationAsync and FailHost check the caller before the original budget.
Arbitrate(proposal) ==
    IF "cancelled" \in ready THEN "cancelled"
    ELSE IF selected = "none" /\ "timeout" \in ready THEN "timeout" ELSE proposal
Decision(value) ==
    /\ selected' = value
    /\ UNCHANGED <<worker, ready, ui, broker, writeStage, exit>>
LocalOutcome == IF ui = "closeFailed" /\ worker = "success" THEN "internalFailure" ELSE worker
Publish ==
    /\ selected = "none" /\ worker \in WorkerOutcomes
    /\ ui \notin {"open", "closing"}
    /\ Decision(Arbitrate(LocalOutcome))
HostFault ==
    /\ writeStage = "idle" /\ selected \in {"none", "success"}
    /\ Decision(IF "localCancel" \in ready THEN "cancelled" ELSE Arbitrate("internalFailure"))
RecordLocal(cause) ==
    /\ worker # "readyToPublish"
    /\ ready \cap LocalSignals = {}
    /\ (ui = "open" \/ (cause = "localFault" /\ ui \in {"closing", "requested", "destroyed"}))
    /\ ready' = ready \cup {cause} /\ ui' = IF ui = "open" THEN "closing" ELSE ui
    /\ UNCHANGED <<worker, selected, broker, writeStage, exit>>

LifetimeStep ==
    /\ writeStage = "idle"
    /\ \/ Publish
       \/ HostFault
       \/ ready \cap {"cancelled", "localCancel"} # {} /\ selected \in {"none", "success"}
          /\ Decision("cancelled")
       \/ "timeout" \in ready /\ selected = "none" /\ Decision("timeout")

HostStep ==
    /\ worker # "readyToPublish"
    /\ UNCHANGED <<worker, ready, broker, writeStage, exit>>
    /\ \/ ui = "open" /\ (worker \in WorkerOutcomes \/ selected # "none")
          /\ ui' = "closing" /\ UNCHANGED selected
       \/ ui = "closing" /\ ui' \in {"requested", "closeFailed"} /\ UNCHANGED selected
       \/ ui = "requested" /\ ui' = "destroyed" /\ UNCHANGED selected
       \/ ui = "destroyed" /\ ui' = "drained" /\ UNCHANGED selected

Commit ==
    /\ worker # "readyToPublish"
    /\ writeStage = "idle" /\ selected # "none" /\ writeStage' = "writing"
    /\ selected' = IF selected # "success" THEN selected
                   ELSE IF ready \cap {"cancelled", "localCancel"} # {} THEN "cancelled"
                   ELSE IF "localFault" \in ready THEN "internalFailure" ELSE "success"
    /\ UNCHANGED <<worker, ready, ui, broker, exit>>
\* Required stdout handoff at this level. WindowsOutputHandoff checks its realization.
ConfirmWrite ==
    /\ ~expired /\ writeStage = "writing" /\ writeStage' = "confirmed"
    /\ UNCHANGED <<worker, selected, ready, ui, broker, exit>>
Terminate ==
    /\ (selected # "none" \/ ui \in {"closing", "requested", "closeFailed", "destroyed", "drained"} \/ ready # {})
    /\ exit' = IF writeStage # "confirmed" THEN "2"
               ELSE IF selected \in Failures THEN "1" ELSE "0"
    /\ UNCHANGED <<worker, selected, ready, ui, broker, writeStage>>
BrokerStep ==
    /\ (broker \/ (worker = "interactive" /\ exit = "running" /\ selected = "none"))
    /\ broker' = ~broker /\ UNCHANGED <<worker, selected, ready, ui, writeStage, exit>>

Invoke ==
    /\ worker \in DOMAIN CallPhase /\ UNCHANGED mode
    /\ called' = (called \/ worker = "callInteractive")
    /\ IF selected # "none" THEN Move("cancelledEntry")
       ELSE IF worker = "callHost" THEN Open ELSE Move(CallPhase[worker])

LifetimeStepOrExit ==
    /\ UNCHANGED mode
    /\ \/ BrokerStep
       \/ exit # "running" /\ UNCHANGED Vars
       \/ exit = "running"
          /\ (WorkerStep \/ LifetimeStep \/ HostStep \/ Commit \/ ConfirmWrite \/ Terminate
              \/ (\E cause \in Aborts : Signal(cause))
              \/ (\E cause \in LocalSignals : RecordLocal(cause)))

Next ==
    \/ UNCHANGED <<expired, called>> /\ LifetimeStepOrExit
    \/ exit = "running" /\ UNCHANGED expired /\ Invoke
    \/ exit = "running" /\ ~expired /\ expired' = TRUE /\ UNCHANGED <<LifetimeVars, called>>

Spec == Init /\ [][Next]_Vars

=============================================================================
