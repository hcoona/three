---------------------------- MODULE PlanHandoff ----------------------------
EXTENDS CIEvidence

\* PLATFORM-004. Each wave represents a native discovery boundary.
\* Reuse CI evidence's subject and separate failures from missing work.
CONSTANTS Requests, Selection(_), Available(_), Errors(_), Token(_)
VARIABLES scenario, phase, sealed, seen, result
state == <<scenario,phase,sealed,seen,result>>

Init ==
    /\ scenario \in Requests
    /\ phase = "open" /\ sealed = {} /\ seen = {} /\ result = <<>>

Seal ==
    /\ phase = "open"
    /\ sealed' = Selection(scenario)
    /\ phase' = "bound"
    /\ UNCHANGED <<scenario,seen,result>>

Ready(now) == now = "bound"
Observe ==
    /\ Ready(phase)
    /\ \E item \in Available(scenario) \ seen : seen' = seen \cup {item}
    /\ UNCHANGED <<scenario,phase,sealed,result>>

Wanted(expected,observed) == expected
Unexpected(expected,observed) == observed \ expected
Admitted(current,submitted) == Matches(current,submitted)
Close ==
    LET accepted == Admitted(Token("live"), [subject |-> Token(scenario)])
        missing == Wanted(sealed, seen) \ seen
        difference == missing \cup Unexpected(sealed, seen)
        gaps == IF accepted THEN difference ELSE difference \cup {"plan"}
        failures == seen \cap Errors(scenario)
    IN /\ phase = "bound" /\ Available(scenario) = seen
       /\ phase' = "closed"
       /\ result' = <<gaps,failures,Success(TRUE,failures,gaps)>>
       /\ UNCHANGED <<scenario,sealed,seen>>

Done == phase = "closed"
Next == Seal \/ Observe \/ Close \/ (Done /\ UNCHANGED state)
Spec == Init /\ [][Next]_state /\ WF_state(Next)
=============================================================================
