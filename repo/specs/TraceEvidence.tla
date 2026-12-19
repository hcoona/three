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
Admit(expected, rows, exit, status, links, observed) ==
    /\ Qualified(links, observed)
    /\ Completed(exit, status)
    /\ Exact(expected, rows)
=============================================================================
