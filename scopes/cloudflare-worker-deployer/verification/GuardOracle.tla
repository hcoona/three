---------------------------- MODULE GuardOracle ----------------------------
EXTENDS MutationGuard, TLC

VARIABLES plan, i
all == <<vars, plan, i>>
Repeat(e, n) == [k \in 1..n |-> e]
Probe == <<"read", "write", "read">>
Failures == {<<"write", "start", bad>> \o Probe : bad \in {"wrong", "redirect", "failed"}}
\* Write A starts, then B is dispatched. A trips the guard before B starts.
Late == {<<"write", "start", "write", bad, "start">> \o Probe : bad \in {"redirect", "failed"}}
Plans == Failures \cup Late \cup {
    Repeat("write", 12) \o Probe,
    <<"write">> \o Repeat("start", 12) \o <<"read", "start">> \o Probe,
    Repeat("write", 12) \o Repeat("start", 12) \o <<"read">>
}
Start == Init /\ plan \in Plans /\ i = 1
Advance == /\ i <= Len(plan) /\ Handle(plan[i])
           /\ UNCHANGED plan /\ i' = i + 1
Oracle == Start /\ [][Advance]_all /\ WF_all(Advance)
Complete == <>(i > Len(plan))
Refines == Spec
Emit == IF i <= Len(plan)
        THEN PrintT(<<plan, i, IF Allowed(plan[i]) THEN 1 ELSE 0>>)
        ELSE TRUE
Extra(n) == n <= Limit
Reopen == TRUE
=============================================================================
