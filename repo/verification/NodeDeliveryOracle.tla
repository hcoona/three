------------------------ MODULE NodeDeliveryOracle -------------------------
EXTENDS NodeDelivery, TLC

Examples == {"ok","failed","stale","candidate","runtime","member","operation",
             "selection","duplicate","missing","lost","wrongExit","changed","both","noTool"}
Ticket(step) == [known |-> TRUE, attempt |-> "current", candidate |-> "commit",
                 inputs |-> <<"24","renderer",step,"cases">>]
Submitted(k,step) ==
    CASE k = "stale" -> [Ticket(step) EXCEPT !.attempt = "prior"]
      [] k = "candidate" -> [Ticket(step) EXCEPT !.candidate = "same tree"]
      [] k = "runtime" -> [Ticket(step) EXCEPT !.inputs[1] = "22"]
      [] k = "member" -> [Ticket(step) EXCEPT !.inputs[2] = "peer"]
      [] k = "operation" -> [Ticket(step) EXCEPT !.inputs[3] = "lint"]
      [] k = "selection" -> [Ticket(step) EXCEPT !.inputs[4] = "other"]
      [] OTHER -> Ticket(step)
Response(k,step) ==
    LET kind == IF step = "test" THEN k ELSE "ok"
    IN [step |-> step, subject |-> Submitted(kind,step),
        failed |-> kind \in {"failed","both"},
        exited |-> kind # "missing", bound |-> kind # "noTool",
        closed |-> kind \notin {"lost","wrongExit","duplicate"},
        output |-> kind \notin {"changed","both"}]
NoReplay == called = SubSeq(<<"test","build">>,1,Len(called))
ExactDelivery ==
    Done => /\ result[1] = (scenario = "ok")
            /\ result[2] = (IF scenario \in {"failed","both"} THEN {1} ELSE {})
            /\ result[3] = (IF scenario \in {"ok","failed"} THEN {} ELSE {1})
Eventual == <>Done
Bit(b) == IF b THEN 1 ELSE 0
Emit == IF Done THEN PrintT(<<scenario,Bit(result[1]),Bit(1 \in result[2]),Bit(1 \in result[3])>>) ELSE TRUE
StopOnFailure(rows) == \A i \in DOMAIN rows : ~rows[i].failed
Repeat(i,steps) == steps[1]
AnyTicket(r) == TRUE
IgnoreReplacement(r) == TRUE
==========================================================================
