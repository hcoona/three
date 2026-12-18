------------------------- MODULE AppendOracle -------------------------------
EXTENDS CircularList, TLC

\* RING-001: restrict the existing transition system to serial observed adds.
VARIABLE history
Initial == Init /\ history = <<>>
Advance ==
    \/ \E v \in Values : CallerAdd(v, TRUE) /\ history' = Append(history, v)
    \/ OverflowHandlerReturn /\ UNCHANGED history
    \/ Done /\ UNCHANGED history
AppendSpec == Initial /\ [][Advance]_<<vars, history>>

\* Independent FIFO abstraction: take the bounded suffix of the old view
\* plus the new item. Callback bookkeeping must not affect this observation.
View == RingSeq
ReverseView == [i \in 1..count |-> RingSeq[count - i + 1]]
AppendStep ==
    \E v \in Values :
        LET all == Append(View, v)
            drop == Len(all) > cap
        IN  /\ cap' = cap
            /\ history' = Append(history, v)
            /\ View' = IF drop THEN Tail(all) ELSE all
            /\ evictedLog' = IF drop THEN Append(evictedLog, Head(all)) ELSE evictedLog
Refines == [][AppendStep]_<<cap, history, View, evictedLog>>

\* Print only after any notification has returned. Counts delimit the
\* three value sequences; repeated inputs are significant.
Emit ==
    IF callbackDepth = 0
    THEN PrintT(<<cap, Len(history), count>> \o history \o specSeq \o specEvictedLog)
    ELSE TRUE
=============================================================================
