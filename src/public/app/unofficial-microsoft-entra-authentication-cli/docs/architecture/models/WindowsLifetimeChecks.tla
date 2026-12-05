------------------------ MODULE WindowsLifetimeChecks ------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS WindowsRequestLifetime

WithMutation(step) == Next \/ (exit = "running" /\ UNCHANGED <<mode, called, expired>> /\ step)
PrematurePrompt == selected = "none" /\ worker = "eligible" /\ Open
DiscoveryFallback == selected = "none" /\ worker = "interactionRequired" /\ ~Interactive /\ mode # "silentOnly" /\ Open
LateApproval == writeStage = "idle" /\ worker = "success" /\ selected \in Aborts /\ Decision("success")
ReplaceFailure ==
    /\ writeStage = "idle" /\ selected \in Failures /\ "cancelled" \in ready /\ Decision("cancelled")
PrematureSuccess ==
    /\ selected = "none" /\ worker = "success" /\ ui \in {"open", "closing"}
    /\ Decision(Arbitrate(LocalOutcome))
RewriteExit ==
    /\ writeStage = "confirmed" /\ exit' = "2"
    /\ UNCHANGED <<worker, selected, ready, ui, broker, writeStage>>

OpeningCountsAsForceNext ==
    WithMutation(mode = "forceInteractive" /\ worker = "opening" /\ selected = "none" /\ Move("success"))
LateEntryRewritesResultNext ==
    \/ Next
    \/ exit = "running" /\ worker = "callInteractive" /\ writeStage = "confirmed" /\ selected \in Failures
       /\ worker' = "cancelledEntry" /\ called' = TRUE /\ selected' = "success"
       /\ UNCHANGED <<mode, expired, ready, ui, broker, writeStage, exit>>
ManyAsOneNext == WithMutation(selected = "none" /\ worker = "manyMatches" /\ Move("silent"))
SilentPromptNext == WithMutation(PrematurePrompt)
DiscoveryFallbackNext == WithMutation(DiscoveryFallback)
LateApprovalNext == WithMutation(LateApproval)
ReplaceFailureNext == WithMutation(ReplaceFailure)
PrematureSuccessNext == WithMutation(PrematureSuccess)
RewriteExitNext == WithMutation(RewriteExit)

TypeOK ==
    /\ selected \in {"none", "success"} \cup Failures /\ ready \subseteq (Aborts \cup LocalSignals)
    /\ worker \in {"discover", "silent", "eligible", "interactive",
                  "start", "opening", "readyToPublish", "parentReady", "cancelledEntry", "rawReturn", "pastTokenCheck", "discarded"} \cup DOMAIN CallPhase \cup MatchCounts \cup {"silentInteractionRequired"} \cup WorkerOutcomes \cup Failures
    /\ ui \in {"absent", "open", "closing", "requested", "closeFailed", "destroyed", "drained"}
    /\ mode \in Abstract!Modes /\ writeStage \in {"idle", "writing", "confirmed"}
    /\ called \in BOOLEAN /\ expired \in BOOLEAN /\ broker \in BOOLEAN /\ exit \in {"running", "0", "1", "2"}
