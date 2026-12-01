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

ReceiptMatches(p, status, refresh, cmds, observedRefresh, observedCmds) ==
    IF observedRefresh = "" THEN status = "not-required" /\ cmds = <<>>
    ELSE /\ status = "present"
         /\ (AggregateObsState(p, refresh) = ProofToken(p.proofMode)) =
            (observedRefresh = ProofToken(p.proofMode))
         /\ SameEffects(cmds, observedCmds)

Members(seq) == {seq[i] : i \in 1..Len(seq)}

Matches(f) ==
    /\ f.run = CurrentRequest.execution /\ f.phase = ctx
    /\ f.bound = (PrimaryTargetEnv.bound /\ AnchorTargetEnv.bound)
    /\ CASE ctx = "unpriv" ->
               /\ AggregateObsState(profile, preObs) = f.pre
               /\ AggregateObsState(AnchorProf, anchorPreObs) = f.anchorPre
               /\ MissingOps(AnchorProf, anchorPreObs) = Members(f.anchorMissing)
          [] ctx = "anchor-gate" ->
               ReceiptMatches(profile, primaryStatus, primaryRefreshed, primaryCommands,
                              f.refresh, f.cmds)
          [] ctx = "isolated-pub-anchor" -> primaryAtAnchorStatus = f.gateDelivery
          [] ctx = "verify" ->
               ReceiptMatches(AnchorProf, anchorStatus, anchorRefreshed, anchorCommands,
                              f.anchorRefresh, f.anchorCmds)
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
