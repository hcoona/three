-------------------------- MODULE WorkerOracle -----------------------------
EXTENDS WorkerBatch, TLC

Cases == {"ok","failure","early","stale","case","launch","cancel","drain",
          "finishExit","mixed","collection","interpreter"}
\* Only one worker varies. A failed neighbor is a separate finding.
Observe(kind,w) ==
    LET subject == w = "independent"
    IN [bound |-> ~subject \/ kind \notin {"stale","collection","interpreter"},
        closed |-> ~subject \/ kind \notin {"early","finishExit","mixed","launch","cancel"},
        exited |-> ~subject \/ kind # "launch",
        drained |-> ~subject \/ kind # "drain",
        complete |-> ~subject \/ kind # "case",
        failure |-> (w = "regular" /\ kind \in {"failure","mixed"})
                    \/ (subject /\ kind \in {"cancel","finishExit"})]

ExpectedFailures == CASE scenario \in {"failure","mixed"} -> {"regular"}
                      [] scenario \in {"cancel","finishExit"} -> {"independent"}
                      [] OTHER -> {}
ExpectedGaps == IF scenario \in {"ok","failure"} THEN {} ELSE {"independent"}
Isolation ==
    /\ Cardinality(running) <= 2
    /\ "models" \in running \cup finished => {"regular","independent"} \subseteq finished
    /\ running # {} => bound
ExactBatch ==
    Done => /\ finished = Slots
            /\ answer = <<ExpectedFailures, ExpectedGaps, scenario = "ok">>
Progress == <>Done
Emit == IF Done THEN PrintT(<<scenario,Cardinality(answer[1]),Cardinality(answer[2]),
                               IF answer[3] THEN 1 ELSE 0>>) ELSE TRUE
IgnoreTicket(row) == TRUE
IgnoreFinish(row) == TRUE
UsePartial(done) == done # {}
RunTogether(w,done) == TRUE
RegularFirst(w,done) == w # "models" \/ "regular" \in done
=============================================================================
