--------------------------- MODULE CheckJobTool -----------------------------
EXTENDS CheckoutExecution, Naturals

\* ENG-004. One private selection for both direct CLI consumers.
Workers == {"repository", "models"}
Request == [tool |-> "effective inputs", checkout |-> "candidate"]
Offer(status) ==
    [origin |-> Request, output |-> "selected", known |-> TRUE,
     succeeded |-> status # "failed", present |-> status # "absent"]

VARIABLES status, builds, observed, authorized
vars == <<status, builds, observed, authorized>>

Init ==
    /\ status \in {"ready", "failed", "absent"}
    /\ builds = 0
    /\ observed = [w \in Workers |-> "pending"]
    /\ authorized = {}

Prepare ==
    /\ builds = 0
    /\ builds' = 1
    /\ UNCHANGED <<status, observed, authorized>>

UseCount(n) == n
Identify(value) == value
Observe(w, value) ==
    LET selection == SelectBuild(Request, Offer(status))
        allowed == MayAnswer(Request, selection, Identify(value), Request.checkout)
    IN /\ builds > 0 /\ observed[w] = "pending"
       /\ observed' = [observed EXCEPT ![w] = value]
       /\ authorized' = IF allowed THEN authorized \cup {w} ELSE authorized
       /\ builds' = UseCount(builds)
       /\ UNCHANGED status

Finished == \A w \in Workers : observed[w] # "pending"
Next ==
    \/ Prepare
    \/ \E w \in Workers, v \in {"selected", "other-path", "other-bytes", "missing"} :
           Observe(w, v)
    \/ Finished /\ UNCHANGED vars

OneBuild == builds <= 1
ExactHandoff ==
    authorized = {w \in Workers : status = "ready" /\ observed[w] = "selected"}

BuildAgain(n) == n + 1
IgnoreBytes(value) == IF value = "other-bytes" THEN "selected" ELSE value
=============================================================================
