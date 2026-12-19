--------------------------- MODULE Traceability -----------------------------
EXTENDS ScopeView

\* ENG-008. Inputs have already been observed in one stable checkout.
\* A key includes the declaring owner, independent of the witness owner.
SameKey(a, b) == a.owner = b.owner /\ a.id = b.id
Current(d) == d.liveRule
AllowedTest(r, roots, suites) ==
    r.manual \/ r.suite \in Eligible(r.owner, roots, suites)
Bound(d, routes) ==
    /\ Current(d)
    /\ \E r \in routes : SameKey(d.target, r) /\ (~d.test \/ ~r.manual)

Guides(scope, roots) == Prefixes(scope) \cap roots
References(r, query) == query.file \in r.files
TraceView(roots, suites, routes, active, query, complete) ==
    LET valid == /\ \A r \in routes : AllowedTest(r, roots, suites)
                 /\ \A d \in active : Bound(d, routes)
        status == Status(complete, valid)
        chain == IF query.all THEN roots ELSE Guides(query.owner, roots)
        decisions == {d \in active : d.owner \in chain}
        selected == {r \in routes :
            \/ query.all \/ r.owner = query.owner \/ References(r, query)
            \/ \E d \in decisions : SameKey(d.target, r)}
    IN [status |-> status,
        guides |-> IF status = "ok" THEN chain ELSE {},
        decisions |-> IF status = "ok" THEN decisions ELSE {},
        routes |-> IF status = "ok" THEN selected ELSE {}]
=============================================================================
