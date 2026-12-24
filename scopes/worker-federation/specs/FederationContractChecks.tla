----------------------- MODULE FederationContractChecks ---------------------
EXTENDS FederationContract

\* The former rule allowed a baseline route after any initial activation.
UnconditionalSelected ==
    IF live = NoRelease THEN {} ELSE {BootstrapRelease} \cup {e.release : e \in history}
PhantomObserve ==
    /\ \E r \in UnconditionalSelected : r # edge /\ edge' = r
    /\ UNCHANGED <<updateVars, exchangeVars>>
PhantomSpec == Init /\ [][Next \/ PhantomObserve]_vars
=============================================================================
