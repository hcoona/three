-------------------------- MODULE WindowOracle ---------------------------
EXTENDS NativeWindow, TLC

Cases == {"ready", "nativeFailure", "lost", "both",
          "collection", "unavailable", "diagnostic", "noThread", "solo", "loose",
          "rubyFailure", "rubyGap"}
Observed(k) ==
    [workspace |-> k \notin {"solo", "loose"},
     node |-> k # "solo",
     child |-> k \notin {"collection", "unavailable", "diagnostic"},
     send |-> k \notin {"collection", "unavailable", "diagnostic", "noThread"},
     fail |-> CASE k = "nativeFailure" -> {"dotnet"}
                [] k = "both" -> {"shared", "node"}
                [] k = "rubyFailure" -> {"ruby"}
                [] k = "collection" -> {"shared"}
                [] k = "diagnostic" -> {"shared", "dotnet"}
                [] k = "noThread" -> {"shared", "node"}
                [] OTHER -> {},
     missing |-> CASE k = "both" -> {"shared", "dotnet"}
                   [] k = "rubyGap" -> {"ruby"}
                   [] k \in {"lost", "collection", "unavailable", "diagnostic", "noThread", "rubyFailure"} -> {"shared"}
                   [] OTHER -> {}]

Schedule ==
    IF facts.send /\ facts.workspace
    THEN <<"start", "send", "dotnet", "node", "ruby", "shared", "isolated", "bind">>
    ELSE (IF facts.child THEN <<"start", IF facts.send THEN "send" ELSE "reap">>
          ELSE <<>>)
         \o <<"shared", "isolated", "dotnet", IF facts.node THEN "node" ELSE "noNode", "ruby", "bind">>
ExactWindow ==
    /\ calls = SubSeq(Schedule, 1, Len(calls))
    /\ (wire = "closed" => drained = facts.send)
    /\ (native = "closed" => \E i \in DOMAIN calls : calls[i] = "ruby")
    /\ (isolated => wire = "closed")
    /\ (bound => /\ calls = Schedule /\ native = "closed"
                 /\ failed = facts.fail /\ gaps = facts.missing)
Complete == <>bound
Bit(b) == IF b THEN 1 ELSE 0
Emit == IF bound THEN PrintT(<<profile, calls, Bit("shared" \in failed),
            Bit("dotnet" \in failed), Bit("node" \in failed),
            Bit("shared" \in gaps), Bit("dotnet" \in gaps),
            Bit("ruby" \in failed), Bit("ruby" \in gaps)>>) ELSE TRUE

Retry == IF facts.send /\ "shared" \in facts.missing THEN "new" ELSE "closed"
AlwaysOverlap == TRUE
RequireWorkspace == facts.workspace
BeforeDrain == \/ wire = "unavailable"
               \/ (wire = "returned" /\ ~facts.workspace)
               \/ (wire \in {"running", "returned"} /\ native = "closed")
EarlyIsolation == wire \in {"returned", "closed"}
SkipFallback == isolated
CloseAtNode == "closed"
===========================================================================
