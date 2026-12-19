--------------------------- MODULE NodeOracle -----------------------------
EXTENDS NodeStep, TLC

Examples == {"lint","build","delivery","types","plain","test","failed","noOutput",
             "failedMissing","badLog","runtime","pnpm","manifest","listing","checkout","tool","launch"}
Problem(k) ==
    [tool |-> k # "tool", checkout |-> k # "checkout",
     runtime |-> k \notin {"runtime","pnpm"},
     discovery |-> k \notin {"listing","manifest"}, launch |-> k # "launch",
     failed |-> k \in {"failed","failedMissing"}, drained |-> k # "badLog",
     needsOutput |-> k \in {"test","types","failed","noOutput","failedMissing"},
     output |-> k \in {"test","types","failed"}]
Ran == scenario \notin {"runtime","pnpm","manifest","listing","checkout","tool","launch"}
Failed == scenario \in {"failed","failedMissing"}
Complete == scenario \in {"lint","build","delivery","types","plain","test","failed"}
ExactStep ==
    /\ Done => reply = <<Ran,Failed,Complete>>
    /\ phase = "captured" => received = {"exit","out","err"}
    /\ received # {} => Ran
Eventual == <>Done
Bit(b) == IF b THEN 1 ELSE 0
Emit == IF Done THEN PrintT(<<scenario,Bit(reply[1]),Bit(reply[2]),Bit(reply[3])>>) ELSE TRUE
TrustRuntime(r) == r.tool /\ r.discovery /\ r.checkout
TrustList(r) == r.tool /\ r.runtime /\ r.checkout
ExitFirst(seen) == "exit" \in seen
AnyOutput(r) == TRUE
==========================================================================
