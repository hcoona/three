-------------------------- MODULE CycleOracle --------------------------
EXTENDS Reconcile, TLC

Emit == IF Done THEN PrintT(<<profile[1], profile[2], phase[1], phase[2], code>>)
        ELSE TRUE

UsePrefix(p) == IF p = "pageError" THEN "other" ELSE Last(p)
StopEarly == AllDone \/ Failed
SecondOnly == phase[2] \in Failures
========================================================================
