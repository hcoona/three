-------------------------- MODULE ReloadOracle -----------------------------
EXTENDS ReloadProtocol, TLC

\* Schedule two writes around one in-flight refresh. Only these four
\* input fields reach the runner. The expected events stay with the test.
VARIABLES plan, cut, outage, polls, events
allVars == <<vars, plan, cut, outage, polls, events>>
Start ==
    /\ Init
    /\ plan \in [1..2 -> {"A", "B"}]
    /\ cut \in {"before", "poll", "lookup", "open"}
    /\ outage \in {"none", "poll", "arm", "both"}
    /\ outage \in {"arm", "both"} => cut \in {"before", "poll"}
    /\ polls = 0 /\ events = <<>>

WriteDue ==
    \/ mutations = 0 /\ phase = "watch"
    \/ mutations = 1 /\
       CASE cut = "before" -> phase = "watch"
         [] cut = "poll" -> phase = "deliver"
         [] cut = "lookup" -> phase = "open"
         [] cut = "open" -> phase = "notify"
FailureDue ==
    /\ phase \notin failures
    /\ \/ phase = "watch" /\ polls = 0 /\ outage \in {"poll", "both"}
       \/ phase = "arm" /\ ~tok[2].created /\ outage \in {"arm", "both"}

\* Record the revision at the response boundary, not when the callback
\* later uses it. Dispatch reports the raw monitor value even on a repeat.
Revision == IF fault = "transport" THEN "error" ELSE ToString(mutations)
Observed ==
    CASE phase = "watch" -> <<"poll:" \o Revision>>
      [] phase = "arm" -> <<"arm:" \o Revision>>
      [] phase = "lookup" -> <<"lookup:" \o Revision>>
      [] phase = "open" -> <<"open:" \o Revision>>
      [] phase = "notify" ->
          <<"sample:" \o history[Len(history)].value>> \o
          (IF calls' = calls THEN <<>> ELSE <<"notify:" \o Entries'[Len(calls')]>>)
      [] OTHER -> <<>>

Finished == polls = 2 /\ phase \in {"watch", "quiet"}
Play ==
    /\ UNCHANGED <<plan, cut, outage>>
    /\ IF Finished THEN UNCHANGED <<vars, polls, events>>
       ELSE IF WriteDue
       THEN /\ Write(plan[mutations+1])
            /\ events' = Append(events, "write:" \o plan[mutations+1])
            /\ UNCHANGED polls
       ELSE IF FailureDue
       THEN /\ Interrupt /\ UNCHANGED <<polls, events>>
       ELSE /\ Step
            /\ polls' = IF phase = "watch" /\ fault = "none" THEN polls+1 ELSE polls
            /\ events' = events \o Observed

Oracle == Start /\ [][Play]_allVars /\ WF_allVars(Play)
FollowsProtocol == [][Next]_vars
Completion == <>Finished
Complete == Finished => mutations = 2 /\ pending = {} /\ ~Service!Behind /\ ~Service!Owed
Emit == Finished => PrintT(<<plan[1], plan[2], cut, outage>> \o events)
=============================================================================
