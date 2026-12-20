---------------------- MODULE DotnetDeliveryOracle -------------------------
EXTENDS DotnetDelivery, TLC

Cases == {"ok","failed","build","discovery","helper","lost","missing","other",
          "wrongExit","prior","selection","bytes","foreign","partial","both","noTool"}
Ticket(t) == [known |-> TRUE, attempt |-> "one", candidate |-> "current",
              inputs |-> <<t,"assembly","Read">>]
Returned(k,t) ==
    CASE k = "prior" -> [Ticket(t) EXCEPT !.attempt = "zero"]
      [] k = "other" -> Ticket("net11")
      [] k = "selection" -> [Ticket(t) EXCEPT !.inputs[3] = "other case"]
      [] OTHER -> Ticket(t)
Row(kind,t) ==
    LET k == IF t = "net10" \/ (t = "helper" /\ kind = "helper") THEN kind ELSE "ok"
    IN [built |-> k # "build" /\ ~(t = "helper" /\ k = "helper"),
        discovered |-> t # "helper" /\ k # "discovery",
        subject |-> Returned(k,t), bound |-> k # "noTool",
        exited |-> k # "missing", closed |-> k \notin {"lost","wrongExit"},
        bytes |-> k # "bytes", source |-> k # "foreign",
        complete |-> k \notin {"partial","both"},
        failed |-> k \in {"build","discovery","failed","both"} \/ (k = "helper" /\ t = "helper")]
OneDispatch ==
    \A i \in DOMAIN issued : issued[i] = IF sealed[i] THEN plan[i] ELSE "none"
ExactDelivery ==
    Done => /\ verdict[1] = (scenario = "ok")
            /\ (verdict[2] # {}) = (scenario \in {"failed","both","build","discovery","helper"})
            /\ (verdict[3] # {}) = (scenario \notin {"ok","failed"})
            /\ issued[2] = "net11" /\ issued[3] = "none"
            /\ (issued[1] = "net10") = (scenario \notin {"build","discovery"})
Eventual == <>Done
Bit(b) == IF b THEN 1 ELSE 0
Emit == IF Done THEN PrintT(<<scenario,Bit(verdict[1]),Bit(verdict[2] # {}),
          Bit(verdict[3] # {}),Bit(issued[1] = "net10")>>) ELSE TRUE
Retry(i) == 1
TrustExit(t,r) == r.exited
TrustRows(r) == r.complete
StopAfterFailure(rows) == \A i \in DOMAIN rows : ~rows[i].failed
==========================================================================
