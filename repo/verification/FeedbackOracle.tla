--------------------------- MODULE FeedbackOracle ------------------------
EXTENDS StopFeedback, TLC

First == [start |-> TRUE, stamp |-> "A",fresh |-> TRUE]
Resume == [First EXCEPT !.stamp = "B", !.fresh = FALSE]
StopAt(v) ==
    [start |-> FALSE, stamp |-> v, turn |-> "", explicit |-> FALSE,
     eligible |-> TRUE,active |-> FALSE,matched |-> FALSE,
     passed |-> FALSE,reviewed |-> FALSE]
B == StopAt("B")
C == StopAt("C")
Pinned == [B EXCEPT !.explicit = TRUE, !.matched = TRUE, !.passed = TRUE]
Hist == [idle |-> <<First,StopAt("A")>>,
         existing |-> <<First,StopAt("A"),B>>,
         commit |-> <<First,B>>, message |-> <<First,B>>,
         index |-> <<First,B>>, untracked |-> <<First,B>>,
         duplicate |-> <<First,B,B,C,B>>,
         resumed |-> <<First,Resume,B>>,
         missing |-> <<Resume,B,C>>,
         hidden |-> <<First,StopAt("unknown")>>,
         active |-> <<First,B,[C EXCEPT !.active = TRUE]>>,
         cancelled |-> <<First,[B EXCEPT !.eligible = FALSE]>>,
         sameTurn |-> <<First,[B EXCEPT !.turn = "1"],[C EXCEPT !.turn = "1"],
                       [C EXCEPT !.turn = "2"]>>,
         review |-> <<First,Pinned>>,
         recorded |-> <<First,[Pinned EXCEPT !.reviewed = TRUE]>>]
Examples == DOMAIN Hist
Input(s) == Hist[s]
Expected(s) ==
    CASE s = "existing" -> <<0,1>>
      [] s \in {"missing","active"} -> <<1,0>>
      [] s = "duplicate" -> <<1,0,1,0>>
      [] s = "sameTurn" -> <<1,0,1>>
      [] s \in {"idle","cancelled","recorded"} -> <<0>>
      [] OTHER -> <<1>>
ExactFeedback == Done => replies = Expected(scenario)
Terminates == <>Done
Emit == IF Done THEN PrintT(<<scenario,replies>>) ELSE TRUE
Reset(old,e) == e.stamp
EvenActive(e) == e.eligible
Again(seen,value) == TRUE
SkipCommit(initial,e) == FALSE
===========================================================================
