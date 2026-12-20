------------------------- MODULE EnrollmentOracle -------------------------
EXTENDS ModelEnrollment, TLC

Accepted == {"original","enrolled","fixture","failure","drift"}
Rejected == {"other","mixed","unbound","changed","linked","duplicate","malformed","swapped"}
Examples == Accepted \cup Rejected

\* Abstract the original family away from both sets. "fixture" is
\* already serial at discovery. In "drift" it becomes serial later.
Claim(s) ==
    [extra |-> CASE s \in {"original","fixture","swapped"} -> {}
                 [] s = "other" -> {"sibling"}
                 [] s = "mixed" -> {"extra","sibling"}
                 [] OTHER -> {"extra"},
     approved |-> IF s = "original" THEN {} ELSE {"extra"},
     current |-> s \notin {"unbound","changed","linked","duplicate","malformed"},
     agrees |-> s # "swapped"]

Drift(s,w) == s = "drift" /\ w \in {"independent","models"}
Report(s,w) ==
    [bound |-> ~Drift(s,w), closed |-> ~Drift(s,w), exited |-> TRUE,
     drained |-> TRUE, complete |-> ~Drift(s,w),
     failure |-> Drift(s,w) \/ (s = "failure" /\ w = "independent")]

NoEarlyLaunch == scenario \in Rejected =>
    ~bound /\ running = {} /\ finished = {} /\ \A w \in Slots : steps[w] = 0
Isolation ==
    /\ Cardinality(running) <= 2
    /\ "models" \in running \cup finished => {"regular","independent"} \subseteq finished
ExactAdmission ==
    Done => IF scenario \in Rejected THEN answer = Refusal
            ELSE /\ finished = Slots
                 /\ answer = CASE scenario = "drift" ->
                                   <<{"independent","models"},{"independent","models"},FALSE>>
                               [] scenario = "failure" -> <<{"independent"},{},FALSE>>
                               [] OTHER -> <<{},{},TRUE>>
Progress == <>Done
Emit ==
    IF Done THEN PrintT(<<scenario,IF answer = Refusal THEN "refused"
                                   ELSE IF answer[3] THEN "ok"
                                   ELSE IF answer[2] # {} THEN "incomplete" ELSE "failed">>)
    ELSE TRUE

AllowAll(p) == TRUE
AnyFamily(p) == p.extra = {} \/ p.extra \cap p.approved # {}
===========================================================================
