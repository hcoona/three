------------------------ MODULE FederationRouteWitness ----------------------
EXTENDS WorkerFederation

\* Remember an activated release that this edge had never seen at the instant
\* of restore. Clear the marker on the next control-plane selection.
VARIABLES seen, missed
observed == <<vars, seen, missed>>
Observe ==
    /\ seen' = IF edge' = NoRelease THEN seen ELSE seen \cup {edge'}
    /\ missed' = IF Selected = Selected' THEN missed
                 ELSE IF Selected.artifact.revision = "r1" /\ Selected' = BootstrapRelease
                         /\ edge = BootstrapRelease /\ Selected \in (pendingRoutes \ seen)
                      THEN Selected ELSE NoRelease
ObservedSpec == Init /\ seen = {} /\ missed = NoRelease /\ [][Next /\ Observe]_observed
NoDispatchAfterDelayedRoute ==
    [][\A i \in CallIds :
        ~(missed # NoRelease /\ Selected = BootstrapRelease /\ edge = missed
          /\ lanes[i].phase = "idle" /\ lanes'[i].phase = "received"
          /\ lanes'[i].pin = missed.artifact.revision)]_observed
=============================================================================
