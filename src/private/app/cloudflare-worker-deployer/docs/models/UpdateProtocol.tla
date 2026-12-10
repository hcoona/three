---------------------------- MODULE UpdateProtocol --------------------------
EXTENDS UpdateValues

\* Composition of the two public interfaces at their shared port. Upload
\* replies and activation observations can arrive in a different order.
VARIABLES d, b, uploads
vars == <<d, b, uploads>>
Deployer == INSTANCE DeployerInterface
BrokerPort == INSTANCE BrokerInterface

Init == Deployer!Init /\ BrokerPort!Init /\ uploads = {}
Admin == /\ \/ BrokerPort!Bootstrap \/ BrokerPort!MarkGood
            \/ \E r \in b.good : BrokerPort!Restore(r)
         /\ UNCHANGED <<d, uploads>>

Authorize(j) == b.live # NoRelease /\ Deployer!Authorize(j) /\ UNCHANGED <<b, uploads>>

Upload(j, v) ==
    LET r == Release(v, Requests[j].artifact) IN
    /\ j \in d.allowed \ JobsIn(uploads)
    /\ BrokerPort!Upload(r)
    /\ uploads' = uploads \cup {UploadReply(j, r)}
    /\ UNCHANGED d

Send(j) ==
    /\ \E u \in uploads : Deployer!Send(j, u)
    /\ UNCHANGED <<b, uploads>>

Activate(j, id) ==
    /\ \E r \in b.available :
         /\ d.commands[j] = Command(Broker, r.version)
         /\ BrokerPort!Activate(j, r, id)
    /\ UNCHANGED <<d, uploads>>

Confirm(j) ==
    /\ \E e \in b.history : Deployer!Confirm(j, e)
    /\ UNCHANGED <<b, uploads>>

Next == \/ Admin
        \/ \E j \in Jobs : Authorize(j) \/ Send(j) \/ Confirm(j)
               \/ (\E v \in Versions : Upload(j, v)) \/ (\E id \in DeploymentIds : Activate(j, id))
Spec == Init /\ [][Next]_vars

System == INSTANCE BrokerUpdate WITH live <- b.live, knownGood <- b.good,
                                     history <- b.history, reports <- d.reports
RefinesSystem == System!Spec
=============================================================================
