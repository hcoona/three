------------------------ MODULE EntraProcessContract ------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

VARIABLES mode, interaction, commitment, observation, exit

Modes == {"silentOnly", "interactiveIfNeeded", "forceInteractive"}
Results == {"success", "interactionRequired", "ambiguous", "invalidCandidate",
            "denied", "cancelled", "timeout", "internalFailure"}
Vars == <<mode, interaction, commitment, observation, exit>>

Init ==
    /\ mode \in Modes
    /\ interaction = FALSE
    /\ commitment = "none"
    /\ observation = "none"
    /\ exit = "running"

StartInteraction ==
    /\ mode # "silentOnly"
    /\ ~interaction
    /\ commitment = "none"
    /\ exit = "running"
    /\ interaction' = TRUE
    /\ UNCHANGED <<mode, commitment, observation, exit>>

Commit(result) ==
    /\ commitment = "none"
    /\ exit = "running"
    /\ result \in Results
    /\ ((result = "success" /\ mode = "forceInteractive") => interaction)
    /\ commitment' = result
    /\ UNCHANGED <<mode, interaction, observation, exit>>

Observe ==
    /\ commitment # "none"
    /\ observation = "none"
    /\ exit = "running"
    /\ observation' = commitment
    /\ UNCHANGED <<mode, interaction, commitment, exit>>

Status(result) ==
    CASE result = "none" -> "2"
      [] result = "success" -> "0"
      [] OTHER -> "1"

Exit ==
    /\ exit = "running"
    /\ exit' = Status(observation)
    /\ UNCHANGED <<mode, interaction, commitment, observation>>

Next == StartInteraction \/ (\E result \in Results : Commit(result)) \/ Observe \/ Exit
Spec == Init /\ [][Next]_Vars
=============================================================================
