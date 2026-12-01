-------------------------- MODULE CompositionTrace --------------------------
EXTENDS OfficialAnchorComposition

CONSTANT Frames
VARIABLE cursor

\* Match the receipt kernel actually retained by the composition quotient.
\* The separate single-port replay checks the primary command sequence itself.
SameEffects(commands, observed) ==
    /\ Len(commands) = Len(observed)
    /\ \A i \in 1..Len(commands) :
          /\ commands[i][1] = observed[i][1]
          /\ (commands[i][2] = "acknowledged") = (observed[i][2] = "acknowledged")

Members(seq) == {seq[i] : i \in 1..Len(seq)}

\* Check the observed receipt against the concrete publisher law before using
\* the quotient. A valid representative cannot justify an extra create when
\* the observed post-gate read already established the release container.
ReceiptMatches(p, req, target, route, status, refresh, cmds,
               observedRefresh, observedMissing, observedCmds) ==
    IF observedRefresh = "" THEN status = "not-required" /\ cmds = <<>>
    ELSE /\ status = "present"
         /\ \E obs \in ValidObsMaps(p) :
               /\ AggregateObsState(p, obs) = observedRefresh
               /\ MissingOps(p, obs) = Members(observedMissing)
               /\ IsValidSealedPubReceipt(p, req, target, route,
                    [status |-> "present", subject |-> req, coordinate |-> target.coordinate,
                     refreshed |-> obs, commands |-> observedCmds, pubFinalObs |-> UnobservedMap(p)])
         /\ (AggregateObsState(p, refresh) = ProofToken(p.proofMode)) =
            (observedRefresh = ProofToken(p.proofMode))
         /\ SameEffects(cmds, observedCmds)

Matches(f) ==
    /\ f.run = CurrentRequest.execution /\ f.phase = ctx
    /\ f.bound = (PrimaryTargetEnv.bound /\ AnchorTargetEnv.bound)
    /\ CASE ctx = "unpriv" ->
               /\ AggregateObsState(profile, preObs) = f.pre
               /\ AggregateObsState(AnchorProf, anchorPreObs) = f.anchorPre
               /\ MissingOps(AnchorProf, anchorPreObs) = Members(f.anchorMissing)
          [] ctx = "anchor-gate" ->
               ReceiptMatches(profile, CurrentRequest, PrimaryTargetEnv, PrimaryRouteEnv,
                              primaryStatus, primaryRefreshed, primaryCommands,
                              f.refresh, f.refreshMissing, f.cmds)
          [] ctx = "isolated-pub-anchor" -> primaryAtAnchorStatus = f.gateDelivery
          [] ctx = "verify" ->
               ReceiptMatches(AnchorProf, AnchorRequest, AnchorTargetEnv, AnchorRouteEnv,
                              anchorStatus, anchorRefreshed, anchorCommands,
                              f.anchorRefresh, f.anchorRefreshMissing, f.anchorCmds)
          [] ctx = "done" ->
               /\ retained
               /\ primaryAtVerifyStatus = f.delivery /\ anchorAtVerifyStatus = f.anchorDelivery
               /\ AggregateObsState(profile, primaryVerifyObs) = f.finalObs
               /\ AggregateObsState(AnchorProf, anchorVerifyObs) = f.anchorFinal
               /\ MissingOps(AnchorProf, anchorVerifyObs) = Members(f.anchorFinalMissing)
               /\ CurrentReport.satisfaction = f.satisfaction /\ CurrentReport.attempted = f.attempted
          [] OTHER -> TRUE

TraceInit ==
    /\ Init /\ profile = LiveReadStoreSubset /\ channel = "official" /\ mode = "live"
    /\ refEligible /\ notesReady /\ cursor = 1 /\ Matches(Frames[1])

TraceNext ==
    /\ cursor < Len(Frames) /\ cursor' = cursor + 1
    /\ Next /\ \E f \in {Frames[cursor + 1]} : Matches(f)'

Unreached == cursor < Len(Frames)
=============================================================================
