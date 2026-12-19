----------------------------- MODULE PlanOracle ----------------------------
EXTENDS PlanHandoff, TLC, FiniteSets

Units == {"framework","helper","isolated","runtime","command","case","exit"}
Cases == Units \cup {"live","failed","attempt","candidate","payload","failedPartial","extra"}
Before(case) == Units
After(case) ==
    CASE case \in Units -> Units \ {case}
      [] case = "failedPartial" -> Units \ {"framework"}
      [] case = "extra" -> Units \cup {"unrequested"}
      [] OTHER -> Units
Failing(case) == IF case \in {"failed","failedPartial"} THEN {"exit"} ELSE {}
Identity(case) ==
    [candidate |-> IF case = "candidate" THEN "other" ELSE "merge",
     inputs |-> IF case = "payload" THEN "other" ELSE "selected",
     check |-> "plan", known |-> TRUE,
     attempt |-> IF case = "attempt" THEN "other" ELSE "live"]

NoEarlyWork == phase = "open" => seen = {}
Fixed == phase # "open" => sealed = Units
Missing ==
    CASE scenario \in Units -> {scenario}
      [] scenario = "failedPartial" -> {"framework"}
      [] scenario \in {"candidate","attempt","payload"} -> {"plan"}
      [] scenario = "extra" -> {"unrequested"}
      [] OTHER -> {}
ExactCoverage ==
    Done => result = <<Missing,Failing(scenario),scenario = "live">>
Complete == <>Done
Emit == IF Done THEN PrintT(<<scenario,IF result[3] THEN 1 ELSE 0,
                            Cardinality(result[1]),Cardinality(result[2])>>) ELSE TRUE

StartAtOnce(now) == now # "closed"
FromResults(expected,observed) == observed
IgnoreExtra(expected,observed) == {}
TrustTree(current,submitted) == TRUE
=============================================================================
