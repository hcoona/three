---------------------------- MODULE ScopeView ------------------------------
EXTENDS CommandResults

\* ENG-005. A suite is represented by the root of its owner, as in
\* ContextPaths. The empty sequence is the explicit repository scope.
Visible(requested, status) == requested /\ status = "ok"
Eligible(owner, registered, suites) ==
    Prefixes(owner) \cap (registered \cup {<<>>}) \cap suites

ProjectScopes(requested, status, registered, suites) ==
    IF Visible(requested, status)
    THEN [r \in registered \cup {<<>>} |-> Eligible(r, registered, suites)]
    ELSE [r \in {} |-> {}]
=============================================================================
