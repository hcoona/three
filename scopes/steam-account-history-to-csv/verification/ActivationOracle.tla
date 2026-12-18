----------------------- MODULE ActivationOracle ---------------------------
EXTENDS ExportButton, Sequences, TLC

\* CSV-001: preserve the order even when two paths reach the same counters.
VARIABLE events
allVars == <<vars, events>>
Start == Init /\ events = <<>>
Advance ==
    \/ Install /\ events' = Append(events, "I")
    \/ Click /\ events' = Append(events, "C")
    \/ Done /\ UNCHANGED allVars
Oracle == Start /\ [][Advance]_allVars /\ WF_allVars(Advance)
Refines == [][Next]_vars
Emit == PrintT(events \o <<controls, downloads>>)
=============================================================================
