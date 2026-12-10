---------------------------- MODULE BrokerUpdate ----------------------------
EXTENDS UpdateValues

\* The observable contract of a Broker update. An activation and the caller
\* learning its outcome may occur on opposite sides of another deployment.
VARIABLE live, knownGood, history, reports
vars == <<live, knownGood, history, reports>>

Init == /\ live = NoRelease /\ knownGood = {} /\ history = {} /\ reports = {}

Bootstrap ==
    /\ live = NoRelease
    /\ live' = BootstrapRelease /\ knownGood' = {BootstrapRelease}
    /\ UNCHANGED <<history, reports>>

Activate(j, r, id) ==
    /\ live # NoRelease /\ Permitted(Requests[j])
    /\ r \in Releases /\ r.artifact = Requests[j].artifact
    /\ j \notin JobsIn(history) /\ id \in DeploymentIds \ IdsIn(history)
    /\ \A e \in history : e.release.version = r.version => e.release = r
    /\ live' = r /\ history' = history \cup {Applied(j, r, id)}
    /\ UNCHANGED <<knownGood, reports>>

MarkGood ==
    /\ live # NoRelease /\ live \notin knownGood
    /\ knownGood' = knownGood \cup {live}
    /\ UNCHANGED <<live, history, reports>>

Restore(r) ==
    /\ r \in knownGood /\ r # live /\ live' = r
    /\ UNCHANGED <<knownGood, history, reports>>

Confirm(e) ==
    /\ e \in history /\ e.job \notin JobsIn(reports)
    /\ reports' = reports \cup {ReceiptFor(e)}
    /\ UNCHANGED <<live, knownGood, history>>

Next == \/ Bootstrap \/ MarkGood \/ \E r \in knownGood : Restore(r)
        \/ \E j \in Jobs, r \in Releases, id \in DeploymentIds : Activate(j, r, id)
        \/ \E e \in history : Confirm(e)
Spec == Init /\ [][Next]_vars

ReportedActivations == reports \subseteq {ReceiptFor(e) : e \in history}
ReviewedActivations ==
    \A e \in history : Permitted(Requests[e.job]) /\ e.release.artifact = Requests[e.job].artifact
=============================================================================
