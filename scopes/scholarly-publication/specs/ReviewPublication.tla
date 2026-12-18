---------------------------- MODULE ReviewPublication ----------------------------
EXTENDS Naturals
\* PRINT-002: fresh review root, exclusive writer, atomic rename.
\* A completed blocking audit is not an operational failure.
CONSTANT IgnoreBlocking
VARIABLES renders, decision, visible
vars == <<renders, decision, visible>>
Init == renders = 0 /\ decision = "pending" /\ visible = "absent"
Render ==
    /\ decision = "pending" /\ renders < 2
    /\ renders' = renders + 1
    /\ UNCHANGED <<decision, visible>>
Assess ==
    /\ decision = "pending" /\ renders = 2
    /\ decision' \in {"pass", "blocked"}
    /\ UNCHANGED <<renders, visible>>
Publish ==
    /\ decision \in {"pass", "blocked"} /\ visible = "absent"
    /\ visible' = IF decision = "pass" \/ IgnoreBlocking
                  THEN "evidence+index" ELSE "evidence"
    /\ UNCHANGED <<renders, decision>>
Abort ==
    /\ visible = "absent" /\ decision # "error"
    /\ decision' = "error"
    /\ UNCHANGED <<renders, visible>>
Done == decision = "error" \/ visible # "absent"
Next == Render \/ Assess \/ Publish \/ Abort \/ (Done /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)

ReleaseGated ==
    /\ (visible # "absent" => renders = 2 /\ decision \in {"pass", "blocked"})
    /\ (visible = "evidence+index" => decision = "pass")
    /\ (visible = "evidence" => decision = "blocked")
Completion == <>Done
=============================================================================
