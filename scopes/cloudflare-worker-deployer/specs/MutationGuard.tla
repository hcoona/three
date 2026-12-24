--------------------------- MODULE MutationGuard ----------------------------
EXTENDS Naturals, Sequences

\* DEP-005: one installed guard, fixed origin, approved dispatch or stop.
\* A retry can start without being dispatched again. Only mutation starts
\* count. Probes are API reads; an invalid request is never forwarded.
Limit == 12
VARIABLES sends, starts, stopped
vars == <<sends, starts, stopped>>
Init == sends = 0 /\ starts = 0 /\ stopped = FALSE
Open == ~stopped
Room(n) == n < Limit
Allowed(e) == Open /\ CASE e = "write" -> Room(sends)
                        [] e = "start" -> Room(starts)
                        [] OTHER -> e = "read"

Handle(e) ==
    /\ e # "start" \/ sends > 0
    /\ IF Allowed(e)
       THEN /\ sends' = IF e = "write" THEN sends + 1 ELSE sends
            /\ starts' = IF e = "start" THEN starts + 1 ELSE starts
            /\ UNCHANGED stopped
       ELSE /\ stopped' = TRUE /\ UNCHANGED <<sends, starts>>
Next == \E e \in {"write", "start", "read", "wrong", "redirect", "failed"} : Handle(e)
Spec == Init /\ [][Next]_vars
Bounded == sends <= Limit /\ starts <= Limit
Sticky == [][stopped => UNCHANGED vars]_vars
=============================================================================
