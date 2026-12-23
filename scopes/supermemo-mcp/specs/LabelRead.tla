---------------------------- MODULE LabelRead ------------------------------
EXTENDS Naturals, Sequences
\* SM-006. An ordinary item has a positive size on the first or
\* second query. The final call can succeed or fail independently.
CONSTANT DropBuffer
VARIABLES probe, reply, calls, phase, result
vars == <<probe, reply, calls, phase, result>>

Init ==
    /\ probe \in {0, 1}
    /\ reply \in {"text", "blank", "fail"}
    /\ calls = <<>> /\ phase = "query" /\ result = "pending"

Query ==
    /\ phase = "query"
    /\ calls' = <<"query">>
    /\ phase' = IF probe = 0 THEN "copy" ELSE "measure"
    /\ UNCHANGED <<probe, reply, result>>

Measure ==
    /\ phase = "measure"
    /\ calls' = Append(calls, "measure")
    /\ phase' = "copy"
    /\ UNCHANGED <<probe, reply, result>>

Transfer ==
    /\ phase = "copy"
    /\ phase' = "done"
    /\ calls' = IF DropBuffer THEN calls ELSE Append(calls, "read")
    /\ result' = IF DropBuffer THEN "error" ELSE reply
    /\ UNCHANGED <<probe, reply>>

Next == Query \/ Measure \/ Transfer \/ (phase = "done" /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)
Completion == <>(phase = "done")

SizedRead ==
    phase = "done" =>
        /\ result = reply
        /\ calls = IF probe = 0 THEN <<"query", "read">>
                   ELSE <<"query", "measure", "read">>
=============================================================================
