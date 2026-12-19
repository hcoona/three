--------------------------- MODULE TraceEvidence ----------------------------
EXTENDS FiniteSets, Sequences

\* PLATFORM-003. One attempt, one selected executable and one checkout.
\* Each value stands for the entire declaration, including owner and links.
Values(rows) == {rows[i] : i \in DOMAIN rows}
Exact(expected, rows) ==
    /\ Values(rows) = expected
    /\ Len(rows) = Cardinality(expected)
Completed(exit, status) == exit = 0 /\ status = "ok"
Qualified(links, observed) == links = observed
\* A matching file-owner string is not evidence of a matching suite.
\* For each automated route check joining the supplied scope facts.
Witness(owner, suites) ==
    /\ owner \in DOMAIN suites.direct
    /\ suites.direct[owner] \in suites.eligible
    /\ suites.direct[owner] = suites.prefix
Admit(expected, rows, exit, status, links, observed, suites) ==
    /\ Qualified(links, observed)
    /\ Witness(observed.suite, suites)
    /\ Completed(exit, status)
    /\ Exact(expected, rows)
=============================================================================
