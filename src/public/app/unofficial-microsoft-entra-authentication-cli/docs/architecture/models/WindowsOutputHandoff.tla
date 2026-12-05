------------------------- MODULE WindowsOutputHandoff -------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS Naturals, Sequences

\* One committed typed result and the independently scheduled writer/watchdog.
\* Keep the short event sequence to distinguish observation before and after cutoff.
VARIABLES outcome, events, exit
Vars == <<outcome, events, exit>>
Position(event) == {i \in DOMAIN events : events[i] = event}
Seen(event) == Position(event) # {}
Before(a, b) == \E i \in Position(a), j \in Position(b) : i < j
TypedExit == IF outcome = "success" THEN "0" ELSE "1"

\* The contract recognizes a host observation while the delivery bound is open.
ObservedInTime == Seen("writeReturned") /\ ~Before("cutoff", "writeReturned")
Delivery ==
    IF ~Seen("commit") THEN [stage |-> "idle", outcome |-> "none"]
    ELSE [stage |-> IF ObservedInTime THEN "observed" ELSE "writing", outcome |-> outcome]
Public == INSTANCE EntraProcessContract WITH mode <- "silentOnly", interaction <- "none", delivery <- Delivery
RefinesProcessContract == Public!Spec

Init == outcome \in {"success", "denied"} /\ events = <<>> /\ exit = "running"
Record(event) ==
    /\ ~Seen(event) /\ events' = Append(events, event)
    /\ UNCHANGED <<outcome, exit>>
Finish(code) == exit' = code /\ UNCHANGED <<outcome, events>>
Writer ==
    \/ Record("commit")
    \/ Seen("commit") /\ ~Seen("writeFailed") /\ ~Seen("frameVisible") /\ Record("partialFrame")
    \/ Seen("commit") /\ ~Seen("writeFailed") /\ Record("frameVisible")
    \/ Seen("commit") /\ ~Seen("writeReturned") /\ Record("writeFailed")
    \/ Seen("frameVisible") /\ ~Seen("writeFailed") /\ Record("writeReturned")
    \/ Seen("writeReturned") /\ Record("published")
Watchdog ==
    \/ Seen("cutoff") /\ Record("boundDetected")
    \/ Seen("boundDetected") /\ Record("watchdogRead")
    \/ Seen("watchdogRead")
       /\ Finish(IF Before("published", "watchdogRead") THEN TypedExit ELSE "2")
FinishBeforeCutoff ==
    /\ ~Seen("cutoff")
    /\ \/ Seen("published") /\ Finish(TypedExit)
       \/ Seen("writeFailed") /\ Finish("2")
Next ==
    \/ exit = "running"
       /\ (Writer \/ Record("cutoff") \/ Watchdog \/ FinishBeforeCutoff)
    \/ exit # "running" /\ UNCHANGED Vars
Spec == Init /\ [][Next]_Vars

=============================================================================
