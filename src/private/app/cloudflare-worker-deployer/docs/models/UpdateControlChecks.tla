------------------------- MODULE UpdateControlChecks ------------------------
EXTENDS WorkerUpdateComposition

\* Deliberate changes to the protocol. Each has its own TLC configuration.
IssuerOnly(j) ==
    /\ store.selected # NoVersion /\ Requests[j].identity.valid /\ Requests[j].identity.issuer = "github"
    /\ ClientStep(Client!RememberIdentity(j))
IssuerOnlySpec == Init /\ [][Next \/ (\E j \in Jobs : IssuerOnly(j))]_vars

\* Trust the caller's choice of target, content or configuration after authentication.
UncheckedRequest(j) == ClientStep(Client!Grant(j))
UncheckedRequestSpec == Init /\ [][Next \/ (\E j \in Jobs : UncheckedRequest(j))]_vars

\* Misaddress the command even though the incoming job and its request are valid.
Misroute(j) == ClientStep(Client!AddressCommand(j, "deployer"))
MisrouteSpec == Init /\ [][Next \/ (\E j \in Jobs : Misroute(j))]_vars

\* Pin a version from another concurrent upload.
UncorrelatedUpload(j) ==
    \E u \in replies : ClientStep(Client!PinVersion(j, u.release.version))
UncorrelatedUploadSpec == Init /\ [][Next \/ (\E j \in Jobs : UncorrelatedUpload(j))]_vars

\* Treat version availability as activation, without a deployment.
SelectOnUpload(v) ==
    /\ v \in Target!Present \cap Versions /\ v # store.selected
    /\ TargetStep(store' = [store EXCEPT !.selected = v])
SelectOnUploadSpec == Init /\ [][Next \/ (\E v \in Versions : SelectOnUpload(v))]_vars

\* Use any activation reply for this source revision, even from another call.
RevisionOnlyReceipt(j) ==
    \E e \in Target!History :
        /\ e.release.artifact.revision = Requests[j].artifact.revision
        /\ ClientStep(Client!Record(j, e.deployment))
RevisionOnlyReceiptSpec == Init /\ [][Next \/ (\E j \in Jobs : RevisionOnlyReceipt(j))]_vars

\* From the bootstrap release, swap the two known-good destinations.
SwappedRestore(v) ==
    IF store.selected = BaseVersion /\ Versions \subseteq store.goodIds /\ v \in Versions
    THEN Restore(IF v = "v1" THEN "v2" ELSE "v1")
    ELSE Restore(v)
SwappedRestoreEnabled == \A v \in store.goodIds : v = store.selected \/ ENABLED SwappedRestore(v)
SwappedRestoreExact == Target!CanRestoreExactly(SwappedRestore)

\* False witness properties of the original protocol. The failing transition
\* distinguishes an out-of-order confirmation or a later activation from a mere state coincidence.
OnlyCurrentVersionReported ==
    [][\A r \in client'.reports \ client.reports :
        ~(\E e \in Target!History : e.job # r.job /\ e.release.version = store.selected
                                    /\ r.version # store.selected)]_vars

OnlyBootstrapCanBeRestored ==
    [][(store.ledger = store'.ledger /\ store.selected # store'.selected)
          => store'.selected \notin Versions]_vars
=============================================================================
