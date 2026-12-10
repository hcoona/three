------------------------ MODULE DeploymentAdmission -------------------------
EXTENDS UpdateValues

\* Pure decisions. The OIDC verifier supplies authenticated claim classes
\* and token validity. The reviewed inputs belong to the deployment workflow.
DeploymentCaller(i) ==
    /\ i.valid /\ i.issuer = "github" /\ i.audience = "deployer"
    /\ i.job = "dedicated" /\ i.protected

ReviewedRequest(r) ==
    /\ r.target = Broker /\ r.artifact.config = "fixed"
    /\ \E approved \in Reviewed :
         /\ approved.revision = r.artifact.revision /\ approved.bundle = r.artifact.bundle
=============================================================================
