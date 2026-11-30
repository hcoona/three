----------------------- MODULE AnchorAvailabilityOracle -----------------------
\* Select independent representatives for the primary execution and the
\* availability read. The same gate operator is used by the temporal model.
EXTENDS DeliveryPortAlgebra, TLC
VARIABLE primaryCase, readCase

P == SingleOpProfile({"official"}, {"official"}, "unpriv-always", "version-available", "package", {"package"})
Req == [execution |-> 2, mode |-> "live", channel |-> "official", clearance |-> "first"]
Target == [bound |-> TRUE, subject |-> Req, coordinate |-> "package@1"]

PrimaryCases == {"preexisting", "refreshed", "acknowledged", "failed", "lost"}
ReadCases == {"available", "not-indexed", "unknown", "no-read", "other-request", "other-version", "bytes-only"}

Initial == BlankObs(P, IF primaryCase = "preexisting" THEN "established" ELSE "missing")
Route == SelectRoute(P, Req, TRUE, P.liveChannels, AggregateObsState(P, Initial))
RouteEnv == [subject |-> Req, coordinate |-> Target.coordinate, route |-> Route,
             initialObs |-> Initial, reviewed |-> ReviewedCeiling(P, Route, Initial)]

Receipt ==
    IF primaryCase \in {"preexisting", "lost"}
    THEN [subject |-> Req, coordinate |-> Target.coordinate,
          status |-> IF primaryCase = "lost" THEN "lost" ELSE "not-required"]
    ELSE CHOOSE r \in SealedPubReceiptsFromPool(P, Req, Target, RouteEnv, ValidObsMaps(P)) :
           IF primaryCase = "refreshed" THEN r.refreshed = BlankObs(P, "established")
           ELSE OpsWithOutcome(r.commands, primaryCase) = OpsOf(P)

GateRead ==
    LET native == [present |-> readCase # "not-indexed", coordMatch |-> TRUE,
                   metadataMatch |-> TRUE, bytesMatch |-> readCase = "bytes-only",
                   status |-> CASE readCase = "not-indexed" -> "absent"
                                [] readCase = "unknown"     -> "unknown"
                                [] readCase = "bytes-only"  -> "uploaded"
                                [] OTHER                    -> "available"]
    IN [present |-> readCase # "no-read",
        subject |-> IF readCase = "other-request" THEN [Req EXCEPT !.execution = 1] ELSE Req,
        coordinate |-> IF readCase = "other-version" THEN "package@2" ELSE Target.coordinate,
        obs |-> BlankObs(P, ClassifyRawOpObs(P.proofMode, native))]

Start == primaryCase \in PrimaryCases /\ readCase \in ReadCases
Idle == UNCHANGED <<primaryCase, readCase>>
OracleSpec == Start /\ [][Idle]_<<primaryCase, readCase>>
Export ==
    LET allow == AnchorGatePermits(P, Req, Target, RouteEnv, Receipt, TRUE, GateRead)
    IN PrintT("WD-AVAIL|" \o primaryCase \o "-" \o readCase \o "|" \o primaryCase \o "|" \o readCase
              \o "|" \o IF allow THEN "allow" ELSE "deny")
=============================================================================
