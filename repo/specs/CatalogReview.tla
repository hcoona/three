-------------------------- MODULE CatalogReview -----------------------------
\* GROUP-005. Only a complete, valid inventory can supply a set of IDs.
\* A failed comparison carries no claims about additions or removals.
Ids(snapshot) == {p.id : p \in snapshot.components}

Changes(base, candidate) ==
    IF base.valid /\ candidate.valid
    THEN [known |-> TRUE,
          removed |-> Ids(base) \ Ids(candidate),
          added |-> Ids(candidate) \ Ids(base)]
    ELSE [known |-> FALSE, removed |-> {}, added |-> {}]

\* A policy asks for one supported use. The empty set signals a gap.
Audience(component, use) ==
    IF use \in DOMAIN component.contracts THEN {component.contracts[use]} ELSE {}
=============================================================================
