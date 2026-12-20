--------------------------- MODULE HandoffOracle --------------------------
EXTENDS AssessmentHandoff, TLC

Cases == {"pass","fail","gap","both","noTool","lost","lostFailure","wrongExit",
          "stale","body","order","damaged","retry","candidate","history","commits","payload","publish"}
ChangeCases == {"retry","candidate","history","commits","payload"}
FailureCases == {"fail","both","lostFailure"}
Order == [candidate |-> "one",attempt |-> "run",history |-> TRUE,
          commits |-> {"A"},payload |-> "selected"]
After(s) ==
    CASE s = "retry" -> [Order EXCEPT !.attempt = "later"]
      [] s = "candidate" -> [Order EXCEPT !.candidate = "two"]
      [] s = "history" -> [Order EXCEPT !.history = FALSE]
      [] s = "commits" -> [Order EXCEPT !.commits = {"A","B"}]
      [] s = "payload" -> [Order EXCEPT !.payload = "other"]
      [] OTHER -> Order
Data(s) ==
    LET failures == s \in FailureCases
        gaps == s \in {"gap","both"}
    IN [order |-> Order, later |-> After(s), launch |-> s # "noTool",
        failure |-> failures, gap |-> gaps, pass |-> Success(TRUE,
          IF failures THEN {1} ELSE {}, IF gaps THEN {1} ELSE {}),
        received |-> s \notin {"lost","lostFailure","noTool"},
        receipt |-> s \notin {"stale","body","order","damaged"},
        exit |-> s # "wrongExit", published |-> s # "publish"]
Changed == live # Order
ExpectedGap ==
    Changed \/ scenario \notin ({"pass","fail"} \cup ChangeCases)
SingleUse == calls <= 1
ExactUse ==
    Done => result = <<~ExpectedGap /\ scenario \notin FailureCases,
                       scenario \in FailureCases,ExpectedGap>>
Eventual == <>Done
Bit(b) == IF b THEN 1 ELSE 0
Emit == IF Done THEN PrintT(<<scenario,Bit(Changed),calls,
          Bit(result[1]),Bit(result[2]),Bit(result[3])>>) ELSE TRUE
UseOld(a,b) == TRUE
TrustReply(r) == r.received
IgnoreFile(r) == TRUE
RepeatLost(received) == IF received THEN "returned" ELSE "ready"
===========================================================================
