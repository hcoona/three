------------------------- MODULE DotnetDelivery ----------------------------
EXTENDS WorkerHandoff, Naturals

\* PLATFORM-008. Two inner test targets share their names and cases.
\* A helper still requires a build. A diagnostic launch is not a receipt.
CONSTANTS Examples, Expected(_), Evidence(_, _)
VARIABLES scenario, plan, built, sealed, issued, received, verdict
state == <<scenario,plan,built,sealed,issued,received,verdict>>
Init ==
    /\ scenario \in Examples /\ plan = <<>>
    /\ built = <<>> /\ sealed = <<>> /\ issued = <<>> /\ received = <<>>
    /\ verdict = <<>>
Restore ==
    /\ plan = <<>> /\ plan' = <<"net10","net11","helper">>
    /\ UNCHANGED <<scenario,built,sealed,issued,received,verdict>>
index == Len(received) + 1
More(rows) == TRUE
Build ==
    /\ index \in DOMAIN plan /\ Len(built) = Len(received)
    /\ More(received)
    /\ built' = Append(built, Evidence(scenario, plan[index]))
    /\ UNCHANGED <<scenario,plan,sealed,issued,received,verdict>>
Seal ==
    /\ index \in DOMAIN built /\ Len(sealed) = Len(received)
    /\ sealed' = Append(sealed, built[index].built /\ built[index].discovered)
    /\ UNCHANGED <<scenario,plan,built,issued,received,verdict>>
Choose(i) == i
Issue ==
    /\ index \in DOMAIN sealed /\ Len(issued) = Len(received)
    /\ issued' = Append(issued, IF sealed[index] THEN plan[Choose(index)] ELSE "none")
    /\ UNCHANGED <<scenario,plan,built,sealed,received,verdict>>
Receive ==
    /\ index \in DOMAIN issued
    /\ received' = Append(received, built[index])
    /\ UNCHANGED <<scenario,plan,built,sealed,issued,verdict>>
Bound(target,row) == Identity(Expected(target),row) /\ Terminal(row)
SameOutput(row) == row.bytes /\ row.source /\ row.complete
Covered(i,r) ==
    /\ r.built
    /\ IF plan[i] = "helper" THEN issued[i] = "none"
       ELSE sealed[i] /\ issued[i] = plan[i] /\ Bound(plan[i], r) /\ SameOutput(r)
Close ==
    LET failures == {i \in DOMAIN received : received[i].failed}
        gaps == {i \in DOMAIN plan : ~Covered(i,received[i])}
    IN /\ Len(received) = 3 /\ verdict = <<>>
       /\ verdict' = <<Success(TRUE,failures,gaps),failures,gaps>>
       /\ UNCHANGED <<scenario,plan,built,sealed,issued,received>>
Done == verdict # <<>>
Next == Restore \/ Build \/ Seal \/ Issue \/ Receive \/ Close \/ (Done /\ UNCHANGED state)
Spec == Init /\ [][Next]_state /\ WF_state(Next)
==========================================================================
