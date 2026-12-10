-------------------------- MODULE FederationProtocol ------------------------
EXTENDS UpdateValues, ExchangeValues

VARIABLES d, b, uploads, edge, clock, book
updateVars == <<d, b, uploads>>
exchangeVars == <<clock, book>>
vars == <<updateVars, edge, exchangeVars>>
Update == INSTANCE UpdateProtocol
Exchange == INSTANCE ExchangeContract

Init == Update!Init /\ edge = NoRelease /\ Exchange!Init
ObserveRoute ==
    /\ b.live # NoRelease /\ edge # b.live /\ edge' = b.live
    /\ UNCHANGED <<updateVars, exchangeVars>>
Dispatch(i) ==
    /\ edge # NoRelease /\ Exchange!Start(i, edge.artifact.revision)
    /\ UNCHANGED <<updateVars, edge>>
Next == \/ Update!Next /\ UNCHANGED <<edge, exchangeVars>>
        \/ ObserveRoute
        \/ \E i \in CallIds : Dispatch(i)
        \/ Exchange!Internal /\ UNCHANGED <<updateVars, edge>>
Spec == Init /\ [][Next]_vars

System == INSTANCE FederationContract WITH live <- b.live, knownGood <- b.good,
                                           history <- b.history, reports <- d.reports
RefinesSystem == System!Spec
=============================================================================
