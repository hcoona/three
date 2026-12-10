--------------------------- MODULE BrokerVersions ---------------------------
EXTENDS UpdateValues

\* State at the platform boundary of the Broker. The ledger is observation
\* history for the model. The Broker application need not store these fields.
VARIABLE store
VersionKeys == Versions \cup {BaseVersion}
Init == store = [images |-> [v \in VersionKeys |-> EmptyArtifact],
                 selected |-> NoVersion, goodIds |-> {}, ledger |-> {}]

Materialize(v) == IF v = NoVersion THEN NoRelease ELSE Release(v, store.images[v])
Present == {v \in VersionKeys : store.images[v] # EmptyArtifact}
History == {Applied(t.job, Materialize(t.version), t.deployment) : t \in store.ledger}
View == [available |-> {Materialize(v) : v \in Present}, live |-> Materialize(store.selected),
         good |-> {Materialize(v) : v \in store.goodIds}, history |-> History]

Bootstrap ==
    /\ store.selected = NoVersion
    /\ store' = [store EXCEPT !.images[BaseVersion] = Base, !.selected = BaseVersion,
                             !.goodIds = {BaseVersion}]

StoreVersion(v, a) ==
    /\ store.selected # NoVersion /\ v \in Versions \ Present /\ a \in Artifacts
    /\ store' = [store EXCEPT !.images[v] = a]

Activate(j, v, id) ==
    /\ v \in Present \cap Versions
    /\ j \notin JobsIn(store.ledger) /\ id \in DeploymentIds \ IdsIn(store.ledger)
    /\ store' = [store EXCEPT !.selected = v,
             !.ledger = @ \cup {[job |-> j, version |-> v, deployment |-> id]}]

MarkGood ==
    /\ store.selected \in Present \ store.goodIds
    /\ store' = [store EXCEPT !.goodIds = @ \cup {store.selected}]

Restore(v) ==
    /\ v \in store.goodIds \cap Present /\ v # store.selected
    /\ store' = [store EXCEPT !.selected = v]

Api == INSTANCE BrokerInterface WITH b <- View
RefinesBroker == Api!Spec

Next == \/ Bootstrap \/ MarkGood \/ \E v \in store.goodIds : Restore(v)
        \/ \E v \in Versions, a \in Artifacts : StoreVersion(v, a)
        \/ \E j \in Jobs, v \in Versions, id \in DeploymentIds : Activate(j, v, id)
Spec == Init /\ [][Next]_store

KnownGoodRetained == store.goodIds \subseteq Present
CanRestoreExactly(restore(_)) ==
    \A v \in store.goodIds :
        /\ v = store.selected \/ ENABLED restore(v)
        /\ ~ENABLED (restore(v) /\ store'.selected # v)
OperatorCanRestore == CanRestoreExactly(Restore)
=============================================================================
