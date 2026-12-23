----------------------------- MODULE StageRun -----------------------------
EXTENDS RenderDecisions

\* A bounded cache miss. Distinguish a failed process from budget expiry.
VARIABLES format, problem, stop, policy, keep, calls, answer
vars == <<format, problem, stop, policy, keep, calls, answer>>
plan == Stages(format)

Init ==
    /\ format \in {"pdf","svg","png"}
    /\ problem \in {"ok","exit","timeout"}
    /\ stop \in DOMAIN plan
    /\ policy \in {"abort","log"}
    /\ keep \in BOOLEAN
    /\ problem = "ok" => (stop = Len(plan) /\ policy = "abort" /\ ~keep)
    /\ calls = <<>>
    /\ answer = <<>>

Allowance(spent) == 3 - spent
StopOnFailure(reason) == reason # "ok"
Output(reason) == reason = "ok"
Save(enabled) == enabled

RunStage ==
    LET i == Len(calls) + 1
        remaining == Allowance(Len(calls))
        spent == IF i = stop /\ problem = "timeout" THEN remaining ELSE 1
        reason == CASE spent >= remaining -> "timeout"
                    [] i = stop -> problem
                    [] OTHER -> "ok"
        finish == StopOnFailure(reason) \/ i = Len(plan)
        flow == IF reason = "ok" THEN "complete" ELSE policy
    IN  /\ answer = <<>> /\ i \in DOMAIN plan
        /\ calls' = Append(calls, <<plan[i], remaining>>)
        /\ answer' = IF finish THEN <<reason, flow, Save(keep), Output(reason)>> ELSE <<>>
        /\ UNCHANGED <<format, problem, stop, policy, keep>>

Done == answer # <<>>
Next == RunStage \/ (Done /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)
=============================================================================
