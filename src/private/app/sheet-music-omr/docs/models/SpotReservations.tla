------------------------- MODULE SpotReservations -------------------------
EXTENDS Naturals, Sequences

\* One controller. Abstract cost and GPU time units are NOT prices or hours.
\* Each attempt reserves a worst case including teardown. The two requests
\* exercise opposite limits. A storage-only reservation uses no GPU time.
Limit == <<3, 3>>
Requests == {<<1,2>>, <<2,1>>, <<1,0>>}
Plus(x,y) == <<x[1]+y[1], x[2]+y[2]>>
RECURSIVE Total(_)
Total(rs) == IF rs = <<>> THEN <<0,0>> ELSE Plus(Head(rs), Total(Tail(rs)))

CONSTANT Policy
VARIABLES records, phase, closed
vars == <<records, phase, closed>>
Init == /\ records = <<>> /\ phase = "idle" /\ closed = 0

Fits(r) ==
    LET used == Total(records)
    IN /\ (Policy = "timeOnly" \/
           (used[1] < Limit[1] /\ used[1]+r[1] <= Limit[1]))
       /\ (Policy = "costOnly" \/
           (used[2] < Limit[2] /\ used[2]+r[2] <= Limit[2]))

Reserve ==
    /\ Len(records) < 3  \* finite depth even for deliberately broken policies
    /\ \E r \in Requests :
          /\ phase = "idle" \/
             (Policy = "retryUnknown" /\ phase = "unknown" /\
              records[Len(records)][2] > 0 /\ r[2] > 0)
          /\ Fits(r)
          /\ records' = Append(records,r)
    /\ phase' = "reserved" /\ UNCHANGED closed

\* Lost acknowledgement and process interruption both require reconciliation.
Advance ==
    /\ phase' \in CASE phase = "reserved" -> {"unknown", "running", "ended"}
                   [] phase = "unknown" -> {"running", "ended"}
                   [] phase = "running" -> {"canceling", "unknown", "ended"}
                   [] phase = "canceling" -> {"unknown", "ended"}
                   [] OTHER -> {}
    /\ UNCHANGED <<records,closed>>

\* Only after terminal state, cost and cleanup are verified. No refund.
Settle == /\ phase = "ended" /\ phase' = "idle"
          /\ closed' = closed+1 /\ UNCHANGED records
Next == Reserve \/ Advance \/ Settle \/ UNCHANGED vars
Spec == Init /\ [][Next]_vars

BothLimits == \A i \in 1..2 :
    /\ Total(records)[i] <= Limit[i]
    /\ \A j \in 1..(Len(records)-1) : Total(SubSeq(records,1,j))[i] < Limit[i]
Exclusive == Len(records) = closed + (IF phase = "idle" THEN 0 ELSE 1)

\* Deliberately false reachability claim: the limits allow exact fits.
NoExactFit == Total(records) # Limit
===========================================================================
