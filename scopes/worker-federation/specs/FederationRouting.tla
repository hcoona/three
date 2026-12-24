-------------------------- MODULE FederationRouting -------------------------
EXTENDS UpdateValues

\* One representative edge. Selections for the same immutable release may
\* coalesce. An older outstanding selection can arrive after a newer one.
VARIABLES edge, pendingRoutes
Init == edge = NoRelease /\ pendingRoutes = {}
Track(before, after) ==
    /\ pendingRoutes' = IF before = after THEN pendingRoutes ELSE pendingRoutes \cup {after}
    /\ UNCHANGED edge
Observe(selected) ==
    \E r \in pendingRoutes \cup {selected} :
        /\ r # NoRelease /\ (r # edge \/ r \in pendingRoutes)
        /\ edge' = r /\ pendingRoutes' = pendingRoutes \ {r}
=============================================================================
