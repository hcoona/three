-------------------------- MODULE DotnetOracle -----------------------------
EXTENDS DotnetTarget, TLC

Cases == {"mtp","vstest","failed","absent","both","interrupted","badLog","launch",
          "tool","host","checkout","project","framework","runner","payload",
          "listing","discovery","execution","marker","report","helper"}
Ticket == [known |-> TRUE, attempt |-> "current", candidate |-> "commit",
           inputs |-> <<"tests","sdk","eng","project","rows">>]
Target == [assembly |-> "net11/Tests.dll", digest |-> "eleven",
           framework |-> "net11", runner |-> "vstest", cases |-> {"Read"}]
Other == [Target EXCEPT !.assembly = "net10/Tests.dll", !.digest = "ten",
                         !.framework = "net10"]
Actual(k) ==
    CASE k = "execution" -> Other
      [] k = "runner" -> [Target EXCEPT !.runner = "mtp"]
      [] k = "framework" -> [Target EXCEPT !.framework = "net10"]
      [] k = "payload" -> [Target EXCEPT !.digest = "old"]
      [] OTHER -> Target
ObserveCase(k) ==
    LET built == IF k = "mtp" THEN [Target EXCEPT !.runner = "mtp"] ELSE Target
    IN [request |-> Ticket, subject |-> IF k = "checkout"
           THEN [Ticket EXCEPT !.candidate = "other"] ELSE Ticket,
        build |-> built, discovery |-> IF k = "discovery" THEN Other ELSE built,
        command |-> IF k = "mtp" THEN built ELSE Actual(k),
        available |-> k \notin {"tool","host","project","listing"},
        tests |-> k # "helper", started |-> k = "marker", report |-> k = "report",
        launch |-> k # "launch", failed |-> k \in {"failed","both","interrupted"},
        interrupted |-> k = "interrupted", drained |-> k # "badLog",
        trx |-> k \notin {"absent","both"}]
Ran == scenario \in {"mtp","vstest","failed","absent","both","interrupted","badLog"}
Failed == scenario \in {"failed","both","interrupted"}
Complete == scenario \in {"mtp","vstest","failed"}
ExactTarget ==
    /\ phase = "running" => Ran
    /\ Done => /\ answer = <<Ran,Failed,Complete>>
               /\ (Ran => seen = Channels)
Eventual == <>Done
Bit(b) == IF b THEN 1 ELSE 0
Emit == IF Done THEN PrintT(<<scenario,Bit(answer[1]),Bit(answer[2]),Bit(answer[3])>>) ELSE TRUE
NamesOnly(built, used) == built.cases = used.cases
ReuseSlot(r) == TRUE
IgnoreStreams(events) == "exit" \in events
==========================================================================
