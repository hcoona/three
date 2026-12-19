------------------------ MODULE BootstrapOracle -----------------------------
EXTENDS Bootstrap, TLC

\* Repeated calls can revisit any prior input, even after a failed build.
VARIABLES saved, prior, request, event, built, running
Tools == {"A", "B", "private"}
Init ==
    /\ saved = {} /\ prior = {}
    /\ request = "none" /\ event = "none"
    /\ built = FALSE /\ running = "stop"

Call(t, e) ==
    LET r == [tool |-> t, reusable |-> t # "private"]
        result == Acquire(saved, r, e)
    IN /\ e \in IF t \in saved THEN {"ready", "damaged"}
                 ELSE {"ready", "failed", "missing"}
       /\ prior' = saved /\ saved' = result.published
       /\ request' = t /\ event' = e
       /\ built' = result.build /\ running' = result.run
Next == \E t \in Tools, e \in {"ready", "failed", "missing", "damaged"} : Call(t, e)

ExactLaunch ==
    request # "none" =>
        /\ built = (request \notin prior)
        /\ running = IF event = "ready" THEN request ELSE "stop"
        /\ saved = IF event = "ready" /\ request # "private"
                   THEN prior \cup {request} ELSE prior

Keys(s) == CASE s = {} -> "empty" [] s = {"A"} -> "A" [] s = {"B"} -> "B"
                [] OTHER -> "AB"
Emit ==
    request # "none" =>
        PrintT(<<Keys(prior), request, event, IF built THEN 1 ELSE 0, running, Keys(saved)>>)

BuildAlways(s, r) == FALSE
TrustEntry(e) == TRUE
SaveEarly(s, r, ok) == IF r.reusable THEN s \cup {r.tool} ELSE s
UsePath(choice, r) == IF choice = {} THEN "installed" ELSE r.tool
=============================================================================
