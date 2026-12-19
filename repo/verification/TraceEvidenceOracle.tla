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
                  "unqualified","different","duplicate","empty"}
    /\ exit \in {0,1}
    /\ status \in {"ok","incomplete","failed"}
Next == UNCHANGED <<shape,exit,status>>
Rows ==
    CASE shape = "full" -> <<A,B,D,E>>
      [] shape = "reverse" -> <<E,D,B,A>>
      [] shape = "missingManual" -> <<A,D,E>>
      [] shape = "missingReview" -> <<A,B,D>>
      [] shape = "unqualified" -> <<A,A,D,E>>
      [] shape = "different" -> <<A,B,D,<<"B","ADR-0001","Test">>>>
      [] shape = "duplicate" -> <<A,B,D,E,E>>
      [] OTHER -> <<>>
Accepted == Admit(Expected, Rows, exit, status)
ExactEvidence == Accepted <=> (exit = 0 /\ status = "ok" /\ shape \in {"full","reverse"})
Emit == PrintT(<<shape,exit,status,IF Accepted THEN 1 ELSE 0>>)

IgnoreReview(expected,rows) == Values(rows) \ {E} = expected \ {E}
IgnoreCount(expected,rows) == Values(rows) = expected
IgnoreExit(code,state) == state = "ok"
=============================================================================
