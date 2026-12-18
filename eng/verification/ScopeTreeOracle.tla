-------------------------- MODULE ScopeTreeOracle --------------------------
EXTENDS ScopeView, TLC

\* All five choices are independent. Each initial state is one verified input.
VARIABLES grouped, nested, helper, publicLib, partner
Init ==
    /\ grouped \in BOOLEAN /\ nested \in BOOLEAN /\ helper \in BOOLEAN
    /\ publicLib \in BOOLEAN /\ partner \in {"Orders", "Rules"}
Next == UNCHANGED <<grouped, nested, helper, publicLib, partner>>

Repo == <<>>
Area == <<"Area">>
Team == Append(Area, "Checkout")
GroupPath == IF grouped THEN Team ELSE Repo
Container == IF grouped THEN Team ELSE Area
Orders == Append(Container, "Orders")
Rules == Append(IF nested THEN Orders ELSE Container, "Rules")
Peer == <<"Independent">>
Joint == Append(Area, "Settlement")
Command == <<"app", "private">>
Library == <<"lib", IF publicLib THEN "public" ELSE "private">>

Component(r, g, uses) == [kind |-> "component", root |-> r, group |-> g, uses |-> uses]
Scopes ==
    {Component(Orders, GroupPath, <<Command>>),
     Component(Rules, GroupPath, <<Command, Library>>),
     Component(Peer, Repo, <<>>),
     [kind |-> "joint-contract", root |-> Joint, refs |-> <<partner, "Peer">>]}
    \cup (IF grouped THEN {[kind |-> "group", root |-> Team]} ELSE {})

Main(r, p) == [owner |-> r, path |-> p, isPrimary |-> TRUE]
Support(r) == [owner |-> r, path |-> "tests/Support.csproj", isPrimary |-> FALSE]
Claims ==
    {Main(Orders, "src/Orders.csproj"), Main(Rules, "src/Rules.csproj"),
     Main(Peer, "Peer.csproj"), Support(Joint)}
    \cup (IF grouped THEN {Support(Team)} ELSE {})
    \cup (IF helper THEN {Support(Rules)} ELSE {})

Tree == ScopeTree(Scopes, Claims)
ExactRelations ==
    /\ DOMAIN Tree = {Repo, Orders, Rules, Peer, Joint} \cup (IF grouped THEN {Team} ELSE {})
    /\ \A r \in DOMAIN Tree :
        /\ Tree[r].parents =
             CASE r = Repo -> {}
               [] r = Rules /\ nested -> {Orders}
               [] OTHER -> IF r \in {Orders, Rules} THEN {GroupPath} ELSE {Repo}
        /\ Tree[r].group = IF r \in {Orders, Rules} THEN GroupPath ELSE Repo
        /\ Tree[r].refs = IF r = Joint THEN <<partner, "Peer">> ELSE <<>>
        /\ Tree[r].uses = CASE r = Rules -> <<Command, Library>>
                            [] r = Orders -> <<Command>>
                            [] OTHER -> <<>>
        /\ Tree[r].projects = {c \in Claims : c.owner = r}

Bit(flag) == IF flag THEN 1 ELSE 0
\* Encode the two possible project roles in this fixture, not a sort order.
Wire(r) ==
    LET row == Tree[r]
        primary == {c \in row.projects : c.isPrimary}
    IN <<r, row.kind,
         IF row.parents = {} THEN "-" ELSE CHOOSE p \in row.parents : TRUE,
         row.group, IF primary = {} THEN "" ELSE (CHOOSE c \in primary : TRUE).path,
         Bit(Support(r) \in row.projects), row.uses, row.refs>>
Emit ==
    PrintT(<<Bit(grouped), Bit(nested), Bit(helper), Bit(publicLib), partner,
             Wire(Repo), Wire(Orders), Wire(Rules), Wire(Peer), Wire(Joint)>>
           \o IF grouped THEN <<Wire(Team)>> ELSE <<>>)

\* Wrong: navigate by direct group, or count every descendant's project.
Flatten(ss, r) ==
    IF r = <<>> THEN {}
    ELSE LET s == CHOOSE n \in ss : n.root = r
         IN IF s.kind = "component" THEN {s.group} ELSE {<<>>}
RollUp(cs, r) == {c \in cs : r \in Prefixes(c.owner)}
=============================================================================
