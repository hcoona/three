------------------------- MODULE CheckTestLocations -------------------------
EXTENDS ContextPaths

Group == <<"Checkout">>
Parent == <<"Checkout", "Orders">>
Child == <<"Checkout", "Orders", "Rules">>
Assets == <<"Checkout", "Orders", "src">>
Fixture == <<"Checkout", "Orders", "tests", "inputs">>
Outside == <<"Unowned">>
Bases == {Group, Parent, Child, Assets, Fixture, Outside}
Contents == {"data", "python", "typescript", "helper", "explicit"}

VARIABLES base, content, child, covered
Init ==
    /\ base = Parent /\ content = "explicit"
    /\ child = "valid" /\ covered = TRUE
Next ==
    \/ /\ base' \in Bases
       /\ UNCHANGED <<content, child, covered>>
    \/ /\ content' \in Contents
       /\ UNCHANGED <<base, child, covered>>
    \/ /\ child' \in {"valid", "invalid", "absent"}
       /\ UNCHANGED <<base, content, covered>>
    \/ /\ covered' = ~covered
       /\ UNCHANGED <<base, content, child>>

Checkout == [root |-> Group, rootKey |-> Group, kind |-> "group",
             id |-> "Checkout", idKey |-> "Checkout"]
Member(root, id) == [root |-> root, rootKey |-> root, kind |-> "component",
                     id |-> id, idKey |-> id, group |-> Group]
Orders == Member(Parent, "Orders")
Rules == Member(Child, IF child = "valid" THEN "Rules" ELSE "")
Nested == Member(Assets \o <<"tests", "Nested">>, "Nested")
Scopes == {Checkout, Orders, Nested} \cup (IF child = "absent" THEN {} ELSE {Rules})

\* Change the contents of the directory without changing its owner.
Suite == Append(base, "tests")
Name == CASE content = "data" -> "data.json"
          [] content = "python" -> "test_headers.py"
          [] content = "typescript" -> "price.spec.ts"
          [] OTHER -> "Support.csproj"
File == Append(Suite, Name)
IsProject == content \in {"helper", "explicit"}
Files == IF IsProject THEN {File} ELSE {}
Root == Boundary(Scopes, Suite)
Claim == [path |-> File, owner |-> Root, isPrimary |-> FALSE]
Claims == IF IsProject /\ Root # <<>> THEN {Claim} ELSE {}
Scan == Discovery(TRUE, Files, Claims, [p \in Files |-> "project"], [p \in Files |-> Root])
Confirmed == IF content = "explicit" THEN {File} ELSE {}
Report == CheckPlacement(Scan, Scopes, Confirmed)
Suites == LocalSuites(Scopes, {Parent, base})
Snapshot == [scopes |-> Scopes, complete |-> TRUE, tests |-> Suites,
             blocked |-> {}, authored |-> {}, readmes |-> {}]
Query(path) == Lookup(Snapshot, [path |-> path, via |-> {}, isDir |-> FALSE])

Direct == base \in {Group, Parent} \/ (base = Child /\ child # "absent")
Misplaced == content = "explicit" /\ ~Direct /\ base # Fixture
ExpectedPass == covered /\ child # "invalid" /\ ~Misplaced /\ ~(IsProject /\ base = Outside)

ExactLocations ==
    /\ Suites = IF Direct THEN {Parent, base} ELSE {Parent}
    /\ Report.misplaced = IF Misplaced THEN {File} ELSE {}
    /\ Registration(Files, Claims, Report, File) = IF Misplaced THEN {} ELSE Claims

TestVerdict ==
    Passes(TRUE, Scopes, Suites, covered /\ AccountedFor(Report)) = ExpectedPass

OrdinaryPaths ==
    LET sibling == Query(Append(Suite, "data.json"))
    IN  /\ Query(Append(Nested.root, "note.md")).owners = {Nested}
        /\ ~IsProject => Query(File) = sibling
        /\ CASE base = Outside \/ (base = Child /\ child = "invalid") -> sibling = NoLookup
             [] base = Group -> sibling.owners = {Checkout}
             [] base = Child /\ child = "valid" -> sibling.owners = {Rules}
             [] OTHER -> sibling.owners = {Orders}

EveryDirectory(ss, dirs) == dirs
RequireRunner(ss, dirs) == IF content = "explicit" THEN RegisteredRoots(ss) \cap dirs ELSE {}
GuessFromName == IF content \in {"explicit", "python", "typescript"} THEN {File} ELSE {}
AcceptMisplaced(ss, tests) == {}
HideSiblings(path) ==
    IF content = "python" /\ Suite \in Prefixes(path) THEN NoLookup
    ELSE Lookup(Snapshot, [path |-> path, via |-> {}, isDir |-> FALSE])
=============================================================================
