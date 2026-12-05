----------------------- MODULE WindowsRequestLifetime -----------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

VARIABLES mode, worker, selected, ready, ui, broker, writeStage, exit

Vars == <<mode, worker, selected, ready, ui, broker, writeStage, exit>>
Aborts == {"cancelled", "timeout"}
Failures == Aborts \cup {"ambiguous", "interactionRequired", "denied", "invalidCandidate", "internalFailure", "mechanismUnavailable"}
CandidateChecks == {"success", "invalidCandidate"}
WorkerOutcomes == CandidateChecks \cup {"denied", "discoveryFailure", "ambiguous", "interactionRequired",
                                      "mechanismUnavailable", "cancelled"}
MatchCounts == {"zeroMatches", "oneMatch", "manyMatches"}
LocalSignals == {"localCancel", "localFault"}
Interactive == ui # "absent"
Delivery == [stage |-> writeStage, outcome |-> IF writeStage = "idle" THEN "none" ELSE selected]
Abstract == INSTANCE EntraProcessContract WITH interaction <- Interactive, delivery <- Delivery
RefinesProcessContract == Abstract!Spec

Init ==
    /\ mode \in Abstract!Modes /\ worker = "discover" /\ selected = "none"
    /\ ready = {} /\ ui = "absent" /\ broker = FALSE /\ writeStage = "idle" /\ exit = "running"

\* The worker records its local observation even if the lifetime has already ended.
Move(next) == worker' = next /\ UNCHANGED <<selected, ready, ui, broker, writeStage, exit>>
Open ==
    /\ ui' = "open" /\ worker' = "opening"
    /\ UNCHANGED <<selected, ready, broker, writeStage, exit>>
WorkerStep ==
    \/ selected = "none" /\ worker = "discover"
       /\ \E observation \in MatchCounts \cup {"discoveryFailure"} : Move(observation)
    \/ selected = "none" /\ worker \in MatchCounts
       /\ Move(CASE worker = "manyMatches" -> "ambiguous"
                 [] worker = "oneMatch" /\ mode # "forceInteractive" -> "silent"
                 [] OTHER -> "eligible")
    \/ selected = "none" /\ worker = "silent" /\ Move("silentInteractionRequired")
    \/ selected = "none" /\ worker = "silentInteractionRequired" /\ Move("eligible")
    \/ selected = "none" /\ worker = "eligible"
       /\ IF mode = "silentOnly" THEN Move("interactionRequired") ELSE Open
    \/ worker = "opening" /\ selected = "none"
       /\ IF "localCancel" \in ready THEN Move("cancelled")
          ELSE \E next \in {"interactive", "mechanismUnavailable"} : Move(next)
    \/ worker \in {"silent", "interactive"} /\ Move("rawReturn")
    \/ worker = "rawReturn" /\ IF selected = "none" THEN Move("pastTokenCheck") ELSE Move("discarded")
    \/ worker = "pastTokenCheck" /\ \E outcome \in CandidateChecks : Move(outcome)
    \/ worker \in {"silent", "interactive"} /\ Move("denied")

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
LocalOutcome == IF worker = "discoveryFailure" THEN "interactionRequired"
                ELSE IF ui = "closeFailed" /\ worker = "success" THEN "internalFailure" ELSE worker
Publish ==
    /\ selected = "none" /\ worker \in WorkerOutcomes
    /\ ui \notin {"open", "closing"}
    /\ Decision(Arbitrate(LocalOutcome))
HostFault ==
    /\ writeStage = "idle" /\ selected \in {"none", "success"}
    /\ Decision(IF "localCancel" \in ready THEN "cancelled" ELSE Arbitrate("internalFailure"))
RecordLocal(cause) ==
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
    /\ UNCHANGED <<worker, ready, broker, writeStage, exit>>
    /\ \/ ui = "open" /\ (worker \in WorkerOutcomes \/ selected # "none")
          /\ ui' = "closing" /\ UNCHANGED selected
       \/ ui = "closing" /\ ui' \in {"requested", "closeFailed"} /\ UNCHANGED selected
       \/ ui = "requested" /\ ui' = "destroyed" /\ UNCHANGED selected
       \/ ui = "destroyed" /\ ui' = "drained" /\ UNCHANGED selected

Commit ==
    /\ writeStage = "idle" /\ selected # "none" /\ writeStage' = "writing"
    /\ selected' = IF selected # "success" THEN selected
                   ELSE IF ready \cap {"cancelled", "localCancel"} # {} THEN "cancelled"
                   ELSE IF "localFault" \in ready THEN "internalFailure" ELSE "success"
    /\ UNCHANGED <<worker, ready, ui, broker, exit>>
\* Required stdout handoff at this level. WindowsOutputHandoff checks its realization.
Observe ==
    /\ writeStage = "writing" /\ writeStage' = "observed"
    /\ UNCHANGED <<worker, selected, ready, ui, broker, exit>>
Terminate ==
    /\ (selected # "none" \/ ui \in {"closing", "requested", "closeFailed", "destroyed", "drained"} \/ ready # {})
    /\ exit' = IF writeStage # "observed" THEN "2"
               ELSE IF selected \in Failures THEN "1" ELSE "0"
    /\ UNCHANGED <<worker, selected, ready, ui, broker, writeStage>>
BrokerStep ==
    /\ (broker \/ (worker = "interactive" /\ exit = "running" /\ selected = "none"))
    /\ broker' = ~broker /\ UNCHANGED <<worker, selected, ready, ui, writeStage, exit>>

Next ==
    /\ UNCHANGED mode
    /\ \/ BrokerStep
       \/ exit # "running" /\ UNCHANGED Vars
       \/ exit = "running"
          /\ (WorkerStep \/ LifetimeStep \/ HostStep \/ Commit \/ Observe \/ Terminate
              \/ (\E cause \in Aborts : Signal(cause))
              \/ (\E cause \in LocalSignals : RecordLocal(cause)))

Spec == Init /\ [][Next]_Vars

=============================================================================
