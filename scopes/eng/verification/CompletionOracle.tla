----------------------- MODULE CompletionOracle --------------------------
EXTENDS CompletionEvidence, TLC
VARIABLES example, phase, live, read, answer
vars == <<example,phase,live,read,answer>>
Examples == {"recorded","missing","retry","edit","newHead","wrongBase",
             "parents","tree","bytes","exit","receipt","noReview",
             "reviewPair","reviewHash","open","failure","gap","both"}
Order == [known |-> TRUE, attempt |-> "first"]
First == [order |-> Order, clean |-> TRUE]
Init ==
    /\ example \in Examples /\ phase = "waiting"
    /\ live = First /\ read = <<>> /\ answer = <<>>

Observe ==
    LET fail == example \in {"failure","both"}
        gap == example \in {"gap","both"}
    IN /\ phase = "waiting" /\ phase' = "read"
       /\ read' = [subject |-> Order, passed |-> ~(fail \/ gap),
                   failure |-> fail, gap |-> gap]
       /\ UNCHANGED <<example,live,answer>>
Advance ==
    /\ phase = "read" /\ live = First /\ example \in {"edit","retry"}
    /\ live' = IF example = "edit" THEN [live EXCEPT !.clean = FALSE]
               ELSE [live EXCEPT !.order.attempt = "second"]
    /\ UNCHANGED <<example,phase,read,answer>>

Present ==
    LET p == [wanted |-> live.order, report |-> read, selected |-> example # "missing",
              clean |-> live.clean, current |-> example \notin {"newHead","wrongBase"},
              merge |-> example \notin {"tree","parents"}, bytes |-> example # "bytes",
              receipt |-> example # "receipt", exit |-> example # "exit",
              review |-> example # "noReview", concerns |-> example = "open",
              reviewPair |-> example # "reviewPair", reviewDigest |-> example # "reviewHash"]
    IN /\ phase = "read" /\ answer' = Describe(p) /\ phase' = "done"
       /\ UNCHANGED <<example,live,read>>
Done == phase = "done"
Next == Observe \/ Advance \/ Present \/ (Done /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)
Eventually == <>Done

ExpectedJob ==
    CASE example = "missing" -> "missing"
      [] example \in {"bytes","exit","receipt"} -> "unavailable"
      [] live # First \/ example \in {"newHead","wrongBase","tree","parents"} -> "stale"
      [] OTHER -> "matched"
ExpectedReview ==
    CASE ExpectedJob # "matched" -> "unbound"
      [] example = "noReview" -> "missing"
      [] example = "open" -> "open"
      [] example \in {"reviewPair","reviewHash"} -> "stale"
      [] OTHER -> "referenced"
ExactStatus ==
    Done =>
        /\ answer.job = ExpectedJob /\ answer.review = ExpectedReview
        /\ answer.quiet = (example \in {"recorded","edit","retry"} /\ live = First)
        /\ answer.failure = (example \in {"failure","both"})
        /\ answer.gap = (example \in {"gap","both"})
Bit(b) == IF b THEN 1 ELSE 0
Emit == IF Done THEN PrintT(<<example,Bit(live # First),answer.job,answer.review,
                             Bit(answer.quiet),Bit(answer.failure),Bit(answer.gap)>>)
        ELSE TRUE
Ignore(p) == TRUE
AcceptExit(p) == p.exit
TrustPair(p) == p.reviewPair
===========================================================================
