-------------------- MODULE SpoolReplay --------------------
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS Naturals, FiniteSets, Sequences

\* Replay one controlled interleaving against the unchanged worker actions.
\* The gates in the HTTP substitute keep sends outstanding until released.
CONSTANT AgeOnly, Aged, Before, Started, Scanned, Contended, Released, Finished
VARIABLES file, cancelled, phase, recovered, accepted, ambiguous, pc

D == INSTANCE SpoolDelivery WITH Exclusive <- ~AgeOnly
State == <<file, cancelled, phase, recovered, accepted, ambiguous>>
Vars == <<State, pc>>
Init == D!Init /\ pc = 0
Step ==
    CASE pc = 0 -> D!Claim(1)
      [] pc = 1 -> D!Dispatch(1)
      [] pc = 2 -> IF Aged /\ AgeOnly THEN D!Recover ELSE UNCHANGED State
      [] pc = 3 -> IF file = "ready" THEN D!Claim(2) ELSE UNCHANGED State
      [] pc = 4 -> IF phase[2] = "claimed" THEN D!Dispatch(2) ELSE UNCHANGED State
      [] pc = 5 -> IF phase[2] = "sending" THEN D!Accept(2) ELSE UNCHANGED State
      [] pc = 6 -> IF phase[2] = "sent" THEN D!Settle(2, "success") ELSE UNCHANGED State
      [] pc = 7 -> D!Accept(1)
      [] pc = 8 -> D!Settle(1, "success")
Next == IF pc < 9 THEN Step /\ pc' = pc + 1 ELSE UNCHANGED Vars
Spec == Init /\ [][Next]_Vars
RefinesWorker == D!Spec

Snapshots == <<Before, Started, Scanned, Contended, Released, Finished>>
Checkpoints == <<0, 2, 3, 5, 7, 9>>
FileStates ==
    CASE file = "ready" -> <<"ready-0", "ready-1", "ready-2">>
      [] file = "working" -> <<"working-0", "working-1", "working-2">>
      [] file = "absent" -> <<"absent-0", "absent-1", "absent-2">>
Matches ==
    \A i \in DOMAIN Snapshots :
        pc = Checkpoints[i] => Snapshots[i] = FileStates[Cardinality(D!InFlight) + 1]
OneInFlight == D!OneInFlight
=============================================================================
