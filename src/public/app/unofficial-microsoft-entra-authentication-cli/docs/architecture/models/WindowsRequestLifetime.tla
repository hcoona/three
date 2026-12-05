----------------------- MODULE WindowsRequestLifetime -----------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

CONSTANT Fault
VARIABLES mode, worker, selected, ready, ui, broker, writeStage, exit

Vars == <<mode, worker, selected, ready, ui, broker, writeStage, exit>>
Aborts == {"cancelled", "timeout"}
Failures == Aborts \cup {"ambiguous", "interactionRequired", "denied", "invalidCandidate", "internalFailure", "mechanismUnavailable"}
CandidateChecks == {"success", "invalidCandidate"}
WorkerOutcomes == CandidateChecks \cup {"denied", "discoveryFailure", "ambiguous", "interactionRequired",
                                      "mechanismUnavailable", "cancelled"}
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
WorkerStep ==
    \/ selected = "none" /\ worker = "discover"
       /\ \E next \in {"discoveryFailure", "ambiguous", "eligible",
                       IF mode = "forceInteractive" THEN "eligible" ELSE "silent"} : Move(next)
    \/ selected = "none" /\ worker = "silent" /\ Move("eligible")
    \/ selected = "none"
       /\ (worker = "eligible" \/ (Fault = "fallbackAfterDiscoveryFailure" /\ worker = "discoveryFailure"))
       /\ IF mode = "silentOnly" /\ Fault # "silentPrompt" THEN Move("interactionRequired")
          ELSE /\ ui' = "open" /\ worker' = "opening"
               /\ UNCHANGED <<selected, ready, broker, writeStage, exit>>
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
    /\ (ui \notin {"open", "closing"} \/ Fault = "skipUiCloseRequest")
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
       \/ ready \cap {"cancelled", "localCancel"} # {} /\ (selected \in {"none", "success"} \/ Fault = "replaceFailure")
          /\ Decision("cancelled")
       \/ "timeout" \in ready /\ selected = "none" /\ Decision("timeout")
       \/ Fault = "acceptLate" /\ worker = "success" /\ selected \in Aborts /\ Decision("success")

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
Observe ==
    /\ writeStage = "writing" /\ writeStage' = "observed"
    /\ UNCHANGED <<worker, selected, ready, ui, broker, exit>>
Terminate ==
    /\ (selected # "none" \/ ui \in {"closing", "requested", "closeFailed", "destroyed", "drained"} \/ ready # {})
    /\ exit' = IF writeStage # "observed" \/ Fault = "rewriteExit" THEN "2"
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

TypeOK ==
    /\ selected \in {"none", "success"} \cup Failures /\ ready \subseteq (Aborts \cup LocalSignals)
    /\ worker \in {"discover", "discoveryFailure", "silent", "eligible", "interactive",
                  "opening", "rawReturn", "pastTokenCheck", "discarded"} \cup WorkerOutcomes \cup Failures
    /\ ui \in {"absent", "open", "closing", "requested", "closeFailed", "destroyed", "drained"}
    /\ mode \in Abstract!Modes /\ writeStage \in {"idle", "writing", "observed"}
    /\ broker \in BOOLEAN /\ exit \in {"running", "0", "1", "2"}
SelectedFailureIsStable == [][(selected \in Failures) => selected' = selected]_Vars
AbortIsTerminal == [][(selected \in Aborts) => selected' = selected]_Vars
DiscoveryFailurePreventsInteraction == [][(worker = "discoveryFailure") => ~Interactive']_Vars
CloseRequestedBeforeInteractiveSuccess ==
    writeStage # "idle" /\ selected = "success" /\ Interactive => ui \in {"requested", "destroyed", "drained"}
\* Compare actual lifetime actions with independently stated source obligations.
ReadyBeforePublish ==
    [][(Publish /\ "cancelled" \in ready) => selected' = "cancelled"]_Vars
ExpiredBeforePublish ==
    [][(Publish /\ ready = {"timeout"}) => selected' = "timeout"]_Vars
ReadyBeforeHostFault ==
    [][(HostFault /\ "cancelled" \in ready) => selected' = "cancelled"]_Vars
ExpiredBeforeHostFault ==
    [][(HostFault /\ selected = "none" /\ ready = {"timeout"}) => selected' = "timeout"]_Vars
CommitHonorsCaller ==
    [][(Commit /\ selected = "success" /\ "cancelled" \in ready) => selected' = "cancelled"]_Vars
CommitSamplesOwnedHost ==
    [][(Commit /\ selected = "success" /\ ready = {"localFault"}) => selected' = "internalFailure"]_Vars
CommitSamplesOwnedCancel ==
    [][(Commit /\ selected = "success" /\ "localCancel" \in ready) => selected' = "cancelled"]_Vars
\* Restrict the witness to a fault already present before the raw provider return.
FaultBeforeReturn == ("localFault" \notin ready /\ "localFault" \in ready') => worker = "interactive"
NoCommitWithPendingLocalFault ==
    [][(selected = "success" /\ ready = {"localFault"} /\ writeStage = "idle")
       => writeStage' # "writing"]_Vars
CreationCannotFail == ~(worker = "mechanismUnavailable" /\ exit = "1" /\ selected = worker)
CreationCannotBeCancelled == ~(worker = "opening" /\ ready = {"localCancel"} /\ selected = "cancelled" /\ exit = "1")
CancelledBrokerWindowCloses == exit # "running" /\ selected = "cancelled" => ~broker
ValidatedCleanupCannotEndInTransportFailure ==
    ~(worker = "success" /\ ui = "closing" /\ ready = {} /\ selected = "none" /\ exit = "2")
PendingClosePreventsAbortDelivery ==
    ~(selected \in Aborts /\ ui = "open" /\ writeStage = "observed" /\ exit = "1")
ObservedAbortPreventsCloseRequest ==
    [][(selected \in Aborts /\ writeStage = "observed" /\ ui = "open") => ui' # "closing"]_Vars
PendingOwnedDrainPreventsSuccessfulExit ==
    [][(writeStage = "observed" /\ ui = "destroyed" /\ selected = "success") => exit' # "0"]_Vars
ProvisionalDenial == worker = "denied" /\ ui = "closing" /\ selected = "none" /\ ready \cap LocalSignals = {}
HostFaultPreventsRawReturn ==
    [][(worker = "interactive" /\ selected = "internalFailure" /\ writeStage = "observed")
       => worker' # "rawReturn"]_Vars
HostFaultPreventsWorkerCompletion ==
    [][(worker = "pastTokenCheck" /\ selected = "internalFailure" /\ writeStage = "observed")
       => worker' # "success"]_Vars
CancelWitness == [][(ProvisionalDenial) => selected' # "cancelled"]_Vars
DeadlineWitness == [][(ProvisionalDenial) => selected' # "timeout"]_Vars
=============================================================================
