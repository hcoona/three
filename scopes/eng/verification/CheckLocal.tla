------------------------------ MODULE CheckLocal -----------------------------
EXTENDS CheckProtocol

\* Cross the local path, deployment and directory contracts with a
\* readable or unreadable competing primary. Exercise the same protocol.
TypedQueries == {"groupTest", "memberTest"}
LocalCases ==
    [command : {"copy", "manifestCopy", "changed", "independentUse", "independentTextUse", "otherRecord",
                "unreadable", "prohibited", "missingSuiteConflict", "suiteConflict"},
     export : {"valid"}, peer : {"distinct", "unknown"}]
    \cup [command : TypedQueries, export : {"valid"}, peer : {"distinct"}]

\* The group and its member have the same ID text and project path.
Team == <<"Checkout">>
Member == Append(Team, "Worker")
Unit(root) == root \o <<"tests", "Unit.csproj">>
TypedFacts(mode) ==
    LET group == [kind |-> "group", root |-> Team, rootKey |-> Team,
                  id |-> "Checkout", idKey |-> "Checkout"]
        member == [Component(Member, "Checkout") EXCEPT !.group = Team]
        primary == Append(Member, "Checkout.csproj")
        tests == {Unit(Team), Unit(Member)}
        files == tests \cup {primary}
    IN [evaluation |-> [succeeded |-> TRUE, singleDocument |-> TRUE, conforms |-> TRUE],
        query |-> [path |-> IF mode = "groupTest" THEN Unit(Team) ELSE Unit(Member),
                   isDir |-> FALSE, via |-> {}, candidate |-> TRUE],
        scopes |-> {group, member},
        claims |-> {Claim(primary, Member, TRUE), Claim(Unit(Team), Team, FALSE),
                    Claim(Unit(Member), Member, FALSE)},
        identities |-> [p \in {primary} |-> "named"],
        files |-> [p \in files |-> "project"],
        owners |-> [p \in files |-> IF p = Unit(Team) THEN Team ELSE Member],
        declaredTests |-> tests,
        directories |-> [p \in {Team, Member, Append(Team, "tests"), Append(Member, "tests")} |-> "directory"],
        blocked |-> {}, unreadable |-> {}, guidanceComplete |-> TRUE,
        deployments |-> [p \in {} |-> ""], digest |-> "", projectUse |-> FALSE,
        tracked |-> files, added |-> {}, covered |-> TRUE]

TypedExpected(mode) ==
    LET kind == IF mode = "groupTest" THEN "group" ELSE "component"
        root == IF mode = "groupTest" THEN Team ELSE Member
    IN [body |-> [status |-> "ok", answer |-> {<<kind, "Checkout">>}, tests |-> {root},
                  project |-> {[path |-> <<"tests", "Unit.csproj">>, primary |-> FALSE]}],
        exit |-> 0]

Skill == Orders \o <<".agents", "skills", "review-adr">>
Text == Append(Skill, "SKILL.md")
Manifest == Append(Skill, "apm.yml")
Extra == Append(Suite, "Nested")
Missing == Append(Extra, "Nested.csproj")

LocalFacts(r) ==
    IF r.command \in TypedQueries THEN TypedFacts(r.command) ELSE
    LET mode == r.command
        clash == mode \in {"missingSuiteConflict", "suiteConflict"}
        base == Facts([command |-> "source", export |-> r.export, peer |-> r.peer,
                       helper |-> "registered", scan |-> TRUE,
                       suite |-> IF mode = "missingSuiteConflict" THEN "absent" ELSE "present"])
        file == CASE mode \in {"manifestCopy", "independentUse"} -> Manifest
                  [] clash -> base.query.path
                  [] OTHER -> Text
        records == IF mode \in {"otherRecord", "independentUse"} THEN {Manifest} ELSE {Text, Manifest}
    IN [base EXCEPT !.query.path = file, !.query.candidate = file = Manifest,
            !.deployments = [p \in records |-> "current"],
            !.digest = IF mode = "changed" THEN "different" ELSE "current",
            !.projectUse = mode \in {"independentUse", "independentTextUse"},
            !.unreadable = IF mode = "unreadable" THEN {Skill} ELSE {},
            !.blocked = IF mode = "prohibited" THEN {Skill} ELSE {},
            !.scopes = IF clash THEN @ \cup {Component(Extra, "")} ELSE @,
            !.claims = IF clash THEN @ \cup {Claim(Missing, Extra, TRUE)} ELSE @,
            !.identities = [p \in PrimaryProjects(base.claims) \cup (IF clash THEN {Missing} ELSE {}) |->
                               IF p = Missing THEN "absent" ELSE base.identities[p]]]

LocalExpected ==
    IF request.command \in TypedQueries THEN TypedExpected(request.command) ELSE
    LET mode == request.command
        owned == {<<"component", "Orders">>}
        answer == CASE mode \in {"copy", "manifestCopy"} -> {<<"deployment", "">>}
                    [] mode \in {"otherRecord", "missingSuiteConflict", "suiteConflict"}
                       /\ request.peer = "distinct" -> owned
                    [] OTHER -> {}
        ok == mode \in {"copy", "manifestCopy"} \/ (mode = "otherRecord" /\ answer = owned)
        status == IF ok THEN "ok" ELSE IF mode = "prohibited" THEN "failed" ELSE "incomplete"
    IN [body |-> [status |-> status, answer |-> answer, project |-> {},
                  tests |-> IF ok /\ answer = owned THEN {Orders} ELSE {}],
        exit |-> IF ok THEN 0 ELSE 1]

AlwaysComponent(s) == <<"component", s.id>>
OnlyManifests(r) ==
    LET d == LocalFacts(r)
    IN IF d.query.candidate THEN d ELSE [d EXCEPT !.deployments = [p \in {} |-> ""]]
IgnoreReadError(r) ==
    LET d == LocalFacts(r)
    IN [d EXCEPT !.blocked = @ \cup d.unreadable, !.unreadable = {}]
SkipMissingSuite(r) ==
    LET d == LocalFacts(r)
    IN IF r.command = "missingSuiteConflict"
       THEN [d EXCEPT !.scopes = @ \ {Component(Extra, "")}] ELSE d
=============================================================================
