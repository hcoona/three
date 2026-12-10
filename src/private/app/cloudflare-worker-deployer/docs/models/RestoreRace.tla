---------------------------- MODULE RestoreRace -----------------------------
EXTENDS WorkerUpdateComposition

\* Observe the exact instant the operator restores the bootstrap version.
\* Only calls already sent, timed out and still unapplied can enter this set.
VARIABLE pendingAtRestore
observed == <<vars, pendingAtRestore>>
Observe ==
    pendingAtRestore' =
        IF store.selected \in Versions /\ store'.selected = BaseVersion
        THEN pendingAtRestore \cup (client.lost \ JobsIn(store.ledger))
        ELSE pendingAtRestore
ObservedSpec == Init /\ pendingAtRestore = {} /\ [][Next /\ Observe]_observed

RestoreFencesLostCalls == pendingAtRestore \cap JobsIn(store.ledger) = {}
=============================================================================
