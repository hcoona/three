------------------------- MODULE CommandSettlement -------------------------
EXTENDS TLC

\* LA-REQ-015: from the first child's lease acquisition to final publication.
\* The Windows command wrapper waits for BOTH parent return and pipe EOF.
\* A single retained writer is enough to delay that EOF until the deadline.
CONSTANT Fault
VARIABLES scene, parent, drained, child, held, result, advanced, verdict
vars == <<scene, parent, drained, child, held, result, advanced, verdict>>

Init ==
    /\ scene \in {"clear", "writer", "blocked", "late"}
    /\ parent = TRUE /\ drained = FALSE /\ child = TRUE /\ held = TRUE
    /\ result = "Running" /\ advanced = FALSE /\ verdict = "Unverified"

Return ==
    /\ result = "Running" /\ parent /\ scene # "blocked"
    /\ parent' = FALSE
    /\ UNCHANGED <<scene, drained, child, held, result, advanced, verdict>>

WriterOpen == parent \/ (child /\ scene = "writer")

Drain ==
    /\ result = "Running" /\ ~drained /\ ~WriterOpen /\ scene # "late"
    /\ drained' = TRUE
    /\ UNCHANGED <<scene, parent, child, held, result, advanced, verdict>>

\* Select the first command's result. Cleanup still has to run.
Finish ==
    /\ result = "Running"
    /\ drained \/ (Fault = "exit" /\ ~parent)
    /\ result' = "Passed"
    /\ UNCHANGED <<scene, parent, drained, child, held, advanced, verdict>>

Expire ==
    /\ result = "Running" /\ ~drained
    /\ scene = "blocked" \/ (~parent /\ (WriterOpen \/ scene = "late"))
    /\ result' = "TimedOut" /\ parent' = FALSE
    /\ UNCHANGED <<scene, drained, child, held, advanced, verdict>>

\* These are two observations of teardown, not an OS event order.
ObserveEmpty ==
    /\ result # "Running" /\ child /\ verdict = "Unverified"
    /\ child' = FALSE
    /\ UNCHANGED <<scene, parent, drained, held, result, advanced, verdict>>

ObserveFree ==
    /\ result # "Running" /\ held /\ verdict = "Unverified"
    /\ held' = FALSE
    /\ UNCHANGED <<scene, parent, drained, child, result, advanced, verdict>>

Settled == ~parent /\ ~child /\ ~held

\* Admission creates a row even if taking the lease then fails.
\* The separate continuation marker witnesses successful acquisition.
Continue ==
    /\ ~advanced /\ verdict = "Unverified"
    /\ result = "Passed" \/ (Fault = "retry" /\ result = "TimedOut")
    /\ Settled \/ (Fault = "drain" /\ drained) \/ (Fault = "lease" /\ ~held)
    /\ advanced' = TRUE
    /\ UNCHANGED <<scene, parent, drained, child, held, result, verdict>>

Publish ==
    /\ verdict = "Unverified" /\ Settled
    /\ advanced \/ result = "TimedOut"
    /\ verdict' = IF advanced THEN "Passed" ELSE "Failed"
    /\ UNCHANGED <<scene, parent, drained, child, held, result, advanced>>

Done == verdict # "Unverified"
Next == Return \/ Drain \/ Finish \/ Expire \/ ObserveEmpty \/ ObserveFree
        \/ Continue \/ Publish \/ (Done /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)

NoEarlySuccess == result = "Passed" => ~parent /\ drained
SafeAdmission == advanced => Settled /\ result = "Passed"
Publication ==
    Done => Settled /\ (advanced = (scene = "clear"))
            /\ ((verdict = "Passed") = advanced)
Concludes == <>Done

\* One ordered tuple per final state in a one-worker observation.
Record ==
    Done => PrintT(<<scene, drained, result, advanced, verdict>>)
=============================================================================
