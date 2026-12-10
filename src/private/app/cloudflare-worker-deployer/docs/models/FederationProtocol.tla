-------------------------- MODULE FederationProtocol ------------------------
EXTENDS UpdateValues, ExchangeValues

VARIABLES d, b, uploads, edge, pendingRoutes, clock, book
updateVars == <<d, b, uploads>>
exchangeVars == <<clock, book>>
routeVars == <<edge, pendingRoutes>>
vars == <<updateVars, routeVars, exchangeVars>>
Update == INSTANCE UpdateProtocol
Exchange == INSTANCE ExchangeContract
Routing == INSTANCE FederationRouting

Init == Update!Init /\ Routing!Init /\ Exchange!Init
ObserveRoute ==
    /\ Routing!Observe(b.live)
    /\ UNCHANGED <<updateVars, exchangeVars>>
Dispatch(i) ==
    /\ edge # NoRelease /\ Exchange!Start(i, edge.artifact.revision)
    /\ UNCHANGED <<updateVars, routeVars>>
Next == \/ Update!Next /\ Routing!Track(b.live, b.live') /\ UNCHANGED exchangeVars
        \/ ObserveRoute
        \/ \E i \in CallIds : Dispatch(i)
        \/ Exchange!Internal /\ UNCHANGED <<updateVars, routeVars>>
Spec == Init /\ [][Next]_vars

System == INSTANCE FederationContract WITH live <- b.live, knownGood <- b.good,
                                           history <- b.history, reports <- d.reports
RefinesSystem == System!Spec
=============================================================================
