------------------------- MODULE HintOracle -------------------------------
EXTENDS WorkerHandoff, TLC, Naturals

\* Two concurrent streams, one sampled item each. The first setup
\* repeats; "other" covers unmarked, foreign, child and call rows.
CONSTANT Fault
Slots == {"r","i"}
Events == <<"other","setup","setup","other","teardown">>
Marks == Slots \X {"setup","teardown"}
VARIABLES step, recorded, attempted, visible, finished, loss, missing, failed
vars == <<step, recorded, attempted, visible, finished, loss, missing, failed>>
Init ==
    /\ step = [s \in Slots |-> 0]
    /\ recorded = {} /\ attempted = <<>> /\ visible = {}
    /\ finished = {}
    /\ loss \in BOOLEAN /\ missing \in BOOLEAN /\ failed \in BOOLEAN
Seen == {attempted[n] : n \in DOMAIN attempted}
Eligible(e) == e \in Marks /\ (Fault = "repeat" \/ e \notin Seen)
Key(s) == <<s, Events[(step[s] \div 2)+1]>>

\* First append and digest the parent row, then attempt a diagnostic.
Row(s) ==
    LET key == Key(s) IN
    /\ step[s] < 2*Len(Events) /\ step[s] % 2 = 0
    /\ step' = [step EXCEPT ![s] = @+1]
    /\ recorded' = recorded \cup {key}
    /\ attempted' = IF Fault = "early" /\ Eligible(key)
                    THEN Append(attempted,key) ELSE attempted
    /\ UNCHANGED <<visible,finished,loss,missing,failed>>
Hint(s) ==
    LET key == Key(s)
        label == IF Fault = "swap" THEN <<"i",key[2]>> ELSE key
    IN
    /\ step[s] % 2 = 1
    /\ step' = [step EXCEPT ![s] = @+1]
    /\ attempted' = IF Eligible(key) THEN Append(attempted,label) ELSE attempted
    /\ visible' = IF Eligible(key) /\ ~(loss /\ s = "i") THEN visible \cup {label} ELSE visible
    /\ UNCHANGED <<recorded,finished,loss,missing,failed>>
Close(s) ==
    /\ step[s] = 2*Len(Events) /\ s \notin finished
    /\ finished' = finished \cup {s}
    /\ UNCHANGED <<step,recorded,attempted,visible,loss,missing,failed>>
Done == finished = Slots
Next == (\E s \in Slots : Row(s) \/ Hint(s) \/ Close(s)) \/ (Done /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)
AfterRow == Seen \subseteq recorded \cap Marks /\ visible \subseteq Seen
Timely == \A s \in Slots :
    /\ ((step[s] >= 4) <=> (<<s,"setup">> \in Seen))
    /\ ((step[s] >= 10) <=> (<<s,"teardown">> \in Seen))
Bound == Len(attempted) = Cardinality(Seen) /\ Len(attempted) <= Cardinality(Marks)
Session(s) == [closed |-> ~(missing /\ s = "i"), exited |-> TRUE, bound |-> TRUE]
Closed == \A s \in Slots : Terminal(Session(s))
Pass == Success(Closed \/ (Fault = "credit" /\ visible = Marks),
                IF failed THEN {"case"} ELSE {}, {})
Exact == Done =>
    /\ Seen = Marks
    /\ visible = (IF loss THEN {"r"} \X {"setup","teardown"} ELSE Marks)
    /\ Pass = (~missing /\ ~failed)
Eventual == <>Done
Emit == Done => PrintT(<<loss,missing,failed,Cardinality(visible),Pass>>)
=============================================================================
