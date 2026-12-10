-------------------------- MODULE AdmissionChecks ---------------------------
EXTENDS DeploymentAdmission

VARIABLE request
ClaimClasses == [valid : BOOLEAN, issuer : {"github", "other"}, audience : {"deployer", "other"},
                 job : {"dedicated", "publisher"}, protected : BOOLEAN]
CandidateArtifacts == [revision : {"r1", "r2", "unreviewed"},
                       bundle : {"bundle-a", "bundle-b", "unknown"}, config : {"fixed", "changed"}]
Init == request \in [identity : ClaimClasses, target : {Broker, "deployer"}, artifact : CandidateArtifacts]
Spec == Init /\ [][UNCHANGED request]_request
PolicyAgrees == (DeploymentCaller(request.identity) /\ ReviewedRequest(request)) = Permitted(request)
=============================================================================
