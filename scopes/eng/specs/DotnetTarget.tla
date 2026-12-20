-------------------------- MODULE DotnetTarget -----------------------------
EXTENDS WorkerHandoff

\* ENG-012. One inner build. Discovery and the native test launch must
\* both refer to that output, even when two targets list identical rows.
CONSTANTS Examples, Observation(_)
VARIABLES scenario, phase, seen, answer
state == <<scenario, phase, seen, answer>>
input == Observation(scenario)
Channels == {"stdout","stderr","exit"}
Init ==
    /\ scenario \in Examples /\ phase = "initial"
    /\ seen = {} /\ answer = <<>>
SameTarget(built, used) == built = used
Vacant(r) == ~r.started /\ ~r.report
CanLaunch(r) ==
    /\ Identity(r.request, r)
    /\ SameTarget(r.build, r.discovery)
    /\ SameTarget(r.build, r.command)
    /\ r.tests /\ r.available /\ Vacant(r)
Reserve ==
    /\ phase = "initial"
    /\ phase' = IF CanLaunch(input) THEN "reserved" ELSE "refused"
    /\ UNCHANGED <<scenario, seen, answer>>
Start ==
    /\ phase = "reserved"
    /\ phase' = IF input.launch THEN "running" ELSE "unavailable"
    /\ UNCHANGED <<scenario, seen, answer>>
Observe ==
    /\ phase = "running"
    /\ \E event \in Channels \ seen : seen' = seen \cup {event}
    /\ UNCHANGED <<scenario, phase, answer>>
Ready(events) == events = Channels
Publish ==
    LET ran == phase = "running"
        complete == ran /\ input.drained /\ input.trx /\ ~input.interrupted
    IN /\ (ran /\ Ready(seen)) \/ phase \in {"refused","unavailable"}
       /\ answer' = <<ran, ran /\ input.failed, complete>>
       /\ phase' = "done"
       /\ UNCHANGED <<scenario, seen>>
Done == phase = "done"
Next == Reserve \/ Start \/ Observe \/ Publish \/ (Done /\ UNCHANGED state)
Spec == Init /\ [][Next]_state /\ WF_state(Next)
==========================================================================
