------------------- MODULE OfficialAnchorCompletionOracle -------------------
\* Enumerate dual-port Official primary + GitHub Release anchor completion
\* combinations via DeliveryPortAlgebra!CompleteFromEnvelopes and
\* DeliveryPortAlgebra!CombinePrimaryAndAnchor.
EXTENDS DeliveryPortAlgebra, TLC
VARIABLE primaryCase, anchorCase

P == SingleOpProfile({"official"}, Channels, "unpriv-always", "served-bytes", "primary", {"art1"})
A == MakeRightProfile({"official"}, {"official"}, "unpriv-always", "served-bytes", <<"op0", "op1">>,
                      [op \in {"op0", "op1"} |-> IF op = "op1" THEN {"op0"} ELSE {}],
                      [op \in {"op0", "op1"} |-> IF op = "op0" THEN {} ELSE {"art1"}],
                      {{"op1"}, {"op0", "op1"}})

Req == [execution |-> 2, unit |-> "unit-a", revision |-> "commit-a", inputs |-> "frozen-inputs",
        destination |-> "primary-dest", channel |-> "official", mode |-> "live", clearance |-> "first"]
AnchorReq == [Req EXCEPT !.destination = "github-anchor"]

PrimaryTarget == [bound |-> TRUE, subject |-> Req, coordinate |-> "primary@1"]
AnchorTarget  == [bound |-> TRUE, subject |-> AnchorReq, coordinate |-> "anchor@1"]

PrimaryCases == {
    "preexisting-satisfied",
    "published-satisfied",
    "failed-unsatisfied",
    "lost-established",
    "lost-conflict",
    "missing-read",
    "pre-blocked",
    "pre-unknown",
    "known-nonstart"
}

AnchorCases == {
    "preexisting-satisfied",
    "published-satisfied",
    "failed-unsatisfied",
    "lost-established",
    "lost-conflict",
    "pre-blocked",
    "pre-unknown",
    "known-nonstart"
}

AnchorRefused(ac) == ac \in {"pre-blocked", "pre-unknown"}
PrimaryRefused(pc) == pc \in {"pre-blocked", "pre-unknown"}

ValidPair(pc, ac) ==
    /\ (AnchorRefused(ac) => pc \in {"preexisting-satisfied", "pre-blocked", "pre-unknown", "known-nonstart"})
    /\ (~AnchorRefused(ac) => pc # "known-nonstart")
    /\ (PrimaryRefused(pc) => ac \in {"preexisting-satisfied", "pre-blocked", "pre-unknown", "known-nonstart"})
    /\ (~PrimaryRefused(pc) => ac # "known-nonstart")

InitObsFor(prof, c) ==
    CASE c = "preexisting-satisfied" -> BlankObs(prof, "established")
      [] c = "pre-blocked"           -> BlankObs(prof, "conflict")
      [] c = "pre-unknown"           -> BlankObs(prof, "unknown")
      [] OTHER                       -> BlankObs(prof, "missing")

RouteEnvFor(prof, req, target, c) ==
    LET init == InitObsFor(prof, c)
        rt   == SelectRoute(prof, req, TRUE, prof.liveChannels, AggregateObsState(prof, init))
    IN  [subject |-> req, coordinate |-> target.coordinate, route |-> rt,
         initialObs |-> init, reviewed |-> ReviewedCeiling(prof, rt, init)]

ReceiptFor(prof, req, target, routeEnv, c) ==
    CASE c \in {"preexisting-satisfied", "pre-blocked", "pre-unknown"} ->
           [subject |-> req, coordinate |-> target.coordinate, status |-> "not-required"]
      [] c \in {"lost-established", "lost-conflict"} ->
           [subject |-> req, coordinate |-> target.coordinate, status |-> "lost"]
      [] c = "known-nonstart" ->
           [subject |-> req, coordinate |-> target.coordinate, status |-> "known-nonstart"]
      [] c \in {"published-satisfied", "missing-read"} ->
           CHOOSE r \in SealedPubReceiptsFromPool(prof, req, target, routeEnv, ValidObsMaps(prof)) :
             /\ r.refreshed = BlankObs(prof, "missing")
             /\ OpsWithOutcome(r.commands, "acknowledged") = OpsOf(prof)
             /\ r.pubFinalObs = UnobservedMap(prof)
      [] OTHER -> \* "failed-unsatisfied"
           IF prof = P THEN
               CHOOSE r \in SealedPubReceiptsFromPool(prof, req, target, routeEnv, ValidObsMaps(prof)) :
                 /\ r.refreshed = BlankObs(prof, "missing")
                 /\ r.commands = <<<<"primary", "failed">>>>
                 /\ r.pubFinalObs = UnobservedMap(prof)
           ELSE
               CHOOSE r \in SealedPubReceiptsFromPool(prof, req, target, routeEnv, ValidObsMaps(prof)) :
                 /\ r.refreshed = BlankObs(prof, "missing")
                 /\ r.commands = <<<<"op0", "acknowledged">>, <<"op1", "failed">>>>
                 /\ r.pubFinalObs = UnobservedMap(prof)

VerifyEnvFor(prof, req, target, c) ==
    LET obs == CASE c \in {"preexisting-satisfied", "published-satisfied", "lost-established"} ->
                      BlankObs(prof, "established")
                 [] c \in {"lost-conflict", "pre-blocked"} ->
                      BlankObs(prof, "conflict")
                 [] c = "pre-unknown" ->
                      BlankObs(prof, "unknown")
                 [] c \in {"failed-unsatisfied", "known-nonstart"} ->
                      IF prof = A /\ c = "failed-unsatisfied"
                      THEN [op \in {"op0", "op1"} |-> IF op = "op0" THEN "established" ELSE "missing"]
                      ELSE BlankObs(prof, "missing")
                 [] OTHER ->
                      UnobservedMap(prof)
    IN  [present |-> c # "missing-read", subject |-> req, coordinate |-> target.coordinate, obs |-> obs]

Start ==
    /\ primaryCase \in PrimaryCases
    /\ anchorCase \in AnchorCases
    /\ ValidPair(primaryCase, anchorCase)

Idle == UNCHANGED <<primaryCase, anchorCase>>
OracleSpec == Start /\ [][Idle]_<<primaryCase, anchorCase>>

Export ==
    LET pTarget == PrimaryTarget
        pRoute  == RouteEnvFor(P, Req, pTarget, primaryCase)
        pRec    == ReceiptFor(P, Req, pTarget, pRoute, primaryCase)
        pVer    == VerifyEnvFor(P, Req, pTarget, primaryCase)
        pRep    == CompleteFromEnvelopes(P, Req, pTarget, pRoute, pRec, pVer, TRUE)
        aTarget == AnchorTarget
        aRoute  == RouteEnvFor(A, AnchorReq, aTarget, anchorCase)
        aRec    == ReceiptFor(A, AnchorReq, aTarget, aRoute, anchorCase)
        aVer    == VerifyEnvFor(A, AnchorReq, aTarget, anchorCase)
        aRep    == CompleteFromEnvelopes(A, AnchorReq, aTarget, aRoute, aRec, aVer, TRUE)
        comb    == CombinePrimaryAndAnchor(Req, P, pRep, TRUE, A, aRep, TRUE)
    IN  PrintT("WD-ANCHOR-COMPLETE|" \o primaryCase \o "__" \o anchorCase
               \o "|" \o primaryCase
               \o "|" \o anchorCase
               \o "|" \o comb.satisfaction
               \o "|" \o comb.primarySatisfaction
               \o "|" \o comb.anchorSatisfaction
               \o "|" \o comb.attempted)
=============================================================================
