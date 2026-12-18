---------------------------- MODULE OutputCommit ----------------------------
EXTENDS Naturals
\* DOC-001: one writer. Only the final path, not its private staging file,
\* is observable. A cancellation can be observed up to the move.
CONSTANT EarlyWrite
VARIABLES original, force, phase, visible
vars == <<original, force, phase, visible>>
Init ==
    /\ original \in {"absent", "previous"}
    /\ force \in BOOLEAN
    /\ phase = "start" /\ visible = original

MayReplace == force \/ original = "absent"
Copy ==
    /\ phase = "start" /\ MayReplace
    /\ phase' = "copying"
    /\ visible' = IF EarlyWrite THEN "partial" ELSE visible
    /\ UNCHANGED <<original, force>>
Flush ==
    /\ phase = "copying" /\ phase' = "ready"
    /\ UNCHANGED <<original, force, visible>>
Commit ==
    /\ phase = "ready" /\ MayReplace
    /\ visible' = "complete" /\ phase' = "committed"
    /\ UNCHANGED <<original, force>>
Reject ==
    /\ phase \in {"start", "copying", "ready"}
    /\ phase' = "failed"
    /\ UNCHANGED <<original, force, visible>>
Finished == phase \in {"committed", "failed"}
Next == Copy \/ Flush \/ Commit \/ Reject \/ (Finished /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)

NoPartialOutput ==
    IF phase = "committed" THEN visible = "complete" /\ MayReplace
    ELSE visible = original
Completion == <>Finished
=============================================================================
