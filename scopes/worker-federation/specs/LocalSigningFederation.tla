---------------------- MODULE LocalSigningFederation -----------------------
EXTENDS FederationChecks

VARIABLE signatures
Local == INSTANCE ExchangeLocalSigning
localVars == <<vars, signatures>>
LocalInit == Init /\ signatures = Local!EmptySignatures
LocalNext ==
    \/ Update!Next /\ Routing!Track(Selected, Selected') /\ UNCHANGED <<exchangeVars, signatures>>
    \/ ObserveRoute /\ UNCHANGED signatures
    \/ Local!LocalInternal /\ UNCHANGED <<updateVars, routeVars>>
    \/ \E i \in CallIds : DispatchFrom(i, edge) /\ UNCHANGED signatures
LocalSpec == LocalInit /\ audit = EmptyAudit /\ [][LocalNext /\ UNCHANGED audit]_<<localVars, audit>>
SafeLocal == RoleSeparation /\ Local!LocalSafety
LocalObserved == LocalInit /\ audit = EmptyAudit
                 /\ [][LocalNext /\ Observe]_<<localVars, audit>>
=============================================================================
