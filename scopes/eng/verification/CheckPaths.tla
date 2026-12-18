----------------------------- MODULE CheckPaths -----------------------------
EXTENDS ContextPaths

Group == <<"Checkout">>
Parent == <<"Checkout", "Orders">>
Child == <<"Checkout", "Orders", "Rules">>
Roots == {Group, Parent, Child}
Suite(r) == Append(r, "tests")
Docs == Append(Child, "docs")
Note == Append(Docs, "note.md")

\* Each row names the expected boundary, local suite membership and
\* ordered instruction locations, independently of prefix selection.
Row(path, isDir, root, inSuite, guides) ==
    [path |-> path, via |-> {}, isDir |-> isDir, root |-> root,
     inSuite |-> inSuite, guides |-> guides]
G == << <<>>, Group >>
P == Append(G, Parent)
C == Append(P, Child)
Main == Row(Parent \o <<"src", "Order.cs">>, FALSE, Parent, FALSE, P)
Rule == Row(Child \o <<"src", "Rule.cs">>, FALSE, Child, FALSE, C)
\* Rules/docs/../src/Rule.cs visits docs but does not inherit its instructions.
ViaDocs == [Rule EXCEPT !.via = {Docs}]
Cases == {
    Main, Rule, ViaDocs,
    Row(Child, TRUE, Child, FALSE, C),
    Row(Note, FALSE, Child, FALSE, Append(C, Docs)),
    Row(Group \o <<"OrdersExtra", "note.md">>, FALSE, Group, FALSE, G),
    Row(Parent \o <<"tests-old", "note.md">>, FALSE, Parent, FALSE, P),
    Row(Parent \o <<"src", "tests", "data">>, FALSE, Parent, FALSE, P),
    Row(Suite(Parent), TRUE, Parent, TRUE, Append(P, Suite(Parent))),
    Row(Append(Suite(Group), "case"), FALSE, Group, TRUE, Append(G, Suite(Group))),
    Row(Append(Suite(Parent), "case"), FALSE, Parent, TRUE, Append(P, Suite(Parent))),
    Row(Append(Suite(Child), "case"), FALSE, Child, TRUE, Append(C, Suite(Child)))
}

VARIABLES query, child, suites, obstruction, hasReadmes, localRules
Init ==
    /\ query = Main /\ child = "valid" /\ suites = Roots
    /\ obstruction = {} /\ hasReadmes = FALSE /\ localRules = FALSE
Next ==
    \/ /\ query' \in Cases
       /\ UNCHANGED <<child, suites, obstruction, hasReadmes, localRules>>
    \/ /\ child' \in {"valid", "invalid", "competing"}
       /\ UNCHANGED <<query, suites, obstruction, hasReadmes, localRules>>
    \/ /\ suites' \in SUBSET Roots
       /\ UNCHANGED <<query, child, obstruction, hasReadmes, localRules>>
    \/ /\ obstruction' \in {{}, {Docs}, {Note}}
       /\ UNCHANGED <<query, child, suites, hasReadmes, localRules>>
    \/ /\ hasReadmes' = ~hasReadmes
       /\ UNCHANGED <<query, child, suites, obstruction, localRules>>
    \/ /\ localRules' = ~localRules
       /\ UNCHANGED <<query, child, suites, obstruction, hasReadmes>>

Member(root, id) == [root |-> root, rootKey |-> root, kind |-> "component",
                     id |-> id, idKey |-> id, group |-> Group]
Checkout == [root |-> Group, rootKey |-> Group, kind |-> "group",
             id |-> "Checkout", idKey |-> "Checkout"]
Orders == Member(Parent, "Orders")
Rules == Member(Child, "Orders.Rules")
Scopes ==
    {Checkout, Orders} \cup
        CASE child = "invalid" -> {Member(Child, "")}
          [] child = "competing" -> {Rules, Member(Child, "Duplicate")}
          [] OTHER -> {Rules}

Absent == {Suite(r) : r \in Roots \ suites}
Authored ==
    IF localRules THEN {<<>>} \cup Roots \cup {Suite(r) : r \in suites}
                       \cup (IF obstruction = {Docs} THEN {} ELSE {Docs})
    ELSE {<<>>}
Snapshot ==
    [complete |-> TRUE, scopes |-> Scopes, tests |-> suites,
     blocked |-> obstruction \cup Absent \cup {Append(d, "case") : d \in Absent},
     authored |-> Authored,
     readmes |-> IF hasReadmes THEN suites ELSE {}]
Answer == Lookup(Snapshot, query)

Unavailable ==
    \/ query.path = Note /\ obstruction # {}
    \/ query = ViaDocs /\ obstruction = {Docs}
    \/ query.inSuite /\ query.root \notin suites
UnresolvedChild == query.root = Child /\ child # "valid"
Expected == CASE query.root = Child -> Rules
              [] query.root = Parent -> Orders
              [] OTHER -> Checkout

BlockedPaths == Unavailable => Answer = NoLookup
NearestOwner ==
    ~Unavailable =>
        IF UnresolvedChild THEN Answer = NoLookup
        ELSE /\ Answer.owners = {Expected}
             /\ Answer.tests = {query.root} \cap suites
InheritedGuidance ==
    ~Unavailable /\ ~UnresolvedChild =>
        /\ Answer.instructions = IF localRules THEN query.guides ELSE << <<>> >>
        /\ Answer.readmes = IF query.inSuite /\ hasReadmes THEN {query.root} ELSE {}

\* Negative configurations change one observation at a time.
CheckLeafOnly(q, blocked) == q.path \notin blocked
DropVisited(q, blocked) == Prefixes(q.path) \cap blocked = {}
SkipInvalidChild(ss) == {s.root : s \in ss \ (Unresolved(ss) \cup Conflicts(ss))}
ReverseGuidance(path) ==
    [i \in 1..(Len(path) + 1) |-> SubSeq(path, 1, Len(path) + 1 - i)]
AlwaysShowReadme(dir, localTests, readmes) == localTests \cap readmes
=============================================================================
