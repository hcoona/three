--------------------------- MODULE CheckJobTool -----------------------------
EXTENDS CheckoutExecution, Naturals

\* ENG-004. One private selection for both direct CLI consumers.
Workers == {"repository", "models"}
FullConsumers == {"trace", "repository", "models"}
PlanningConsumers == FullConsumers \cup {"plan"}
ExecutionConsumers == PlanningConsumers \cup {"shared execution","isolated execution"}
NodeConsumers == ExecutionConsumers \cup {"node command"}
DotnetConsumers == NodeConsumers \cup {"dotnet target"}
Request == [tool |-> "effective inputs", checkout |-> "candidate"]
Offer(status) ==
    [origin |-> Request, output |-> "selected", known |-> TRUE,
     succeeded |-> status # "failed", present |-> status # "absent"]

VARIABLES status, builds, observed, authorized, recorded
vars == <<status, builds, observed, authorized, recorded>>

Init ==
    /\ status \in {"ready", "failed", "absent"}
    /\ builds = 0
    /\ observed = [w \in Workers |-> "pending"]
    /\ authorized = {}
    /\ recorded = "none"

\* CI-002: an unavailable payload does not erase completion of the process.
RecordExit(code, present) == code
Prepare ==
    /\ builds = 0
    /\ builds' = 1
    /\ recorded' = RecordExit(IF Offer(status).succeeded THEN "zero" ELSE "nonzero",
                              Offer(status).present)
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
       /\ UNCHANGED <<status, recorded>>

Finished == \A w \in Workers : observed[w] # "pending"
Next ==
    \/ Prepare
    \/ \E w \in Workers, v \in {"selected", "other-path", "other-bytes", "missing"} :
           Observe(w, v)
    \/ Finished /\ UNCHANGED vars

OneBuild == builds <= 1
ExactHandoff ==
    authorized = {w \in Workers : status = "ready" /\ observed[w] = "selected"}

ExactExit ==
    recorded = CASE builds = 0 -> "none"
                 [] status = "failed" -> "nonzero"
                 [] OTHER -> "zero"

ForgetAbsent(code, present) == IF present THEN code ELSE "none"
BuildAgain(n) == n + 1
IgnoreBytes(value) == IF value = "other-bytes" THEN "selected" ELSE value
=============================================================================
