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

\* ENG-006. Only after full verification: each root identifies one scope.
\* The empty sequence denotes the repository in a parent link, but
\* denotes absence in a group field. A group cannot be the repository.
Enclosing(scopes, root) ==
    IF root = <<>> THEN {}
    ELSE {Boundary(scopes, SubSeq(root, 1, Len(root) - 1))}

OwnClaims(claims, root) == {c \in claims : c.owner = root}

ScopeTree(scopes, claims) ==
    LET nodes == scopes \cup {[kind |-> "repository", root |-> <<>>]}
    IN [r \in RegisteredRoots(nodes) |->
          LET s == CHOOSE n \in nodes : n.root = r
          IN [kind |-> s.kind, parents |-> Enclosing(scopes, r),
              group |-> IF s.kind = "component" THEN s.group ELSE <<>>,
              projects |-> OwnClaims(claims, r),
              uses |-> IF s.kind = "component" THEN s.uses ELSE <<>>,
              refs |-> IF s.kind = "joint-contract" THEN s.refs ELSE <<>>]]
=============================================================================
