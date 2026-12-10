--------------------------- MODULE DeployerSteps ----------------------------
EXTENDS UpdateValues
Admission == INSTANCE DeploymentAdmission

VARIABLE client
Init == client = [verified |-> {}, allowed |-> {}, pinned |-> [j \in Jobs |-> NoVersion],
                  outbox |-> BlankCommands, lost |-> {}, reports |-> {}]

RememberIdentity(j) ==
    /\ j \notin client.verified
    /\ client' = [client EXCEPT !.verified = @ \cup {j}]

Authenticate(j) ==
    /\ Admission!DeploymentCaller(Requests[j].identity)
    /\ RememberIdentity(j)

Grant(j) ==
    /\ j \in client.verified \ client.allowed
    /\ client' = [client EXCEPT !.allowed = @ \cup {j}]

Authorize(j) ==
    /\ Admission!ReviewedRequest(Requests[j])
    /\ Grant(j)

PinVersion(j, v) ==
    /\ j \in client.allowed /\ client.pinned[j] = NoVersion /\ v \in Versions
    /\ client' = [client EXCEPT !.pinned[j] = v]

BindUpload(j, u) ==
    /\ u.job = j /\ u.release.artifact = Requests[j].artifact
    /\ PinVersion(j, u.release.version)

AddressCommand(j, target) ==
    /\ client.pinned[j] \in Versions /\ client.outbox[j] = NoCommand
    /\ client' = [client EXCEPT !.outbox[j] = Command(target, client.pinned[j])]
Send(j) == AddressCommand(j, Broker)

Awaiting(j) == client.outbox[j] # NoCommand /\ j \notin client.lost \cup JobsIn(client.reports)

Record(j, id) ==
    /\ Awaiting(j) /\ id \in DeploymentIds
    /\ client' = [client EXCEPT !.reports = @ \cup
                    {Receipt(j, Requests[j].artifact.revision, client.pinned[j], id)}]

Confirm(j, e) ==
    /\ e.job = j /\ e.release.version = client.pinned[j]
    /\ e.release.artifact = Requests[j].artifact
    /\ Record(j, e.deployment)

LoseReply(j) ==
    /\ Awaiting(j)
    /\ client' = [client EXCEPT !.lost = @ \cup {j}]

View == [allowed |-> client.allowed, commands |-> client.outbox, reports |-> client.reports]
Api == INSTANCE DeployerInterface WITH d <- View
RefinesDeployer == Api!Spec

Next == \E j \in Jobs :
          \/ Authenticate(j) \/ Authorize(j) \/ Send(j) \/ LoseReply(j)
          \/ \E u \in Api!UploadReplies : BindUpload(j, u)
          \/ \E e \in Api!ActivationReplies : Confirm(j, e)
Spec == Init /\ [][Next]_client

AuthorizedOnly == \A j \in client.allowed : Permitted(Requests[j])
NoSuccessAfterLoss == client.lost \intersect JobsIn(client.reports) = {}
=============================================================================
