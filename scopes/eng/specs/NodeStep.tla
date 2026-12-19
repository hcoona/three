---------------------------- MODULE NodeStep -----------------------------
EXTENDS WorkerHandoff

\* ENG-011. One sealed step. A failed observation also closes a channel.
CONSTANTS Cases, Inputs(_)
VARIABLES scenario, phase, received, reply
state == <<scenario,phase,received,reply>>
request == Inputs(scenario)
Channels == {"out","err","exit"}
Init ==
    /\ scenario \in Cases
    /\ phase = "open" /\ received = {} /\ reply = <<>>
Seal ==
    /\ phase = "open" /\ phase' = "bound"
    /\ UNCHANGED <<scenario,received,reply>>

Current(r) == r.tool /\ r.runtime /\ r.discovery /\ r.checkout
Dispatch ==
    /\ phase = "bound"
    /\ phase' = IF Current(request) THEN
                    IF request.launch THEN "running" ELSE "unavailable"
                ELSE "rejected"
    /\ UNCHANGED <<scenario,received,reply>>
Observe ==
    /\ phase = "running"
    /\ \E ch \in Channels \ received : received' = received \cup {ch}
    /\ UNCHANGED <<scenario,phase,reply>>
Ready(seen) == seen = Channels
Capture ==
    /\ phase = "running" /\ Ready(received) /\ phase' = "captured"
    /\ UNCHANGED <<scenario,received,reply>>

HasOutput(r) == ~r.needsOutput \/ r.output
Publish ==
    LET ran == phase = "captured"
        failed == ran /\ request.failed
        complete == ran /\ request.drained /\ HasOutput(request)
    IN /\ phase \in {"captured","unavailable","rejected"}
       /\ reply' = <<ran, failed, complete>>
       /\ phase' = "published"
       /\ UNCHANGED <<scenario,received>>
Done == phase = "published"
Next == Seal \/ Dispatch \/ Observe \/ Capture \/ Publish \/ (Done /\ UNCHANGED state)
Spec == Init /\ [][Next]_state /\ WF_state(Next)
==========================================================================
