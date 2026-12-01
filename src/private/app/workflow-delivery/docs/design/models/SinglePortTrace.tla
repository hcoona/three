-------------------------- MODULE SinglePortTrace --------------------------
EXTENDS ReleaseComponentProtocol

\* One observed envelope per frame, in a single Official live execution. Empty
\* refresh and finalObs mean the corresponding observation was not supplied.
CONSTANT Frames
VARIABLE cursor

Observed(obs) ==
    LET value == AggregateObsState(profile, obs)
    IN IF value = "version-received" THEN "store-accepted" ELSE value

FrameMatches(frame) ==
    /\ frame.run = 1 /\ Len(history) = 0
    /\ frame.phase = ctx
    /\ frame.bound = TargetEnv.bound
    /\ frame.pre = Observed(preObs)
    /\ IF frame.phase = "unpriv" THEN
           /\ frame.cmds = <<>> /\ frame.refresh = ""
           /\ frame.delivery = "not-required" /\ frame.finalObs = ""
       ELSE
           /\ IF frame.delivery = "present" THEN
                  /\ pubReceiptStatus = "present"
                  /\ (ctx # "isolated-pub-primary" \/ pubSubphase = "pub-seal")
                  /\ frame.cmds = pubCommands
                  /\ frame.refresh = Observed(pubRefreshed)
              ELSE IF frame.delivery = "lost" THEN
                  /\ pubReceiptStatus = "lost"
                  /\ frame.cmds = <<>> /\ frame.refresh = ""
              ELSE
                  /\ frame.delivery = "not-required"
                  /\ pubReceiptStatus = "not-required"
                  /\ frame.cmds = <<>> /\ frame.refresh = ""
           /\ IF frame.phase = "done" THEN
                  frame.finalObs = Observed(verifyObs)
              ELSE frame.finalObs = ""

TraceInit ==
    /\ Init
    /\ profile = LiveReadStoreSubset /\ channel = "official" /\ mode = "live"
    /\ leftValid /\ refEligible /\ clearance = "first"
    /\ Len(Frames) > 0 /\ cursor = 1
    /\ FrameMatches(Frames[cursor])

TraceNext ==
    /\ Next
    /\ \/ /\ cursor < Len(Frames)
          /\ cursor' = cursor + 1
          /\ \E f \in {Frames[cursor + 1]} : FrameMatches(f)'
       \/ /\ ctx' = "isolated-pub-primary"
          /\ cursor' = cursor

Unreached == cursor < Len(Frames)
=============================================================================
