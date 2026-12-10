-------------------------- MODULE FederationContract ------------------------
EXTENDS UpdateValues, ExchangeValues

VARIABLES live, knownGood, history, reports, edge, clock, book
updateVars == <<live, knownGood, history, reports>>
exchangeVars == <<clock, book>>
vars == <<updateVars, edge, exchangeVars>>
Update == INSTANCE BrokerUpdate
Exchange == INSTANCE ExchangeContract

Init == Update!Init /\ edge = NoRelease /\ Exchange!Init
\* Bootstrap records the baseline as known good; later activations are in history.
SelectedReleases == {e.release : e \in history}
                    \cup IF BootstrapRelease \in knownGood THEN {BootstrapRelease} ELSE {}
ObserveRoute ==
    /\ \E r \in SelectedReleases : r # edge /\ edge' = r
    /\ UNCHANGED <<updateVars, exchangeVars>>
Dispatch(i) ==
    /\ edge # NoRelease /\ Exchange!Start(i, edge.artifact.revision)
    /\ UNCHANGED <<updateVars, edge>>
Next == \/ Update!Next /\ UNCHANGED <<edge, exchangeVars>>
        \/ ObserveRoute
        \/ \E i \in CallIds : Dispatch(i)
        \/ Exchange!Internal /\ UNCHANGED <<updateVars, edge>>
Spec == Init /\ [][Next]_vars
ReviewedRoute == edge \in ({NoRelease} \cup SelectedReleases)
NoPhantomBootstrap == edge = BootstrapRelease => BootstrapRelease \in knownGood
SafeExchange == Exchange!ScopedIssuance /\ Exchange!PrivateParent
SafeUpdate == Update!ReportedActivations /\ Update!ReviewedActivations
=============================================================================
