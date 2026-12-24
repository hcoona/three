------------------------ MODULE DeployerPortChecks --------------------------
EXTENDS DeployerSteps

\* A state-only interface can choose any matching reply for an observed
\* command or report. Retain the exact stimulus accepted at the local port.
VARIABLES uploadInputs, activationInputs
observed == <<client, uploadInputs, activationInputs>>
ObservedInit == Init /\ uploadInputs = {} /\ activationInputs = {}

AcceptUpload(j, u) ==
    /\ BindUpload(j, u)
    /\ uploadInputs' = uploadInputs \cup {[caller |-> j, reply |-> u]}
    /\ UNCHANGED activationInputs

ObserveConfirmation(j, e, step) ==
    /\ step
    /\ activationInputs' = activationInputs \cup {[caller |-> j, reply |-> e]}
    /\ UNCHANGED uploadInputs

PortNext == \E j \in Jobs :
    \/ /\ Authenticate(j) \/ Authorize(j) \/ Send(j) \/ LoseReply(j)
       /\ UNCHANGED <<uploadInputs, activationInputs>>
    \/ \E u \in Api!UploadReplies : AcceptUpload(j, u)
    \/ \E e \in Api!ActivationReplies : ObserveConfirmation(j, e, Confirm(j, e))
PortSpec == ObservedInit /\ [][PortNext]_observed

ExactOffers ==
    /\ \A j \in Jobs :
         (client.pinned[j] \in Versions) = (\E p \in uploadInputs : p.caller = j)
    /\ \A p \in uploadInputs :
         /\ p.reply.job = p.caller /\ p.reply.release.artifact = Requests[p.caller].artifact
         /\ p.reply.release.version = client.pinned[p.caller]
    /\ \A p \in activationInputs :
         /\ p.reply.job = p.caller /\ p.reply.release.artifact = Requests[p.caller].artifact
         /\ p.reply.release.version = client.pinned[p.caller]
    /\ client.reports = {ReceiptFor(p.reply) : p \in activationInputs}

\* Remove just the activation-reply version check. The call and artifact
\* still match and the provider offers a well-shaped deployment ID.
IgnoreVersion(j, e) ==
    /\ e.job = j /\ e.release.artifact = Requests[j].artifact
    /\ ObserveConfirmation(j, e, Record(j, e.deployment))
IgnoreVersionSpec == ObservedInit /\
    [][PortNext \/ (\E j \in Jobs, e \in Api!ActivationReplies : IgnoreVersion(j, e))]_observed
=============================================================================
