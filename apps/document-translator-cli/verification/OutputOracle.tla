-------------------------- MODULE OutputOracle ------------------------------
EXTENDS OutputCommit, TLC

\* DOC-001: select deterministic CLI scenarios from the nondeterministic
\* failure points of OutputCommit. No live translation is needed.
VARIABLE input
allVars == <<vars, input>>
Start ==
    /\ Init
    /\ input \in {"protected", "invalid", "blocked"}
    /\ input = "blocked" => original = "absent"

Advance ==
    /\ UNCHANGED input
    /\ IF input = "protected" /\ MayReplace
       THEN Copy \/ Flush \/ Commit \/ (Finished /\ UNCHANGED vars)
       ELSE Reject \/ (Finished /\ UNCHANGED vars)

Oracle == Start /\ [][Advance]_allVars /\ WF_allVars(Advance)
Refines == [][Next]_vars
Exit == IF phase = "committed" THEN 0 ELSE IF input = "blocked" THEN 4 ELSE 2
Emit ==
    IF Finished
    THEN PrintT(<<input, original, IF force THEN 1 ELSE 0, Exit, visible>>)
    ELSE TRUE
=============================================================================
