---------------------- MODULE CompletionEvidence -------------------------
EXTENDS CIEvidence

\* ENG-015. "passed" is an input from a completed, independently
\* identified publication, not a new decision about its raw cases.
SameAttempt(p) == Matches(p.wanted, p.report)
SameWork(p) == p.clean /\ p.merge /\ p.current
Delivered(p) == p.receipt /\ p.bytes /\ p.exit
ReviewMatches(p) == p.reviewPair /\ p.reviewDigest
Job(p) ==
    IF ~p.selected THEN "missing"
    ELSE IF ~Delivered(p) THEN "unavailable"
    ELSE IF ~SameAttempt(p) \/ ~SameWork(p) THEN "stale"
    ELSE "matched"
Review(p) ==
    IF Job(p) # "matched" THEN "unbound"
    ELSE IF ~p.review THEN "missing"
    ELSE IF ~ReviewMatches(p) THEN "stale"
    ELSE IF p.concerns THEN "open"
    ELSE "referenced"

\* A quiet handoff means no further prompt. It cannot grant approval.
Quiet(matched, passed, reviewed) == matched /\ passed /\ reviewed
Describe(p) ==
    LET matched == Job(p) = "matched"
    IN [job |-> Job(p), review |-> Review(p),
        quiet |-> Quiet(matched,p.report.passed,Review(p) = "referenced"),
        failure |-> matched /\ p.report.failure,
        gap |-> matched /\ p.report.gap]
===========================================================================
