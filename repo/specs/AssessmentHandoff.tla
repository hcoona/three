----------------------- MODULE AssessmentHandoff --------------------------
EXTENDS CIEvidence, Naturals

\* PLATFORM-009. Exit and delivery are distinct. The snapshot remains
\* immutable after dispatch; live authority can change before use.
CONSTANTS Examples, Observation(_)
VARIABLES scenario, phase, calls, live, answer, result
state == <<scenario,phase,calls,live,answer,result>>
input == Observation(scenario)
Init ==
    /\ scenario \in Examples /\ phase = "collect" /\ calls = 0
    /\ live = input.order /\ answer = <<>> /\ result = <<>>
Seal ==
    /\ phase = "collect" /\ phase' = "ready"
    /\ UNCHANGED <<scenario,calls,live,answer,result>>
Dispatch ==
    /\ phase = "ready" /\ phase' = "sent"
    /\ calls' = calls + (IF input.launch THEN 1 ELSE 0)
    /\ UNCHANGED <<scenario,live,answer,result>>
NextPhase(received) == "returned"
Receive ==
    /\ phase = "sent" /\ phase' = NextPhase(input.received)
    /\ answer' = <<input.pass,input.received,input.exit>>
    /\ UNCHANGED <<scenario,calls,live,result>>
Change ==
    /\ phase \in {"ready","sent","returned"}
    /\ live = input.order /\ input.later # live /\ live' = input.later
    /\ UNCHANGED <<scenario,phase,calls,answer,result>>
Live(a,b) == a = b
Delivered(r) == r.received /\ r.receipt /\ r.exit
Intact(r) == r.published
Use ==
    LET valid == Live(input.order,live) /\ Delivered(input) /\ calls = 1
        pass == valid /\ answer[1] /\ Intact(input)
    IN /\ phase = "returned" /\ phase' = "done"
       /\ result' = <<pass,input.failure,~valid \/ ~Intact(input) \/ input.gap>>
       /\ UNCHANGED <<scenario,calls,live,answer>>
Done == phase = "done"
Next == Seal \/ Dispatch \/ Receive \/ Change \/ Use \/ (Done /\ UNCHANGED state)
Spec == Init /\ [][Next]_state /\ WF_state(Next) /\ WF_state(Use)
===========================================================================
