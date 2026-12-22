--------------------------- MODULE AptRepository ---------------------------
EXTENDS AptPackages

\* A client can publish, learn that its request succeeded, or pin a single
\* coherent snapshot. Learning the outcome can occur long after publication.
VARIABLES catalogs, acknowledged, pinned
vars == <<catalogs, acknowledged, pinned>>

Init ==
    /\ catalogs = [s \in Suites |-> InitialCatalog(s)]
    /\ acknowledged = {}
    /\ pinned = {}

Publish(p) ==
    LET s == Requests[p].suite IN
    /\ \A t \in Suites : Compatible(Entries(catalogs[t]), Package(p))
    /\ catalogs' = [catalogs EXCEPT ![s] = AddPackage(@, p)]
    /\ UNCHANGED <<acknowledged, pinned>>

Confirm(p) ==
    /\ Contains(catalogs[Requests[p].suite], p)
    /\ acknowledged' = acknowledged \cup {p}
    /\ UNCHANGED <<catalogs, pinned>>

Observe(s) ==
    /\ catalogs[s] # EmptyCatalog
    /\ pinned' = {View(s, catalogs[s])}
    /\ UNCHANGED <<catalogs, acknowledged>>

Next == \/ \E p \in Publishers : Publish(p) \/ Confirm(p)
        \/ \E s \in Suites : Observe(s)
Spec == Init /\ [][Next]_vars

TypeOK ==
    /\ catalogs \in [Suites -> Catalogs]
    /\ acknowledged \subseteq Publishers
    /\ pinned \subseteq [suite : Suites, catalog : Catalogs]

IdentityAgrees ==
    LET all == UNION {Entries(catalogs[s]) : s \in Suites} IN
    \A pkg \in all : Compatible(all, pkg)

AcknowledgedPresent ==
    \A p \in acknowledged : Contains(catalogs[Requests[p].suite], p)

AppendOnly ==
    [][\A s \in Suites, slot \in Slots :
          catalogs[s][slot] \subseteq catalogs'[s][slot]]_vars
=============================================================================