SelectedFailureIsStable == [][(selected \in Failures) => selected' = selected]_Vars
AbortIsTerminal == [][(selected \in Aborts) => selected' = selected]_Vars
DiscoveryPolicy ==
    [][ /\ (worker = "discover" => worker' \in MatchCounts \cup ProviderFailures \cup {"discover", "internalFailure", "discarded"})
         /\ (worker = "zeroMatches" => worker' \in {worker, "eligible"})
         /\ (worker = "manyMatches" => worker' \in {worker, "ambiguous"})
         /\ (worker = "oneMatch" /\ mode = "forceInteractive" => worker' \in {worker, "eligible"})
         /\ (worker = "oneMatch" /\ mode # "forceInteractive" => worker' \in {worker, "callSilent"})
         /\ (worker = "eligible" /\ selected = "none" /\ mode = "silentOnly" => worker' \in {worker, "interactionRequired"})
         /\ (worker = "eligible" /\ selected = "none" /\ mode # "silentOnly" => worker' \in {worker, "callHost"})
         /\ (worker = "silent" => worker' \in (ProviderFailures \ {"interactionRequired"}) \cup {worker, "rawReturn", "internalFailure", "silentInteractionRequired"})
         /\ (worker = "silentInteractionRequired" => worker' \in {worker, "eligible", "discarded"}) ]_Vars
DiscoveryFailurePreventsInteraction == [][(worker \in WorkerOutcomes /\ ~Interactive) => ~Interactive']_Vars
WorkerFailureIsFinal == [][(worker \in WorkerOutcomes \ {"success"}) => worker' = worker]_Vars
WorkerPublicationRequiresClose ==
    [][(selected = "none" /\ selected' \in WorkerOutcomes \ {"cancelled", "internalFailure"} /\ Interactive)
       => ui \in {"requested", "closeFailed", "destroyed", "drained"}]_Vars
CancellationBlocksFallback ==
    [][(selected # "none" /\ worker = "silentInteractionRequired") => worker' \in {worker, "discarded"}]_Vars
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
CancelledOpeningPreventsReadiness ==
    [][(worker = "opening" /\ (selected # "none" \/ "localCancel" \in ready))
       => worker' \notin {"readyToPublish", "parentReady", "callInteractive", "interactive"}]_Vars
NoDispatchDuringLocalCancellation ==
    ~(called /\ worker = "interactive" /\ ready = {"localCancel"} /\ selected = "cancelled" /\ exit = "1")
LocalCancelAfterReadiness ==
    /\ ("localCancel" \notin ready /\ "localCancel" \in ready') => worker = "parentReady"
    /\ (~called /\ called') => (ready = {"localCancel"} /\ selected = "none")
LateEntryPreservesOutcome ==
    [][(worker \in DOMAIN CallPhase /\ selected # "none" /\ Invoke)
       => (worker' = "cancelledEntry" /\ selected' = selected /\ writeStage' = writeStage
           /\ ui' = ui /\ broker' = broker)]_Vars
NoInteractiveEntryAfterDelivery ==
    [][(worker = "callInteractive" /\ writeStage = "confirmed" /\ selected \in Aborts \cup {"internalFailure"})
       => ~called']_Vars
NoCallAfterExit ==
    [][(exit # "running") => (worker' = worker /\ called' = called)]_Vars
NoForcedDispatchSuccess == ~(mode = "forceInteractive" /\ called /\ selected = "success" /\ exit = "0")
NoCallerCancellationDuringOpening ==
    ~(worker = "opening" /\ ready = {"cancelled"} /\ selected = "cancelled" /\ exit = "1")
BeforeProviderDispatch == ~called'
CreationCannotFail == ~(Interactive /\ worker = "mechanismUnavailable" /\ exit = "1" /\ selected = worker)
\* Requiring one match in the fallback mode makes the first challenge silent and the second interactive.
OneMatchDiscovery == worker # "discover" \/ worker' \in {"discover", "oneMatch"}
NoSecondChallengeResult ==
    ~(mode = "interactiveIfNeeded" /\ Interactive /\ worker = "interactionRequired"
      /\ writeStage = "confirmed" /\ selected = worker /\ exit = "1")
NoDiscoveryTransientResult ==
    ~(~Interactive /\ worker = "temporarilyUnavailable" /\ selected = worker /\ exit = "1")
DiscoveryOnly == worker' \notin MatchCounts
CreationCannotBeCancelled == ~(worker = "opening" /\ ready = {"localCancel"} /\ selected = "cancelled" /\ exit = "1")
CancelledBrokerWindowCloses == exit # "running" /\ selected = "cancelled" => ~broker
ValidatedCleanupCannotEndInTransportFailure ==
    ~(worker = "success" /\ ui = "closing" /\ ready = {} /\ selected = "none" /\ exit = "2")
PendingClosePreventsAbortDelivery ==
    ~(selected \in Aborts /\ ui = "open" /\ writeStage = "confirmed" /\ exit = "1")
ObservedAbortPreventsCloseRequest ==
    [][(selected \in Aborts /\ writeStage = "confirmed" /\ ui = "open") => ui' # "closing"]_Vars
PendingOwnedDrainPreventsSuccessfulExit ==
    [][(writeStage = "confirmed" /\ ui = "destroyed" /\ selected = "success") => exit' # "0"]_Vars
ProvisionalDenial == worker = "denied" /\ ui = "closing" /\ selected = "none" /\ ready \cap LocalSignals = {}
HostFaultPreventsRawReturn ==
    [][(worker = "interactive" /\ selected = "internalFailure" /\ writeStage = "confirmed")
       => worker' # "rawReturn"]_Vars
HostFaultPreventsWorkerCompletion ==
    [][(worker = "pastTokenCheck" /\ selected = "internalFailure" /\ writeStage = "confirmed")
       => worker' # "success"]_Vars
CancelWitness == [][(ProvisionalDenial) => selected' # "cancelled"]_Vars
DeadlineWitness == [][(ProvisionalDenial) => selected' # "timeout"]_Vars
=============================================================================
