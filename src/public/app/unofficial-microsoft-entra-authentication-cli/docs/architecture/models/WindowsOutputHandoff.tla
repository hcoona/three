------------------------- MODULE WindowsOutputHandoff -------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS Naturals, Sequences

VARIABLES outcome, events, sample, exit
Vars == <<outcome, events, sample, exit>>
Position(e) == {i \in DOMAIN events : events[i] = e}
Seen(e) == Position(e) # {}
Before(a,b) == \E i \in Position(a), j \in Position(b) : i < j
TypedExit == IF outcome = "success" THEN "0" ELSE "1"
Report == IF Seen("reported") THEN "full" ELSE IF Seen("writeFailed") THEN "failed" ELSE "empty"
Decided == Seen("confirmed") \/ Seen("refused")
Delivery ==
    IF ~Seen("commit") THEN [stage |-> "idle", outcome |-> "none"]
    ELSE [stage |-> IF Seen("confirmed") THEN "confirmed" ELSE "writing", outcome |-> outcome]
Public == INSTANCE EntraProcessContract WITH mode <- "silentOnly", interaction <- "none",
            delivery <- Delivery, expired <- Seen("cutoff")
RefinesProcessContract == Public!Spec

Init == outcome \in {"success", "denied"} /\ events = <<>> /\ sample = "idle" /\ exit = "running"
Record(e) == ~Seen(e) /\ events' = Append(events, e)
Writer ==
    /\ UNCHANGED <<outcome, sample, exit>>
    /\ \/ Record("commit")
       \/ Seen("commit") /\ ~Seen("writeFailed") /\ ~Seen("frameVisible") /\ Record("partialFrame")
       \/ Seen("commit") /\ ~Seen("writeFailed") /\ Record("frameVisible")
       \/ Seen("commit") /\ ~Seen("writeReturned") /\ Record("writeFailed")
       \/ Seen("frameVisible") /\ ~Seen("writeFailed") /\ Record("writeReturned")
       \/ Seen("writeReturned") /\ Record("reported")

\* An empty poll retries. Only this controller samples the effective monotonic
\* budget and owns the irreversible transport decision that the sample establishes.
ReadReport ==
    /\ ~Decided /\ sample = "idle" /\ sample' = Report /\ UNCHANGED <<events, outcome, exit>>
CheckBudget ==
    /\ ~Decided /\ sample # "idle" /\ sample' = "idle" /\ UNCHANGED <<outcome, exit>>
    /\ IF Seen("cutoff") \/ sample = "failed" THEN Record("refused")
       ELSE IF sample = "full" THEN Record("confirmed") ELSE UNCHANGED events
Finish(code) == exit' = code /\ UNCHANGED <<outcome, events, sample>>
ControllerStep == ReadReport \/ CheckBudget \/ (Decided /\ Finish(IF Seen("confirmed") THEN TypedExit ELSE "2"))
Next ==
    \/ exit # "running" /\ UNCHANGED Vars
    \/ exit = "running"
       /\ \/ Writer \/ ControllerStep
          \/ Record("cutoff") /\ UNCHANGED <<outcome, sample, exit>>
Spec == Init /\ [][Next]_Vars
=============================================================================
