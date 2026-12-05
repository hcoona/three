----------------------- MODULE WindowsRequestLifetime -----------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

CONSTANT Fault
VARIABLES mode, acquisition, writeStage, exit, uiClose, ownedUi, brokerWindow

Vars == <<mode, acquisition, writeStage, exit, uiClose, ownedUi, brokerWindow>>

Active == {"discover", "silent", "eligible", "interactive"}
Aborts == {"cancelled", "timeout"}
Failures == Aborts \cup {"ambiguous", "discoveryInteractionRequired", "interactionRequired",
                        "invalidCandidate", "denied", "internalFailure"}
Decided == acquisition \in Failures \cup {"validated"}
Interactive == uiClose # "notNeeded"

SelectedResult ==
    CASE acquisition = "validated" -> "success"
      [] acquisition = "discoveryInteractionRequired" -> "interactionRequired"
      [] OTHER -> acquisition

Delivery == [stage |-> writeStage,
             outcome |-> IF writeStage = "idle" THEN "none" ELSE SelectedResult]

Abstract == INSTANCE EntraProcessContract WITH interaction <- Interactive, delivery <- Delivery
RefinesProcessContract == Abstract!Spec

Init ==
    /\ mode \in Abstract!Modes
    /\ acquisition = "discover" /\ writeStage = "idle" /\ exit = "running"
    /\ uiClose = "notNeeded" /\ ownedUi = FALSE /\ brokerWindow = FALSE

Select(next) ==
    /\ acquisition' = next
    /\ UNCHANGED <<writeStage, exit, uiClose, ownedUi, brokerWindow>>

Discover(count) ==
    /\ acquisition = "discover"
    /\ Select(IF count = 2 THEN "ambiguous"
              ELSE IF count = 1 /\ mode # "forceInteractive" THEN "silent"
              ELSE "eligible")

StartInteraction ==
    /\ \/ acquisition = "eligible"
       \/ Fault = "fallbackAfterDiscoveryFailure" /\ acquisition = "discoveryInteractionRequired"
    /\ IF mode = "silentOnly" /\ Fault # "silentPrompt"
       THEN Select("interactionRequired")
       ELSE /\ acquisition' = "interactive" /\ uiClose' = "pending" /\ ownedUi' = TRUE
            /\ UNCHANGED <<writeStage, exit, brokerWindow>>

ProviderCompletes(candidate) ==
    /\ acquisition \in {"silent", "interactive"}
    /\ Select(candidate)

Abort(cause) ==
    /\ \/ acquisition \in Active \cup {"validated"}
       \/ Fault = "replaceFailure" /\ acquisition \in Failures
    /\ Select(cause)

Acquire ==
    /\ writeStage = "idle"
    /\ \/ \E count \in {0, 1, 2} : Discover(count)
       \/ acquisition = "discover" /\ Select("discoveryInteractionRequired")
       \/ acquisition = "silent" /\ Select("eligible")
       \/ StartInteraction
       \/ \E candidate \in {"validated", "invalidCandidate", "denied"} : ProviderCompletes(candidate)
       \/ \E cause \in Aborts : Abort(cause)
       \/ Fault = "acceptLate" /\ acquisition \in Aborts /\ Select("validated")

RecordClose(result) ==
    /\ uiClose' = result
    /\ acquisition' = IF result = "failed" /\ acquisition = "validated" /\ writeStage = "idle"
                      THEN "internalFailure"
                      ELSE acquisition
    /\ UNCHANGED <<writeStage, exit, ownedUi, brokerWindow>>

OwnedUiStep ==
    /\ Decided
    /\ \/ uiClose = "pending" /\ \E result \in {"requested", "failed"} : RecordClose(result)
       \/ uiClose = "requested" /\ RecordClose("failed")
       \/ uiClose = "requested" /\ ownedUi /\ ownedUi' = FALSE
          /\ UNCHANGED <<acquisition, writeStage, exit, uiClose, brokerWindow>>

BeginWrite ==
    /\ Decided /\ writeStage = "idle"
    /\ \/ uiClose # "pending"
       \/ acquisition \in Aborts
       \/ Fault = "skipUiCloseRequest" /\ acquisition = "validated"
    /\ writeStage' = "writing"
    /\ UNCHANGED <<acquisition, exit, uiClose, ownedUi, brokerWindow>>

ObserveWrite ==
    /\ writeStage = "writing" /\ writeStage' = "observed"
    /\ UNCHANGED <<acquisition, exit, uiClose, ownedUi, brokerWindow>>

Terminate ==
    /\ \/ writeStage # "idle"
       \/ acquisition \in Failures
       \/ acquisition = "validated" /\ uiClose = "pending"
    /\ exit' = IF Fault = "rewriteExit" THEN "2" ELSE Abstract!ExitStatus(Delivery)
    /\ ownedUi' = FALSE
    /\ UNCHANGED <<acquisition, writeStage, uiClose, brokerWindow>>

BrokerPresentsWindow ==
    /\ acquisition = "interactive" /\ ~brokerWindow /\ brokerWindow' = TRUE
    /\ UNCHANGED <<acquisition, writeStage, exit, uiClose, ownedUi>>

BrokerClosesWindow ==
    /\ brokerWindow /\ brokerWindow' = FALSE
    /\ UNCHANGED <<acquisition, writeStage, exit, uiClose, ownedUi>>

Next ==
    /\ UNCHANGED mode
    /\ \/ BrokerClosesWindow
       \/ exit # "running" /\ UNCHANGED Vars
       \/ exit = "running"
          /\ (Acquire \/ OwnedUiStep \/ BeginWrite \/ ObserveWrite \/ Terminate \/ BrokerPresentsWindow)

Spec == Init /\ [][Next]_Vars

TypeOK ==
    /\ mode \in Abstract!Modes
    /\ acquisition \in Active \cup Failures \cup {"validated"}
    /\ writeStage \in {"idle", "writing", "observed"}
    /\ exit \in {"running", "0", "1", "2"}
    /\ uiClose \in {"notNeeded", "pending", "requested", "failed"}
    /\ ownedUi \in BOOLEAN /\ brokerWindow \in BOOLEAN

SelectedFailureIsStable == [][(acquisition \in Failures) => acquisition' = acquisition]_Vars
AbortIsTerminal == [][(acquisition \in Aborts) => acquisition' = acquisition]_Vars
DiscoveryFailurePreventsInteraction ==
    [][(acquisition = "discoveryInteractionRequired") => ~Interactive']_Vars
CloseRequestedBeforeInteractiveSuccess ==
    [][(writeStage = "idle" /\ writeStage' = "writing" /\ Interactive /\ acquisition = "validated")
       => uiClose = "requested"]_Vars
ExitedWithoutOwnedUi == exit # "running" => ~ownedUi
CancelledBrokerWindowCloses == (exit # "running" /\ acquisition = "cancelled") => ~brokerWindow
ValidatedCleanupCannotEndInTransportFailure ==
    ~(acquisition = "validated" /\ uiClose = "pending" /\ writeStage = "idle" /\ exit = "2")
PendingClosePreventsAbortDelivery ==
    ~(acquisition \in Aborts /\ uiClose = "pending" /\ writeStage = "observed" /\ exit = "1")
ObservedAbortPreventsCloseRequest ==
    [][(acquisition \in Aborts /\ writeStage = "observed" /\ uiClose = "pending")
       => uiClose' # "requested"]_Vars
PendingOwnedDrainPreventsSuccessfulExit ==
    [][(writeStage = "observed" /\ ownedUi /\ acquisition = "validated" /\ exit' # "running")
       => exit' # "0"]_Vars
=============================================================================
