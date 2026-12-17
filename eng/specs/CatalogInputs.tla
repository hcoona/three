---------------------------- MODULE CatalogInputs ---------------------------
EXTENDS CatalogOwnership

\* ENG-001 and ENG-002 share the export and primary project evidence.
\* The observations are independent. A failed evaluator can emit valid JSON.
AcceptExport(result) ==
    /\ result.succeeded
    /\ result.singleDocument
    /\ result.conforms

\* An absent or invalid declaration has no usable ID. An unreadable
\* declaration or a missing observation could conceal a competing ID.
CompleteClaims(result, claims, observations) ==
    /\ AcceptExport(result)
    /\ \A path \in PrimaryProjects(claims) :
        /\ path \in DOMAIN observations
        /\ observations[path] \in {"named", "absent", "invalid"}
=============================================================================
