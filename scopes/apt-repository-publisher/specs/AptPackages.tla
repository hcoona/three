---------------------------- MODULE AptPackages ----------------------------
CONSTANTS Requests, Seed

\* One logical request per publisher. A slot identifies a component and a
\* binary index. A package identity stands for (name, version, architecture).
Publishers == DOMAIN Requests
Inputs == Seed \cup {Requests[p] : p \in Publishers}
Suites == {r.suite : r \in Inputs}
Slots == UNION {r.slots : r \in Inputs}
BytesOf(r) == [id |-> r.id, digest |-> r.digest]
Package(p) == BytesOf(Requests[p])
Packages == {BytesOf(r) : r \in Inputs}

ASSUME /\ Publishers # {}
       /\ \A r \in Inputs : r.slots # {}
       /\ \A a, b \in Seed : a.id = b.id => a.digest = b.digest

EmptyCatalog == [slot \in Slots |-> {}]
InitialCatalog(s) ==
    [slot \in Slots |-> {BytesOf(r) : r \in {i \in Seed : i.suite = s /\ slot \in i.slots}}]
Catalogs == [Slots -> SUBSET Packages]
Entries(catalog) == UNION {catalog[slot] : slot \in Slots}
View(suite, catalog) == [suite |-> suite, catalog |-> catalog]

Compatible(bytes, pkg) ==
    \A other \in bytes : other.id = pkg.id => other.digest = pkg.digest

Contains(catalog, p) ==
    \A slot \in Requests[p].slots : Package(p) \in catalog[slot]

AddPackage(catalog, p) ==
    [slot \in Slots |-> IF slot \in Requests[p].slots
                        THEN catalog[slot] \cup {Package(p)}
                        ELSE catalog[slot]]
=============================================================================
