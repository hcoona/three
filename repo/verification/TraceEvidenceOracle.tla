------------------------ MODULE TraceEvidenceOracle -------------------------
EXTENDS TraceEvidence, TLC

\* Two requirements with one local name and two cross-owner obligations.
A == <<"A","SHOW-001","test">>
B == <<"B","SHOW-001","manual">>
D == <<"A","ADR-0001","Test">>
E == <<"B","ADR-0001","Review">>
Expected == {A,B,D,E}
VARIABLES shape, exit, status
Init ==
    /\ shape \in {"full","reverse","missingManual","missingReview",
                  "unqualified","different","duplicate","empty","guide","evidence",
                  "paired","missingSuite","ineligible","misplaced"}
    /\ exit \in {0,1}
    /\ status \in {"ok","incomplete","failed"}
Next == UNCHANGED <<shape,exit,status>>
Rows ==
    CASE shape \in {"full","guide","evidence","paired","missingSuite","ineligible","misplaced"} -> <<A,B,D,E>>
      [] shape = "reverse" -> <<E,D,B,A>>
      [] shape = "missingManual" -> <<A,D,E>>
      [] shape = "missingReview" -> <<A,B,D>>
      [] shape = "unqualified" -> <<A,A,D,E>>
      [] shape = "different" -> <<A,B,D,<<"B","ADR-0001","Test">>>>
      [] shape = "duplicate" -> <<A,B,D,E,E>>
      [] OTHER -> <<>>
Observed == [suite |-> IF shape = "paired" THEN "B" ELSE "A", parent |-> "A"]
DirectA == IF shape = "misplaced" THEN "other" ELSE "repo/tests"
Suites ==
    [direct |-> [s \in IF shape = "missingSuite" THEN {"B"} ELSE {"A","B"} |->
                        IF s = "A" THEN DirectA ELSE "scopes/B/tests"],
     eligible |-> IF shape = "ineligible" THEN {} ELSE {DirectA},
     prefix |-> "repo/tests"]
Projection == CASE shape = "guide" -> [Observed EXCEPT !.parent = "B"]
                [] shape = "evidence" -> [Observed EXCEPT !.suite = "B"]
                [] OTHER -> Observed
Accepted == Admit(Expected, Rows, exit, status, Projection, Observed, Suites)
ExactEvidence == Accepted <=> (exit = 0 /\ status = "ok" /\ shape \in {"full","reverse"})
Emit == PrintT(<<shape,exit,status,IF Accepted THEN 1 ELSE 0>>)

IgnoreReview(expected,rows) == Values(rows) \ {E} = expected \ {E}
IgnoreCount(expected,rows) == Values(rows) = expected
TrustProjection(links,observed) == TRUE
TrustOwnerAlone(owner,suites) == TRUE
IgnoreExit(code,state) == state = "ok"
=============================================================================
