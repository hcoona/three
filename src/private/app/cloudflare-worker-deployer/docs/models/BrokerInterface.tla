-------------------------- MODULE BrokerInterface ---------------------------
EXTENDS UpdateValues

\* The existing Broker's deployment surface. The platform allocates the
\* identifiers. Operator actions use an independent administrative path.
VARIABLE b
Init == b = [available |-> {}, live |-> NoRelease, good |-> {}, history |-> {}]

Bootstrap ==
    /\ b.live = NoRelease
    /\ b' = [b EXCEPT !.available = {BootstrapRelease}, !.live = BootstrapRelease,
                     !.good = {BootstrapRelease}]

Upload(r) ==
    /\ b.live # NoRelease /\ r \in Releases
    /\ r.version \notin {a.version : a \in b.available}
    /\ b' = [b EXCEPT !.available = @ \cup {r}]

Activate(j, r, id) ==
    /\ r \in b.available /\ r.version \in Versions
    /\ j \notin JobsIn(b.history) /\ id \in DeploymentIds \ IdsIn(b.history)
    /\ b' = [b EXCEPT !.live = r, !.history = @ \cup {Applied(j, r, id)}]

MarkGood ==
    /\ b.live # NoRelease /\ b.live \notin b.good
    /\ b' = [b EXCEPT !.good = @ \cup {b.live}]

Restore(r) ==
    /\ r \in b.good /\ r # b.live
    /\ b' = [b EXCEPT !.live = r]

Next == \/ Bootstrap \/ MarkGood \/ \E r \in b.good : Restore(r)
        \/ \E r \in Releases : Upload(r)
        \/ \E j \in Jobs, r \in b.available, id \in DeploymentIds : Activate(j, r, id)
Spec == Init /\ [][Next]_b
=============================================================================
