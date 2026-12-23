---------------------------- MODULE StageOracle ---------------------------
EXTENDS StageRun, TLC

External == CASE format = "pdf" -> <<"compile">>
              [] format = "svg" -> <<"compile","convert-svg">>
              [] OTHER -> <<"compile","convert-png">>
Exact ==
    /\ Len(calls) <= stop
    /\ \A i \in DOMAIN calls : calls[i] = <<External[i], 4-i>>
    /\ Done = (Len(calls) = stop)
    /\ Done => answer = <<problem, IF problem = "ok" THEN "complete" ELSE policy,
                           keep, problem = "ok">>
Returns == <>Done
Bit(v) == IF v THEN 1 ELSE 0
Emit == IF Done THEN PrintT(<<format, problem, stop, policy, Bit(keep), calls,
                 <<answer[1], answer[2], Bit(answer[3]), Bit(answer[4])>>>>) ELSE TRUE

Renew(spent) == 3
Continue(reason) == FALSE
Leak(reason) == TRUE
Discard(enabled) == FALSE
=============================================================================
