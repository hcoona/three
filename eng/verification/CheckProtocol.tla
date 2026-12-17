---------------------------- MODULE CheckProtocol ---------------------------
EXTENDS CommandProtocol

\* The output oracle below uses the cases directly, independently of the
\* operators that classify projects, reconcile claims and emit results.
Cases == [command : {"source", "primary", "manifest", "verify"},
          export : {"valid", "failedExit", "badDocument"},
          peer : {"distinct", "missing", "unknown", "collision"},
          helper : {"registered", "unregistered", "misplaced", "configuration", "unresolved"},
          suite : {"absent", "present", "linked"},
          scan : BOOLEAN]

Orders == <<"Orders">>
Peer == <<"Client">>
Main == Append(Orders, "Orders.csproj")
Other == Append(Peer, "package.json")
Suite == Append(Orders, "tests")
Helper == Orders \o <<"Extra", "Support.csproj">>
Config == Orders \o <<"Extra", "package.json">>
File(r) == IF r.helper = "configuration" THEN Config ELSE Helper
Component(root, id) ==
    [root |-> root, rootKey |-> root, id |-> id, idKey |-> id,
     kind |-> "component", group |-> <<>>]
Claim(path, root, primary) == [path |-> path, owner |-> root, isPrimary |-> primary]

Facts(r) ==
    LET target == File(r)
        paths == {Main, Other, target}
        id == CASE r.peer = "collision" -> "Orders"
                [] r.peer = "distinct" -> "Client"
                [] OTHER -> ""
        declarations == {Claim(Main, Orders, TRUE), Claim(Other, Peer, TRUE)}
            \cup (IF r.helper \in {"unregistered", "configuration"} THEN {}
                  ELSE {Claim(target, Orders, FALSE)})
        identity == CASE r.peer = "missing" -> "absent"
                      [] r.peer = "unknown" -> "unreadable"
                      [] OTHER -> "named"
        category == CASE r.helper = "configuration" -> "outside"
                      [] r.helper = "unresolved" -> "unresolved"
                      [] OTHER -> "project"
        peerFile == CASE r.peer = "missing" -> "absent"
                      [] r.peer = "unknown" -> "unresolved"
                      [] OTHER -> "project"
        suite == CASE r.suite = "present" -> "directory"
                   [] r.suite = "linked" -> "prohibited"
                   [] OTHER -> "absent"
    IN [evaluation |-> [succeeded |-> r.export # "failedExit",
                        singleDocument |-> r.export # "badDocument", conforms |-> TRUE],
        query |-> [path |-> CASE r.command = "manifest" -> target
                              [] r.command = "primary" -> Main
                              [] OTHER -> Append(Orders, "note.md"),
                   isDir |-> FALSE, via |-> {}, candidate |-> r.command \in {"primary", "manifest"}],
        scopes |-> {Component(Orders, "Orders"), Component(Peer, id)},
        claims |-> declarations,
        identities |-> [p \in {Main, Other} |-> IF p = Main THEN "named" ELSE identity],
        files |-> [p \in paths |-> CASE p = target -> category
                                     [] p = Other -> peerFile
                                     [] OTHER -> "project"],
        owners |-> [p \in paths |-> IF p = Other THEN Peer ELSE Orders],
        declaredTests |-> IF r.helper = "misplaced" THEN {target} ELSE {},
        directories |-> [p \in {Orders, Peer, Suite, Append(Peer, "tests")} |->
            CASE p = Suite -> suite
              [] p \in {Orders, Peer} -> "directory"
              [] OTHER -> "absent"],
        blocked |-> IF r.suite = "linked" THEN {Suite} ELSE {},
        unreadable |-> {}, guidanceComplete |-> TRUE,
        deployments |-> [p \in {} |-> ""], digest |-> "", projectUse |-> FALSE,
        tracked |-> {Main, Other}, added |-> {target}, covered |-> r.scan]

ExpectedLocal(r) ==
    LET file == r.command = "manifest"
        owned == {<<"component", "Orders">>}
        config == file /\ r.helper = "configuration"
        answer == IF config THEN {<<"configuration", "">>}
                  ELSE IF (file /\ r.helper # "registered") \/ r.peer \in {"unknown", "collision"}
                  THEN {} ELSE owned
        status == IF config THEN "ok"
                  ELSE IF r.peer = "unknown" \/ (file /\ r.helper = "unresolved") THEN "incomplete"
                  ELSE IF answer = {} THEN "failed"
                  ELSE IF r.suite = "linked" THEN "incomplete" ELSE "ok"
        project == IF answer # owned \/ r.command = "source" THEN {}
                   ELSE IF file THEN {[path |-> <<"Extra", "Support.csproj">>, primary |-> FALSE]}
                   ELSE {[path |-> <<"Orders.csproj">>, primary |-> TRUE]}
    IN [status |-> status, answer |-> answer, project |-> project,
        tests |-> IF answer = owned /\ r.suite = "present" THEN {Orders} ELSE {}]

ExpectedVerify(r) ==
    LET gaps == ~r.scan \/ r.peer = "unknown" \/ r.helper = "unresolved"
        good == r.peer = "distinct" /\ r.helper \in {"registered", "configuration"}
                /\ r.suite # "linked"
        report == [complete |-> r.scan, conflicting |-> {},
                   unresolved |-> (IF r.peer = "unknown" THEN {Other} ELSE {}) \cup
                                  (IF r.helper = "unresolved" THEN {Helper} ELSE {}),
                   unregistered |-> IF r.helper = "unregistered" THEN {Helper} ELSE {},
                   misplaced |-> IF r.helper = "misplaced" THEN {Helper} ELSE {},
                   missing |-> IF r.peer = "missing" /\ r.scan THEN {Other} ELSE {}]
    IN [status |-> IF gaps THEN "incomplete" ELSE IF good THEN "ok" ELSE "failed",
        reports |-> {report}, unknown |-> {},
        invalid |-> IF r.suite = "linked" THEN {Suite} ELSE {}]

Expected ==
    LET body == IF request.export # "valid" THEN [status |-> "incomplete"]
                ELSE IF request.command = "verify" THEN ExpectedVerify(request)
                ELSE ExpectedLocal(request)
    IN [body |-> body, exit |-> IF body.status = "ok" THEN 0 ELSE 1]

RequiredExport == {"document", "exit"}
Allowed == IF request.export # "valid" THEN {}
           ELSE IF request.command = "verify" THEN {"claims", "inventory", "directories"}
                ELSE {"claims", "local"}
ScopedWork ==
    /\ received \subseteq (RequiredExport \cup Allowed)
    /\ (received \ RequiredExport # {}) => RequiredExport \subseteq received
NoEarlyResult == published # <<>> => received = RequiredExport \cup Allowed
ExactReply == published = <<>> \/ published = <<Expected>>

\* The abstract caller sees one transition. Internal steps stutter.
Commit == published = <<>> /\ published' = <<Expected>> /\ UNCHANGED request
Refines == [][Commit]_<<request, published>>
Completion == <>(published # <<>>)

TrustDocument == {"document"}
ScanDuringLookup == IF request.export = "valid" THEN {"claims", "inventory", "directories"}
                    ELSE {}
IgnorePlacement(report, scopes, tests) == report
AcceptEnclosingOwner(d, p) == {Claim(p, Orders, p = Main)}
PromoteHelper(c) == [path |-> SubSeq(c.path, Len(c.owner) + 1, Len(c.path)), primary |-> TRUE]
RepeatOutput == Len(published) < 2
Stall == UNCHANGED vars
=============================================================================
