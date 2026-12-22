--------------------------- MODULE PartDelivery ---------------------------
EXTENDS Naturals

\* FR-019/022: one uncancelled two-part event, no crash or lost response.
\* 0 means no rejection. Otherwise the server rejects that part.
CONSTANT Fault
ASSUME Fault \in {"none", "restore", "drop"}
VARIABLES reject, attempts, confirmed, file, code
vars == <<reject, attempts, confirmed, file, code>>

Init == /\ reject \in 0..2 /\ attempts = 0 /\ confirmed = 0
        /\ file = "ready" /\ code = 2
Claim == /\ file = "ready" /\ code = 2
         /\ file' = "working"
         /\ UNCHANGED <<reject, attempts, confirmed, code>>
Send ==
    /\ file = "working" /\ attempts = confirmed /\ attempts < 2
    /\ attempts' = attempts + 1
    /\ confirmed' = IF attempts' = reject THEN confirmed ELSE attempts'
    /\ UNCHANGED <<file, reject, code>>
Settle ==
    /\ file = "working" /\ (confirmed < attempts \/ confirmed = 2)
    /\ code' = IF confirmed = 2 THEN 0 ELSE 1
    /\ file' = IF (confirmed = 0 /\ Fault # "drop")
                   \/ (confirmed = 1 /\ Fault = "restore")
               THEN "ready" ELSE "absent"
    /\ UNCHANGED <<reject, attempts, confirmed>>
Step == Claim \/ Send \/ Settle
Next == Step \/ (code # 2 /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Step)

Outcome == code # 2 =>
    /\ code = (IF reject = 0 THEN 0 ELSE 1)
    /\ attempts = (IF reject = 1 THEN 1 ELSE 2)
    /\ (file = "ready") = (reject = 1)
    /\ (file = "absent") = (reject # 1)
Returns == <>(code # 2)
=============================================================================
