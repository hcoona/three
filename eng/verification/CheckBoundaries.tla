-------------------------- MODULE CheckBoundaries --------------------------
EXTENDS ContextPaths

\* Change the catalog map independently of the child's directory.
VARIABLES placement, relative, covered
Placements == {"standalone", "groupChild", "member", "escaped",
               "directMember", "unlistedMember"}
Reserved == {<<"tests">>, <<"tests", "Nested">>, <<"tests", "Unit", "Nested">>,
             <<"Tests", "Nested">>}
Locations == Reserved \cup {<<"Rules">>, <<"tests-old">>, <<"src", "tests", "Nested">>}
Init == placement = "standalone" /\ relative = <<"Rules">> /\ covered = TRUE
Next ==
    \/ /\ placement' \in Placements
       /\ UNCHANGED <<relative, covered>>
    \/ /\ relative' \in Locations
       /\ UNCHANGED <<placement, covered>>
    \/ /\ covered' = ~covered
       /\ UNCHANGED <<placement, relative>>

Component(root, id, group) ==
    [root |-> root, rootKey |-> root, kind |-> "component",
     id |-> id, idKey |-> id, group |-> group]
Group(root) == [root |-> root, rootKey |-> root, kind |-> "group",
                id |-> root, idKey |-> root]
Checkout == Group(<<"Checkout">>)
Parent ==
    CASE placement \in {"directMember", "unlistedMember"} -> Checkout
      [] placement \in {"member", "escaped"} ->
            Component(<<"Checkout", "Orders">>, "Orders", Checkout.root)
      [] OTHER -> Component(<<"Orders">>, "Orders", <<>>)
Child ==
    LET path == Parent.root \o relative
        scope == IF placement = "groupChild" THEN Group(path)
                 ELSE Component(path, "Rules", IF placement \in {"member", "directMember"}
                                             THEN Checkout.root ELSE <<>>)
    IN IF Head(relative) = "Tests"
       THEN [scope EXCEPT !.rootKey = Parent.rootKey \o [relative EXCEPT ![1] = "tests"]]
       ELSE scope
Scopes == {Parent, Child} \cup
          (IF placement \in {"member", "escaped"} THEN {Checkout} ELSE {})

Tests == Append(Parent.root, "tests")
Snapshot == [complete |-> TRUE, scopes |-> Scopes, tests |-> {Parent.root}, blocked |-> {},
             authored |-> {}, readmes |-> {Parent.root}]
At(path, isDir) == Lookup(Snapshot, [path |-> path, isDir |-> isDir, via |-> {}])
Answer == At(Parent.root, TRUE)
Clash == relative \in Reserved
AtTestRoot == relative = <<"tests">>
Mismatch == placement \in {"escaped", "unlistedMember"}

CatalogAgreement ==
    /\ GroupMismatches(Scopes) = IF Mismatch THEN {Child} ELSE {}
    /\ TestRootClashes(Scopes) = IF Clash THEN {Child} ELSE {}
    /\ Passes(TRUE, Scopes, Snapshot.tests, covered) = (covered /\ ~Mismatch /\ ~Clash)
    /\ At(Child.root, TRUE).owners = IF Mismatch \/ Clash THEN {} ELSE {Child}
    /\ At(Append(Child.root, "note.md"), FALSE).owners = IF Mismatch \/ Clash THEN {} ELSE {Child}
    /\ Answer.owners = {Parent}

\* Query the returned directory and a real path below it. A root key
\* alone cannot establish that both lookups select the same owner.
SuiteRoundTrip ==
    /\ Answer.tests = IF Clash THEN {} ELSE {Parent.root}
    /\ At(Tests, TRUE).owners = IF AtTestRoot THEN {} ELSE {Parent}
    /\ LET sibling == At(Append(Tests, "README.md"), FALSE)
       IN /\ sibling.owners = IF AtTestRoot THEN {} ELSE {Parent}
          /\ sibling.readmes = IF AtTestRoot THEN {} ELSE {Parent.root}

AllowSuiteRoots(ss) == {}
AllowSuiteChildren(a, s) == s.rootKey = Append(a.rootKey, "tests")
IgnoreMembership(ss) == {}
AdvertiseClash(ss, root, present) == IF present THEN {root} ELSE {}
=============================================================================
