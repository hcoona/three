------------------------ MODULE ScopeViewOracle -----------------------------
EXTENDS ScopeView, TLC

Repo == <<>>
Area == <<"Area">>
Team == <<"Area", "Store">>
Member == <<"Area", "Store", "App">>
Sibling == <<"Peer">>
Roots == {Team, Member, Sibling}

VARIABLES requested, status, present
Init ==
    /\ requested \in BOOLEAN
    /\ status \in {"ok", "failed", "incomplete"}
    /\ present \in SUBSET {Repo, Team, Member}
Next == UNCHANGED <<requested, status, present>>

View == ProjectScopes(requested, status, Roots, present \cup {Area, Sibling})
Expected ==
    [r \in Roots \cup {Repo} |->
        CASE r = Repo -> present \cap {Repo}
          [] r = Team -> present \cap {Repo, Team}
          [] r = Member -> present
          [] OTHER -> {Sibling} \cup (present \cap {Repo})]
ExactView ==
    IF requested /\ status = "ok"
    THEN View = Expected
    ELSE DOMAIN View = {}

Bit(flag) == IF flag THEN 1 ELSE 0
Flags(roots) == <<Bit(Repo \in roots), Bit(Team \in roots), Bit(Member \in roots)>>
Emit ==
    PrintT(<<Bit(requested), status>> \o Flags(present) \o
           IF Member \in DOMAIN View THEN Flags(View[Member]) ELSE <<>>)

IgnoreStatus(ask, result) == ask
EveryParent(root, registered, suites) == Prefixes(root) \cap suites
=============================================================================
