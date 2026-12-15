-------------------------- MODULE Advisory --------------------------
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS Naturals, Sequences

CONSTANT Fault
Journeys == {"options", "notifier"}
Inputs == {"A", "B"}
Attempts == [journey : Journeys, before : Inputs, after : Inputs,
             result : {"match", "conflict", "gap"}]

\* One trusted task directory. A gap includes an interrupted attempt.
\* A and B stand for distinguishable snapshots, not revision numbers.
VARIABLES history, saved
Empty == [snapshot |-> "none", status |-> "Incomplete"]
Init == /\ history = <<>>
        /\ saved = [j \in Journeys |-> Empty]

Attempt(a) ==
    /\ Len(history) < 2
    /\ history' = Append(history, a)
    /\ saved' = [saved EXCEPT ![a.journey] =
          IF a.result = "gap" \/ a.before # a.after
          THEN IF Fault = "keepPrevious" THEN @ ELSE Empty
          ELSE [snapshot |-> a.before,
                status |-> IF a.result = "match" THEN "Current" ELSE "Contrary"]]

Next == (\E a \in Attempts : Attempt(a))
        \/ (Len(history) = 2 /\ UNCHANGED <<history, saved>>)
Spec == Init /\ [][Next]_<<history, saved>>

Read(j, now) ==
    IF saved[j] = Empty \/ saved[j].snapshot = now \/ Fault = "ignoreEdit"
    THEN saved[j].status ELSE "Stale"

\* A cue is observable; the agent's actual next action is not.
Remind(j, now, cue) ==
    /\ cue \in {"decision", "implement", "resume"} \/ Fault = "everyPrompt"
    /\ Read(j, now) # "Current"

\* Compare the single saved result with the full attempt history, not
\* just the last run that produced a complete observation.
Check ==
    \A j \in Journeys, now \in Inputs :
        LET runs == SelectSeq(history, LAMBDA a : a.journey = j)
            last == runs[Len(runs)]
            complete == Len(runs) > 0 /\ last.result # "gap" /\ last.before = last.after
            fresh == complete /\ last.after = now
        IN /\ (Read(j, now) = "Incomplete") = ~complete
           /\ (Read(j, now) = "Stale") = (complete /\ ~fresh)
           /\ (Read(j, now) = "Contrary") = (fresh /\ last.result = "conflict")
           /\ \A cue \in {"decision", "implement", "resume", "other"} :
                  Remind(j, now, cue) =
                      (cue # "other" /\ ~(fresh /\ last.result = "match"))
=====================================================================
