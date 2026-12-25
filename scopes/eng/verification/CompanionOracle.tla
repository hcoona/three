------------------------- MODULE CompanionOracle ---------------------------
EXTENDS ModelEnrollment, TLC

Pair == {"models","companion"}
Expected == {"regular","independent","models","companion"}
Rejected == {"oldOnly","wrongWave","mixedGrant","changed","subset","swapped"}
Cases == Rejected \cup {"ok","firstFailure","blockedFirst","blockedPeer",
                       "blockedModels","failedPeer","failedModels","both","drift"}

Claim(s) ==
    LET late == CASE s = "oldOnly" -> {}
                  [] s = "subset" -> {"x","y"}
                  [] OTHER -> {"x"}
        extra == CASE s = "wrongWave" -> {<<"independent","x">>}
                   [] s = "mixedGrant" -> {<<"companion","x">>, <<"companion","y">>}
                   [] OTHER -> {<<"companion","x">>}
    IN [extra |-> extra, approved |-> WaveGrants({"x"},late),
        current |-> s # "changed" /\ late \subseteq {"x"}, agrees |-> s # "swapped"]

\* One lost finish and a failed neighbor must survive together.
Absent(s,w) ==
    \/ s = "blockedFirst" /\ w = "independent"
    \/ s = "blockedPeer" /\ w = "companion"
    \/ s = "blockedModels" /\ w = "models"
Moved(s,w) == s = "drift" /\ w \in Pair
Report(s,w) ==
    [bound |-> ~Moved(s,w), complete |-> ~Moved(s,w),
     closed |-> ~Absent(s,w) /\ ~(s = "both" /\ w = "companion"),
     exited |-> ~Absent(s,w), drained |-> ~Absent(s,w),
     failure |-> Moved(s,w) \/ (s = "firstFailure" /\ w = "regular")
                \/ (s = "failedPeer" /\ w = "companion")
                \/ (s \in {"failedModels","both"} /\ w = "models")]

FailuresWanted ==
    CASE scenario = "firstFailure" -> {"regular"}
      [] scenario = "failedPeer" -> {"companion"}
      [] scenario \in {"failedModels","both"} -> {"models"}
      [] scenario = "drift" -> Pair
      [] OTHER -> {}
GapsWanted ==
    CASE scenario = "blockedFirst" -> {"independent"}
      [] scenario \in {"blockedPeer","both"} -> {"companion"}
      [] scenario = "blockedModels" -> {"models"}
      [] scenario = "drift" -> Pair
      [] OTHER -> {}

Isolation ==
    /\ (scenario \in Rejected => ~bound /\ running = {} /\ finished = {})
    /\ Cardinality(running) <= 2
    /\ ((running \cup finished) \cap Pair # {} =>
            {"regular","independent"} \subseteq finished)
    /\ \A w \in finished : steps[w] = 5

\* Project the terminal observations to the caller's four physical rows.
Order == [known |-> TRUE, inputs |-> Expected, attempt |-> scenario]
Row(w) == [Report(scenario,w) EXCEPT !.closed = @ /\ w \in finished]
Delivery(w) == [slot |-> w, closed |-> Row(w).closed /\ Row(w).drained,
                bound |-> Row(w).bound /\ Row(w).complete, exited |-> Row(w).exited]
Admitted == AdmitWorkers(TRUE,Order,Expected,
    [subject |-> Order,rows |-> <<Delivery("regular"),Delivery("independent"),
                                  Delivery("models"),Delivery("companion")>>])
ExactPair ==
    Done => IF scenario \in Rejected THEN answer = Refusal
            ELSE /\ finished = Expected
                 /\ answer = <<FailuresWanted,GapsWanted,scenario = "ok">>
                 /\ Admitted = (answer[2] = {})
Progress == <>Done

Bit(b) == IF b THEN 1 ELSE 0
Mask(ws) == <<Bit("regular" \in ws), Bit("independent" \in ws),
              Bit("models" \in ws), Bit("companion" \in ws)>>
Emit ==
    IF Done THEN
        IF answer = Refusal THEN PrintT(<<scenario,"refused">>)
        ELSE PrintT(<<scenario,IF answer[3] THEN "ok"
                              ELSE IF answer[2] = {} THEN "failed" ELSE "incomplete",
                      Mask(answer[1]),Mask(answer[2])>>)
    ELSE IF scenario = "ok" /\ Cardinality(running) = 2
            /\ (\A w \in running : steps[w] = 0)
         THEN PrintT(Mask(running)) ELSE TRUE

\* Forget which overlap was granted, race the remaining first worker,
\* close on exit before EOF, or publish without the companion.
AnyWave(p) == \A item \in p.extra : \E grant \in p.approved : item[2] = grant[2]
AfterRegular(w,done) == IF w = "companion" THEN "regular" \in done
                         ELSE w # "models" \/ FirstWave \subseteq done
OnExit(w) == steps[w] >= 4
ForgetCompanion(done) == Expected \ {"companion"} \subseteq done
=============================================================================
