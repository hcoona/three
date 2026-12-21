---------------------------- MODULE RunAdmission ----------------------------
EXTENDS TLC

\* A private state root is not a usable run until the metadata commit.
\* "interrupted" covers failure or a crash; disposal of partial resources
\* is not modeled as a way to obtain a usable run.
CONSTANT EarlyTrees, EarlyReady
VARIABLES input, phase, snapshot, trees, ready
vars == <<input, phase, snapshot, trees, ready>>

Init ==
    /\ input \in {"new", "invalid", "occupied"}
    /\ phase = "start" /\ snapshot = FALSE /\ trees = FALSE /\ ready = FALSE

Validate ==
    /\ phase = "start"
    /\ phase' = IF input = "new" THEN "reserved" ELSE "rejected"
    /\ UNCHANGED <<input, snapshot, trees, ready>>

Bind ==
    /\ phase = "reserved" /\ phase' = "bound"
    /\ snapshot' = TRUE /\ ready' = EarlyReady
    /\ UNCHANGED <<input, trees>>

Materialize ==
    /\ (phase = "bound" \/ (EarlyTrees /\ phase = "reserved"))
    /\ phase' = "created" /\ trees' = TRUE
    /\ UNCHANGED <<input, snapshot, ready>>

Publish ==
    /\ phase = "created" /\ phase' = "complete" /\ ready' = TRUE
    /\ UNCHANGED <<input, snapshot, trees>>

Interrupt ==
    /\ phase \in {"reserved", "bound", "created"} /\ phase' = "interrupted"
    /\ UNCHANGED <<input, snapshot, trees, ready>>

Terminal == phase \in {"complete", "rejected", "interrupted"}
Next == Validate \/ Bind \/ Materialize \/ Publish \/ Interrupt
        \/ (Terminal /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)

SnapshotFirst ==
    /\ snapshot => input = "new"
    /\ trees => snapshot
ReadyOnlyAfterSetup == (ready = (phase = "complete")) /\ (ready => trees)
Concludes == <>Terminal
=============================================================================
