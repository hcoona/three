-------------------------- MODULE UpdateHttpExamples ------------------------
EXTENDS UpdateValues, ExchangeValues

\* The example checker projects actual OpenAPI example values into these sets.
CONSTANTS DeployRows, ExchangeRows
Deploy == INSTANCE DeploymentAdmission
Exchange == INSTANCE ExchangePolicy
VARIABLE checked
Spec == checked = TRUE /\ [][UNCHANGED checked]_checked

Principal(role) == CASE role = "deployment" -> DeploymentIdentity
                     [] role = "publisher" -> Publisher
                     [] role = "unprotected-publisher" -> [Publisher EXCEPT !.protected = FALSE]

Status(audienceMatches, admitted) ==
    IF ~audienceMatches THEN 401 ELSE IF admitted THEN 200 ELSE 403

DeployAgrees(e) ==
    LET identity == Principal(e.role)
        artifact == Artifact(e.revision, e.bundle, "fixed")
        accepted == Deploy!DeploymentCaller(identity) /\ Deploy!ReviewedRequest(Request(artifact))
    IN /\ e.status = Status(identity.audience = DeploymentIdentity.audience, accepted)
       /\ e.status = 200 =>
            Receipt(1, e.returnedRevision, e.returnedVersion, e.returnedDeployment)
              = ReceiptFor(Applied(1, Release("v1", artifact), "d1"))

ExchangeAgrees(e) ==
    LET identity == Principal(e.role)
        ops == CASE e.preset = Exchange!ReadPreset -> ReadOps [] e.preset = Exchange!WritePreset -> ObjectOps
        r == [PublishRequest(ops) EXCEPT !.bucket = e.bucket, !.ttl = e.ticks, !.identity = identity]
        preset == Exchange!ChoosePreset(r, e.policy)
        admitted == Exchange!PublisherAt(r, 0) /\ preset # Exchange!NoPreset
        returned == Order(e.returnedBucket, Exchange!PresetOps(e.returnedPreset), e.returnedTicks, 0)
        requested == Order(r.bucket, r.ops, r.ttl, 0)
    IN /\ e.status = Status(identity.audience = Publisher.audience, admitted)
       /\ e.status = 200 =>
            /\ Exchange!PresetOps(preset) = r.ops
            /\ Exchange!ServiceGrant(e.returnedCall, returned, 0) = Exchange!ServiceGrant(e.call, requested, 0)

ExamplesAgree == (\A e \in DeployRows : DeployAgrees(e)) /\ (\A e \in ExchangeRows : ExchangeAgrees(e))
=============================================================================
