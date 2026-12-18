------------------------- MODULE ReviewOracle -------------------------------
EXTENDS ReviewPublication, TLC

\* PRINT-002: the observation "offered" remembers what was ready at
\* the rename boundary, not a candidate left on disk after a failure.
VARIABLES finding, fault, offered
allVars == <<vars, finding, fault, offered>>
Start ==
    /\ Init
    /\ finding \in {"pass", "blocked"}
    /\ fault \in {"none", "first", "second", "assess", "rename"}
    /\ (fault \in {"first", "second", "assess"} => finding = "pass")
    /\ offered = "absent"

Interrupt ==
    \/ fault = "first" /\ renders = 0
    \/ fault = "second" /\ renders = 1
    \/ fault = "assess" /\ renders = 2
Advance ==
    /\ UNCHANGED <<finding, fault>>
    /\ CASE Done -> UNCHANGED <<vars, offered>>
         [] ~Done /\ Interrupt -> Abort /\ UNCHANGED offered
         [] ~Done /\ ~Interrupt /\ renders < 2 -> Render /\ UNCHANGED offered
         [] ~Done /\ ~Interrupt /\ renders = 2 /\ decision = "pending" ->
              /\ Assess
              /\ decision' = finding
              /\ offered' = IF finding = "pass" THEN "evidence+index" ELSE "evidence"
         [] OTHER ->
              /\ IF fault = "rename" THEN Abort ELSE Publish
              /\ UNCHANGED offered

Oracle == Start /\ [][Advance]_allVars /\ WF_allVars(Advance)
Refines == [][Next]_vars
CompleteAtRename == visible # "absent" => visible = offered
Exit == CASE decision = "pass" -> 0 [] decision = "blocked" -> 1 [] OTHER -> 2
Emit == IF Done THEN PrintT(<<finding, fault, renders, offered, visible, Exit>>) ELSE TRUE
=============================================================================
