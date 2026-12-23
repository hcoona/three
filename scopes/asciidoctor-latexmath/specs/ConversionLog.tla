-------------------------- MODULE ConversionLog -------------------------
EXTENDS Naturals, Sequences

VARIABLES docs, cursor, warm, surveyed, renders, hits, errors, tools, timings, results
vars == <<docs, cursor, warm, surveyed, renders, hits, errors, tools, timings, results>>
Inputs == {"empty", "failure", "single", "pair", "mixed"}
Work(d) == CASE d = "empty" -> <<>>
             [] d = "failure" -> <<"bad">>
             [] d = "single" -> <<"large">>
             [] d = "pair" -> <<"large", "large">>
             [] OTHER -> <<"large", "bad">>

Init ==
    /\ docs \in [1..2 -> Inputs] /\ results = <<>> /\ cursor = 1
    /\ warm = FALSE /\ surveyed = FALSE
    /\ renders = 0 /\ hits = 0 /\ errors = 0 /\ tools = 0 /\ timings = 0

Survey(known) == ~known
Count(ok) == ok
Reset(n) == 0
Bit(b) == IF b THEN 1 ELSE 0
Done == Len(results) = 2
Current == Work(docs[Len(results) + 1])

Observe ==
    /\ ~Done /\ cursor <= Len(Current)
    /\ LET ok == Current[cursor] = "large"
           hit == ok /\ warm
       IN /\ surveyed' = (surveyed \/ ~hit)
          /\ tools' = tools + Bit(~hit /\ Survey(surveyed))
          /\ renders' = renders + Bit(~hit /\ Count(ok))
          /\ hits' = hits + Bit(hit)
          /\ errors' = errors + Bit(~ok)
          /\ warm' = (warm \/ ok)
          /\ timings' = timings + Bit(ok)
    /\ cursor' = cursor + 1
    /\ UNCHANGED <<docs, results>>

Flush ==
    /\ ~Done /\ cursor > Len(Current)
    /\ results' = Append(results, <<renders,hits,errors,tools,timings,Bit(renders+hits > 0)>>)
    /\ cursor' = 1 /\ renders' = Reset(renders) /\ hits' = Reset(hits)
    /\ errors' = 0 /\ tools' = 0 /\ timings' = 0
    /\ UNCHANGED <<docs, warm, surveyed>>

Next == Observe \/ Flush \/ (Done /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)
=============================================================================
