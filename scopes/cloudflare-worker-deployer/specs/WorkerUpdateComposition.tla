------------------------ MODULE WorkerUpdateComposition ---------------------
EXTENDS UpdateValues

VARIABLES client, store, replies
vars == <<client, store, replies>>
Client == INSTANCE DeployerSteps
Target == INSTANCE BrokerVersions

Init == Client!Init /\ Target!Init /\ replies = {}
ClientStep(step) == step /\ UNCHANGED <<store, replies>>
TargetStep(step) == step /\ UNCHANGED <<client, replies>>

Bootstrap == TargetStep(Target!Bootstrap)
MarkGood == TargetStep(Target!MarkGood)
Restore(v) == TargetStep(Target!Restore(v))
Authenticate(j) == ClientStep(Client!Authenticate(j))
Authorize(j) == ClientStep(Client!Authorize(j))
Send(j) == ClientStep(Client!Send(j))
LoseReply(j) == ClientStep(Client!LoseReply(j))

Upload(j) ==
    /\ j \in client.allowed \ JobsIn(replies)
    /\ \E v \in Versions :
         /\ Target!StoreVersion(v, Requests[j].artifact)
         /\ replies' = replies \cup {UploadReply(j, Release(v, Requests[j].artifact))}
    /\ UNCHANGED client

Bind(j) == \E u \in replies : ClientStep(Client!BindUpload(j, u))

\* Once sent, the operation can take effect even after its caller loses the response.
Activate(j) ==
    /\ client.outbox[j].target = Broker
    /\ \E id \in DeploymentIds : TargetStep(Target!Activate(j, client.outbox[j].version, id))

Confirm(j) == \E e \in Target!History : ClientStep(Client!Confirm(j, e))

Advance(j) == Authenticate(j) \/ Authorize(j) \/ Upload(j) \/ Bind(j)
              \/ Send(j) \/ Activate(j) \/ Confirm(j)
NormalNext == Bootstrap \/ MarkGood \/ (\E v \in store.goodIds : Restore(v))
              \/ (\E j \in Jobs : Advance(j))
Next == NormalNext \/ \E j \in Jobs : LoseReply(j)
Spec == Init /\ [][Next]_vars

\* The Broker resource and scoped token already exist; no baseline version is
\* selected by an administrator before the first protected deployment.
InitialNormalNext == MarkGood \/ (\E v \in store.goodIds : Restore(v))
                     \/ (\E j \in Jobs : Advance(j))
InitialNext == InitialNormalNext \/ \E j \in Jobs : LoseReply(j)
InitialSpec == Init /\ [][InitialNext]_vars
NoBootstrapVersion == store.images[BaseVersion] = EmptyArtifact
NoGoodBeforeFirstActivation == store.ledger = {} => store.goodIds = {}
FirstActivationDoesNotMarkGood ==
    [][(store.selected = NoVersion /\ store'.selected # NoVersion) => store'.goodIds = {}]_vars
NoInitialReport == client.reports = {}

\* A routine release exposes only forward deployment. An accepted remote
\* command may finish after the caller loses the response.
ForwardNext == Bootstrap \/ \E j \in Jobs : Advance(j) \/ LoseReply(j)
ForwardSpec == Init /\ [][ForwardNext]_vars
NoApplyAfterLostReply ==
    [][\A j \in client.lost \ JobsIn(store.ledger) : j \notin JobsIn(store'.ledger)]_vars

Protocol == INSTANCE UpdateProtocol WITH d <- Client!View, b <- Target!View, uploads <- replies
RefinesProtocol == Protocol!Spec
RefinesSystem == Protocol!System!Spec
RefinesDeployer == Client!Api!Spec
RefinesBroker == Target!Api!Spec

AuthorizedUploads ==
    \A u \in replies : Permitted(Requests[u.job]) /\ u.release.artifact = Requests[u.job].artifact
ReportsMatchHistory == Protocol!System!ReportedActivations
NoRequestsAdvanced == client.allowed = {} /\ replies = {} /\ store.ledger = {} /\ client.reports = {}
OperatorCanRestore == Target!CanRestoreExactly(Restore)

\* The covered jobs each fit one version and one deployment ID. Every step of
\* Advance makes durable or local progress for its job in the loss-free run.
FairSpec == Init /\ [][NormalNext]_vars /\ WF_vars(Bootstrap)
            /\ \A j \in Jobs : WF_vars(Advance(j))
InitialFairSpec == Init /\ [][InitialNormalNext]_vars /\ \A j \in Jobs : WF_vars(Advance(j))
EventuallyReported == \A j \in Jobs : Permitted(Requests[j]) => <>(j \in JobsIn(client.reports))
=============================================================================
