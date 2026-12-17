---------------------------- MODULE CheckResults ----------------------------
EXTENDS CommandResults

VARIABLES catalog, query, extras, scanned, defects, paths
DirectoryStates == {"directory", "absent", "prohibited", "unreadable", "unobserved"}
Roles == {"configuration", "deployment"}
Init ==
    /\ catalog = "valid" /\ query = "source" /\ extras = TRUE
    /\ scanned = TRUE /\ defects = {}
    /\ paths = [suite |-> "directory", group |-> "directory"]
Next ==
    \/ /\ catalog' \in {"valid", "collision", "unreadable", "failed"}
       /\ UNCHANGED <<query, extras, scanned, defects, paths>>
    \/ /\ query' \in Roles \cup {"source", "unowned", "unreadable"}
       /\ UNCHANGED <<catalog, extras, scanned, defects, paths>>
    \/ /\ extras' = ~extras /\ UNCHANGED <<catalog, query, scanned, defects, paths>>
    \/ /\ scanned' = ~scanned /\ UNCHANGED <<catalog, query, extras, defects, paths>>
    \/ /\ defects' \in SUBSET {"project", "unresolved"}
       /\ UNCHANGED <<catalog, query, extras, scanned, paths>>
    \/ /\ paths' \in [suite : DirectoryStates, group : DirectoryStates]
       /\ UNCHANGED <<catalog, query, extras, scanned, defects>>

Component(root) ==
    [root |-> <<root>>, rootKey |-> <<root>>, group |-> <<>>,
     kind |-> "component", id |-> "Orders", idKey |-> "Orders"]
Orders == Component("Orders")
Team == [root |-> <<"Team">>, rootKey |-> <<"Team">>, kind |-> "group",
         id |-> "Team", idKey |-> "Team"]
Scopes == {Orders, Team} \cup IF catalog = "collision" THEN {Component("Other")} ELSE {}
Suite == Append(Orders.root, "tests")
Observed(p) ==
    CASE p = Suite -> paths.suite
      [] p = Team.root -> paths.group
      [] p \in RegisteredRoots(Scopes) \ {Team.root} -> "directory"
      [] OTHER -> "absent"
Locations == RegisteredRoots(Scopes) \cup {Append(s.root, "tests") : s \in Scopes}
Evidence == [p \in {q \in Locations : Observed(q) # "unobserved"} |-> Observed(p)]
Directories == Evidence
Local == DirectoryChecks({Orders.root}, Directories)
LocalExtras == extras /\ (query # "source" \/ (Local.invalid = {} /\ Local.unknown = {}))
Known == catalog \in {"valid", "collision"}

\* Classifications of unrelated additional files, each without a registration.
Report == Discovery(scanned, defects, {}, [p \in defects |-> p], [p \in {} |-> ""])
Check == VerificationResult(catalog # "failed", Known, Scopes, Directories, Report)
Verdict == Check.status

\* An outside role needs a valid export and local evidence, but no unique ID.
LocalKnown ==
    /\ catalog # "failed" /\ query # "unreadable"
    /\ query \in Roles \/ Known
Available == CASE query \in Roles -> {query}
               [] query = "source" -> Context(Known, Scopes, Orders.root, FALSE).owners
               [] OTHER -> {}
Reply == ContextResult(LocalKnown, Available, LocalExtras)

ExpectedAnswer ==
    CASE query \in Roles /\ catalog # "failed" -> {query}
      [] query = "source" /\ catalog = "valid" -> {Orders}
      [] OTHER -> {}
ExpectedStatus ==
    IF catalog = "failed" \/ query = "unreadable"
       \/ (catalog = "unreadable" /\ query \notin Roles)
       \/ (ExpectedAnswer # {} /\ ~extras)
       \/ (query = "source" /\ catalog = "valid" /\ paths.suite \notin {"directory", "absent"})
    THEN "incomplete"
    ELSE IF ExpectedAnswer = {} THEN "failed" ELSE "ok"
LocalResult == Reply.answer = ExpectedAnswer /\ Reply.status = ExpectedStatus

Unknown == {"unreadable", "unobserved"}
ExpectedVerdict ==
    IF ~scanned \/ "unresolved" \in defects \/ catalog \in {"failed", "unreadable"}
       \/ paths.suite \in Unknown \/ paths.group \in Unknown
    THEN "incomplete"
    ELSE IF "project" \in defects \/ catalog = "collision"
            \/ paths.suite = "prohibited" \/ paths.group # "directory"
         THEN "failed" ELSE "ok"
DirectoryEvidence ==
    /\ Local.suites = IF paths.suite = "directory" THEN {Orders.root} ELSE {}
    /\ Check.invalid = IF catalog = "failed" THEN {}
        ELSE (IF paths.suite = "prohibited" THEN {Suite} ELSE {}) \cup
             (IF paths.group \in {"absent", "prohibited"} THEN {Team.root} ELSE {})
    /\ Check.unknown = IF catalog = "failed" THEN {}
        ELSE (IF paths.suite \in Unknown THEN {Suite} ELSE {}) \cup
             (IF paths.group \in Unknown THEN {Team.root} ELSE {})
WholeResult == Verdict = ExpectedVerdict
RetainFindings ==
    IF catalog = "failed" THEN Check.reports = {}
    ELSE /\ Check.reports # {}
         /\ \A r \in Check.reports :
              /\ r.complete = scanned
              /\ r.unregistered = defects \cap {"project"}
              /\ r.unresolved = defects \cap {"unresolved"}
ProcessExit ==
    /\ ExitCode(Reply.status) = IF ExpectedStatus = "ok" THEN 0 ELSE 1
    /\ ExitCode(Verdict) = IF ExpectedVerdict = "ok" THEN 0 ELSE 1

AcceptLinkedSuite == IF paths.suite = "prohibited"
                     THEN [Evidence EXCEPT ![Suite] = "absent"] ELSE Evidence
AssumeGroupRoot == IF paths.group = "absent"
                   THEN [Evidence EXCEPT ![Team.root] = "directory"] ELSE Evidence
HideDirectoryGap == IF paths.suite = "unreadable"
                    THEN [Evidence EXCEPT ![Suite] = "absent"] ELSE Evidence
DropPartial == ContextResult(LocalKnown /\ LocalExtras, Available, LocalExtras)
HideGap == ContextResult(LocalKnown, Available, TRUE)
DemandOwner == ContextResult(LocalKnown, IF query \in Roles THEN {} ELSE Available, LocalExtras)
GateLookup == ContextResult(LocalKnown /\ AccountedFor(Report), Available, LocalExtras)
PreferDefect ==
    IF Report.unregistered # {} THEN "failed"
    ELSE Check.status
DiscardPartial ==
    LET response == VerificationResult(catalog # "failed", Known, Scopes, Directories, Report)
    IN IF scanned THEN response ELSE [response EXCEPT !.reports = {}]
PassIncomplete(s) == IF s = "failed" THEN 1 ELSE 0
=============================================================================
