------------------------- MODULE DeployerInterface --------------------------
EXTENDS UpdateValues

\* Public actions of one Deployer. A send consumes the upload reply of its
\* own call. Confirmation consumes the corresponding activation reply.
VARIABLE d
Init == d = [allowed |-> {}, commands |-> BlankCommands, reports |-> {}]

Authorize(j) ==
    /\ j \notin d.allowed /\ Permitted(Requests[j])
    /\ d' = [d EXCEPT !.allowed = @ \cup {j}]

Send(j, u) ==
    /\ j \in d.allowed /\ d.commands[j] = NoCommand
    /\ u.job = j /\ u.release.artifact = Requests[j].artifact /\ u.release.version \in Versions
    /\ d' = [d EXCEPT !.commands[j] = Command(Broker, u.release.version)]

Confirm(j, e) ==
    /\ j \notin JobsIn(d.reports) /\ e.release.version \in Versions
    /\ e.job = j /\ d.commands[j] = Command(Broker, e.release.version)
    /\ e.release.artifact = Requests[j].artifact /\ e.deployment \in DeploymentIds
    /\ d' = [d EXCEPT !.reports = @ \cup {ReceiptFor(e)}]

\* An isolated caller may be offered any well-shaped reply. Its origin is a
\* rely condition which the composition discharges using the peer's actions.
UploadReplies == [job : Jobs, release : Releases]
ActivationReplies == [job : Jobs, release : Releases, deployment : DeploymentIds]
Next == \E j \in Jobs :
            \/ Authorize(j)
            \/ \E u \in UploadReplies : Send(j, u)
            \/ \E e \in ActivationReplies : Confirm(j, e)
Spec == Init /\ [][Next]_d
=============================================================================
