-------------------------- MODULE WorkerFederation --------------------------
EXTENDS UpdateValues, ExchangeValues

VARIABLES client, store, replies, edge, pendingRoutes, clock, lanes
updateVars == <<client, store, replies>>
exchangeVars == <<clock, lanes>>
routeVars == <<edge, pendingRoutes>>
vars == <<updateVars, routeVars, exchangeVars>>
Update == INSTANCE WorkerUpdateComposition
Exchange == INSTANCE BrokerExchangeProtocol
Routing == INSTANCE FederationRouting

Init == Update!Init /\ Routing!Init /\ Exchange!Init
Selected == Update!Target!Materialize(store.selected)
ObserveRoute ==
    /\ Routing!Observe(Selected)
    /\ UNCHANGED <<updateVars, exchangeVars>>
DispatchFrom(i, release) ==
    /\ release # NoRelease /\ Exchange!Start(i, release.artifact.revision)
    /\ UNCHANGED <<updateVars, routeVars>>
Apart == \/ Update!Next /\ Routing!Track(Selected, Selected') /\ UNCHANGED exchangeVars
         \/ ObserveRoute
         \/ Exchange!Internal /\ UNCHANGED <<updateVars, routeVars>>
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
