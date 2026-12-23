---------------------------- MODULE RubySuite -----------------------------
EXTENDS WorkerHandoff

\* ENG-016. One project, one sealed native selection. A dry-run result can
\* claim passing rows for every selected ID without entering the examples.
CONSTANTS Profiles, Input(_)
VARIABLES profile, phase, seen, answer
vars == <<profile,phase,seen,answer>>
facts == Input(profile)
Channels == {"exit","stdout","stderr"}

Init ==
    /\ profile \in Profiles /\ phase = "waiting"
    /\ seen = {} /\ answer = <<>>

Ready(r) == Identity(r.request,r) /\ r.fresh /\ r.verified
Reserve ==
    /\ phase = "waiting"
    /\ phase' = IF Ready(facts) THEN "reserved" ELSE "refused"
    /\ UNCHANGED <<profile,seen,answer>>
Start ==
    /\ phase = "reserved"
    /\ phase' = IF facts.launch THEN "running" ELSE "unavailable"
    /\ UNCHANGED <<profile,seen,answer>>
Observe ==
    /\ phase = "running"
    /\ \E c \in Channels \ seen : seen' = seen \cup {c}
    /\ UNCHANGED <<profile,phase,answer>>

Attendance(r) == Physical(r.selected,r.executed)
Present(r) == r.report /\ r.drained /\ r.exited /\ r.received
Failed(r) == r.failure
Close ==
    LET ran == phase = "running"
        whole == ran /\ Present(facts) /\ Attendance(facts)
    IN /\ (ran /\ seen = Channels) \/ phase \in {"refused","unavailable"}
       /\ phase' = "closed" /\ answer' = <<ran, ran /\ Failed(facts), whole>>
       /\ UNCHANGED <<profile,seen>>

Done == phase = "closed"
Next == Reserve \/ Start \/ Observe \/ Close \/ (Done /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)
===========================================================================
