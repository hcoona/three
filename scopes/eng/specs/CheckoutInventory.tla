-------------------------- MODULE CheckoutInventory -------------------------
EXTENDS CatalogOwnership

\* Inputs are candidate paths. Local additions have passed ignore filtering.
ToInspect(tracked, additions, claims) ==
    tracked \cup additions \cup PathsOf(claims)

\* A known file with unreadable contents has outcome "unresolved".
\* A path without an observation cannot establish either presence or absence.
Observed(paths, evidence) ==
    {p \in paths \cap DOMAIN evidence : evidence[p] # "absent"}

Enumerated(covered, paths, evidence) == covered /\ paths \subseteq DOMAIN evidence

Inventory(covered, tracked, additions, claims, evidence, owners) ==
    LET paths == ToInspect(tracked, additions, claims)
    IN Discovery(Enumerated(covered, paths, evidence), Observed(paths, evidence),
                 claims, evidence, owners)
=============================================================================
