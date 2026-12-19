-------------------------- MODULE NodeDelivery -----------------------------
EXTENDS WorkerHandoff, Naturals

\* PLATFORM-006. Two independently required steps; the first can fail.
CONSTANTS Scenarios, Expected(_), Delivery(_, _)
VARIABLES scenario, selected, called, received, result
state == <<scenario,selected,called,received,result>>
Init ==
    /\ scenario \in Scenarios /\ selected = <<>>
    /\ called = <<>> /\ received = <<>> /\ result = <<>>
Seal ==
    /\ selected = <<>> /\ selected' = <<"test","build">>
    /\ UNCHANGED <<scenario,called,received,result>>
Continue(rows) == TRUE
Choose(i, steps) == steps[i]
Dispatch ==
    LET i == Len(called) + 1
    IN /\ i \in DOMAIN selected /\ Len(received) = Len(called)
       /\ Continue(received) /\ result = <<>>
       /\ called' = Append(called,Choose(i,selected))
       /\ UNCHANGED <<scenario,selected,received,result>>
Receive ==
    /\ Len(called) > Len(received)
    /\ received' = Append(received, Delivery(scenario, called[Len(called)]))
    /\ UNCHANGED <<scenario,selected,called,result>>
Bound(r) == Identity(Expected(r.step),r)
SameBytes(r) == r.output
Admitted(r) == Bound(r) /\ Terminal(r) /\ SameBytes(r)
Close ==
    LET complete == \A i \in DOMAIN selected : Admitted(received[i])
        failures == {i \in DOMAIN received : received[i].failed}
        gaps == {i \in DOMAIN received : ~Admitted(received[i])}
    IN /\ result = <<>> /\ Len(received) = 2
       /\ result' = <<Success(complete,failures,gaps),failures,gaps>>
       /\ UNCHANGED <<scenario,selected,called,received>>
Done == result # <<>>
Next == Seal \/ Dispatch \/ Receive \/ Close \/ (Done /\ UNCHANGED state)
Spec == Init /\ [][Next]_state /\ WF_state(Next)
==========================================================================
