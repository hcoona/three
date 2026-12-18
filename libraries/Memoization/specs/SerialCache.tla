---------------------------- MODULE SerialCache ----------------------------
EXTENDS Naturals, Sequences
\* MEMO-001: serial calls, one key, no eviction. The result of a miss is
\* either a value or an exception. The first success is the only fill.
CONSTANT Poison
VARIABLES history, cached, calls
vars == <<history, cached, calls>>
Init == history = <<>> /\ cached = FALSE /\ calls = 0
Invoke ==
    /\ Len(history) < 3
    /\ IF cached
       THEN /\ history' = Append(history, "hit")
            /\ UNCHANGED <<cached, calls>>
       ELSE /\ calls' = calls + 1
            /\ \E outcome \in {"return", "throw"} :
                /\ history' = Append(history, outcome)
                /\ cached' = (outcome = "return" \/ Poison)
Done == Len(history) = 3
Next == Invoke \/ (Done /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)

Filled == {i \in DOMAIN history : history[i] = "return"}
NoPoison ==
    /\ cached = (Filled # {})
    /\ \A i \in DOMAIN history :
        (history[i] = "hit") = (\E j \in Filled : j < i)
    /\ calls = IF Filled = {} THEN Len(history) ELSE CHOOSE j \in Filled : TRUE
Completion == <>Done
=============================================================================
