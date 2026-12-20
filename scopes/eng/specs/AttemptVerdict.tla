------------------------- MODULE AttemptVerdict ---------------------------
EXTENDS CIProtocol

\* ENG-013. One current, closed job. Use the shared per-case protocol,
\* including the separate process inventory, not a new native runner.
Know(r) == r.complete
Keep(s) == s
Decide(r,rows) ==
    LET summaries == {Keep(s) : s \in Summaries(r,rows)}
        answer == Assess([r EXCEPT !.complete = Know(r)],summaries)
    IN <<answer.scopeKnown, answer.passed, answer.failures # {},
         ~answer.scopeKnown \/ answer.gaps # {}>>
AssessClosed ==
    /\ prepared = <<>> /\ published = <<>> /\ Closed(Pending)
    /\ prepared' = <<live,Decide(live,received)>>
    /\ UNCHANGED <<scenario,live,received,published>>

\* The input does not change within the CLI. The caller must still test
\* the live request before using the answer (AssessmentHandoff).
Advance == Collect \/ AssessClosed \/ Use \/ Done
Protocol == Init /\ [][Advance]_vars /\ WF_vars(Advance)
===========================================================================
