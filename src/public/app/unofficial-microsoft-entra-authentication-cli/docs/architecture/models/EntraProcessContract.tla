------------------------ MODULE EntraProcessContract ------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

VARIABLES mode, interaction, delivery, exit, expired

Modes == {"silentOnly", "interactiveIfNeeded", "forceInteractive"}
Results == {"success", "interaction_required", "account_ambiguous", "identity_validation_failed",
            "denied", "cancelled", "timeout", "internal_failure",
            "invalid_request", "mechanism_unavailable", "temporarily_unavailable"}
Vars == <<mode, interaction, delivery, exit, expired>>

Init ==
    /\ mode \in Modes
    /\ interaction = "none"
    /\ delivery = [stage |-> "idle", outcome |-> "none"]
    /\ exit = "running" /\ expired = FALSE

StartInteraction ==
    /\ mode # "silentOnly" /\ interaction = "none" /\ delivery.stage = "idle"
    /\ interaction' = "opening"
    /\ UNCHANGED <<mode, delivery, exit>>

DispatchInteractive ==
    /\ interaction = "opening" /\ delivery.outcome # "success"
    /\ interaction' = "dispatched"
    /\ UNCHANGED <<mode, delivery, exit>>

Commit(outcome) ==
    /\ delivery.stage = "idle" /\ outcome \in Results
    /\ (outcome = "success" /\ mode = "forceInteractive") => interaction = "dispatched"
    /\ delivery' = [stage |-> "writing", outcome |-> outcome]
    /\ UNCHANGED <<mode, interaction, exit>>

Confirm ==
    /\ ~expired /\ delivery.stage = "writing"
    /\ delivery' = [delivery EXCEPT !.stage = "confirmed"]
    /\ UNCHANGED <<mode, interaction, exit>>

ExitStatus(receipt) ==
    IF receipt.stage # "confirmed" THEN "2"
    ELSE IF receipt.outcome = "success" THEN "0" ELSE "1"

Exit ==
    /\ exit' = ExitStatus(delivery)
    /\ UNCHANGED <<mode, interaction, delivery>>

\* The receipt is the public boundary. Selecting a lifetime outcome alone has
\* no public transition; a complete report can be confirmed only after commitment and before cutoff.

Next ==
    /\ exit = "running"
    /\ \/ ~expired /\ expired' = TRUE /\ UNCHANGED <<mode, interaction, delivery, exit>>
       \/ UNCHANGED expired
          /\ (StartInteraction \/ DispatchInteractive \/ (\E outcome \in Results : Commit(outcome)) \/ Confirm \/ Exit)

Spec == Init /\ [][Next]_Vars
=============================================================================
