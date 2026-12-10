-------------------------- MODULE WorkerFederation --------------------------
EXTENDS UpdateValues, ExchangeValues

VARIABLES client, store, replies, edge, clock, lanes
updateVars == <<client, store, replies>>
exchangeVars == <<clock, lanes>>
vars == <<updateVars, edge, exchangeVars>>
Update == INSTANCE WorkerUpdateComposition
Exchange == INSTANCE BrokerExchangeProtocol

Init == Update!Init /\ edge = NoRelease /\ Exchange!Init
Selected == Update!Target!Materialize(store.selected)
ObserveRoute ==
    /\ Selected # NoRelease /\ edge # Selected /\ edge' = Selected
    /\ UNCHANGED <<updateVars, exchangeVars>>
DispatchFrom(i, release) ==
    /\ release # NoRelease /\ Exchange!Start(i, release.artifact.revision)
    /\ UNCHANGED <<updateVars, edge>>
Apart == \/ Update!Next /\ UNCHANGED <<edge, exchangeVars>>
         \/ ObserveRoute
         \/ Exchange!Internal /\ UNCHANGED <<updateVars, edge>>
Next == Apart \/ \E i \in CallIds : DispatchFrom(i, edge)
Spec == Init /\ [][Next]_vars

Protocol == INSTANCE FederationProtocol WITH d <- Update!Client!View, b <- Update!Target!View,
                                              uploads <- replies, book <- Exchange!View
RefinesProtocol == Protocol!Spec
RefinesSystem == Protocol!System!Spec
RefinesUpdate == Update!Spec
RefinesExchange == Exchange!RefinesExchange
RoleSeparation ==
    LET Admission == INSTANCE DeploymentAdmission IN
    /\ ~Admission!DeploymentCaller(Publisher)
    /\ ~Exchange!PublisherAt([PublishRequest(ReadOps) EXCEPT !.identity = DeploymentIdentity], 0)
=============================================================================
