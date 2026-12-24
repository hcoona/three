--------------------------- MODULE FederationChecks -------------------------
EXTENDS WorkerFederation

\* Consult the control plane while admission is still being served by another release.
WrongDispatch(i) == edge # NoRelease /\ DispatchFrom(i, Selected)
\* Observe the actual restore, subsequent edge change and provider handoff.
VARIABLE audit
EmptyAudit == [waiting |-> {}, handedOffLate |-> {}, deliveredAlready |-> {}]
observed == <<vars, audit>>
WrongRouteSpec == Init /\ audit = EmptyAudit /\ [][(Next \/ \E i \in CallIds : WrongDispatch(i))
                                                   /\ UNCHANGED audit]_observed
Observe ==
    LET restore == Selected.artifact.revision = "r1" /\ edge = Selected /\ store'.selected = BaseVersion
        pending == {i \in CallIds : lanes[i].pin = "r1" /\ lanes[i].phase \in {"received", "verified", "prepared"}}
        delivered == {i \in CallIds : lanes[i].phase = "delivered" /\ "put" \in lanes[i].reply.ops}
        sent == {i \in audit.waiting :
                    /\ Selected = BootstrapRelease /\ edge = BootstrapRelease
                    /\ lanes[i].phase = "prepared" /\ lanes'[i].phase = "submitted"
                    /\ "put" \in lanes'[i].order.ops}
    IN audit' = [waiting |-> IF restore THEN audit.waiting \cup pending ELSE audit.waiting,
                 handedOffLate |-> audit.handedOffLate \cup sent,
                 deliveredAlready |-> IF restore THEN audit.deliveredAlready \cup delivered
                                       ELSE audit.deliveredAlready]
ObservedSpec == Init /\ audit = EmptyAudit /\ [][Next /\ Observe]_observed
NoInitialDelivery ==
    store.images[BaseVersion] # EmptyArtifact \/ \A i \in CallIds : lanes[i].phase # "delivered"
NoLateDelivery ==
    \A i \in audit.handedOffLate : ~(lanes[i].phase = "delivered" /\ edge = BootstrapRelease
                                     /\ Usable(lanes[i].reply, clock, Bucket, "put"))
RollbackRevokes ==
    \A i \in audit.deliveredAlready : ~(Selected = BootstrapRelease /\ edge = BootstrapRelease
                                        /\ Usable(lanes[i].reply, clock, Bucket, "put"))
=============================================================================
