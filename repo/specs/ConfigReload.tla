--------------------------- MODULE ConfigReload ---------------------------
EXTENDS Naturals, Sequences

\* RELOAD-001. No tokens, transport, cache or callback queue in this view.
\* Observe writes, successful opens (revision, value) and subscriber entries.
VARIABLES writes, reads, notices
vars == <<writes, reads, notices>>
Init == writes = <<>> /\ reads = <<>> /\ notices = <<>>

Live == IF writes = <<>> THEN "A" ELSE writes[Len(writes)]
Sample == IF reads = <<>> THEN <<0, "A">> ELSE reads[Len(reads)]
Seen == IF notices = <<>> THEN "A" ELSE notices[Len(notices)]
Owed == Sample[2] # Seen

Publish ==
    /\ Len(writes) < 2
    /\ \E v \in {"A", "B"} : writes' = Append(writes, v)
    /\ UNCHANGED <<reads, notices>>
Open ==
    /\ ~Owed /\ Len(reads) < Len(writes)
    /\ reads' = Append(reads, <<Len(writes), Live>>)
    /\ UNCHANGED <<writes, notices>>
Notify ==
    /\ Owed
    /\ notices' = Append(notices, Sample[2])
    /\ UNCHANGED <<writes, reads>>
Next == Publish \/ Open \/ Notify \/ UNCHANGED vars

\* The writer can stop at any time. A redundant open is permitted, not owed.
Behind == Sample[1] # Len(writes)
Needed == Behind /\ Open
Spec == Init /\ [][Next]_vars /\ WF_vars(Needed) /\ WF_vars(Notify)

Changed(i) == reads[i][2] # (IF i = 1 THEN "A" ELSE reads[i-1][2])
ExactPrefix ==
    LET indices == SelectSeq([i \in DOMAIN reads |-> i], LAMBDA i : Changed(i))
        expected == [j \in DOMAIN indices |-> reads[indices[j]][2]]
    IN (IF Owed THEN Append(notices, Sample[2]) ELSE notices) = expected

Converges == <>[](Seen = Live)
Settles == <>[](~Behind /\ ~Owed)
=============================================================================
