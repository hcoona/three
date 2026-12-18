---------------------------- MODULE CIEvidence ------------------------------
\* CI-001. Reports cannot define the scope against which they are measured.
Required(commits) ==
    {<<"files">>, <<"repository">>, <<"models">>, <<"native">>}
    \cup {<<"message", id>> : id \in commits}

\* CI-002. One candidate for the request. Inputs and retries vary by check.
Subject(request, c) ==
    [candidate |-> request.candidate, check |-> c, inputs |-> request.inputs[c],
     attempt |-> request.attempts[c], known |-> c \in request.identified]

Matches(wanted, report) == wanted.known /\ wanted = report.subject

\* A partial check can establish a failure but cannot establish a pass.
Verified(report) ==
    IF report.complete THEN {report.outcome}
    ELSE {"inconclusive"} \cup ({report.outcome} \cap {"failed"})

Findings(report) ==
    IF report.located THEN Verified(report) ELSE {"inconclusive"}

Outcomes(wanted, reports) ==
    UNION {Findings(r) : r \in {p \in reports : Matches(wanted, p)}}

\* CI-003. A conflicting failure is both a finding and a gap.
Conclusive(results) == results \in {{"passed"}, {"failed"}}
Success(complete, failures, gaps) == complete /\ failures = {} /\ gaps = {}

Assess(request, reports) ==
    LET checks == Required(request.commits)
        results == [c \in checks |-> Outcomes(Subject(request, c), reports)]
        failures == {c \in checks : "failed" \in results[c]}
        gaps == {c \in checks : ~Conclusive(results[c])}
    IN [passed |-> Success(request.complete, failures, gaps),
        scopeKnown |-> request.complete, failures |-> failures, gaps |-> gaps]
=============================================================================
