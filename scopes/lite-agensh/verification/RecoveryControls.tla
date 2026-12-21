------------------------- MODULE RecoveryControls --------------------------
EXTENDS WorkspaceCas

\* The ref can point at a two-parent merge rather than the proposed head.
ByTip ==
    /\ ~controllerUp /\ controllerUp' = TRUE
    /\ proposals' = [id \in 1..Len(proposals) |->
        IF proposals[id].status = "committing"
        THEN [proposals[id] EXCEPT !.status = IF proposals[id].head = targetRef
                                              THEN "integrated" ELSE "open",
                                   !.requested = FALSE]
        ELSE proposals[id]]
    /\ UNCHANGED <<dagVars, eval, externalAdvanced>>

\* Isolate a missed recovery after durable precommit. Fairness cannot
\* force an action that never makes progress.
InterruptPending ==
    /\ controllerUp /\ eval.stage = "cas_pending"
    /\ controllerUp' = FALSE /\ eval' = IdleEval
    /\ UNCHANGED <<dagVars, proposals, externalAdvanced>>

NeverRecover == UNCHANGED vars
=============================================================================
