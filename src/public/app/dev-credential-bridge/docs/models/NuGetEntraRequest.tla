-------------------------- MODULE NuGetEntraRequest --------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

VARIABLES input, operatorAccount, child, interactive, report, outcome
Vars == <<input, operatorAccount, child, interactive, report, outcome>>

\* input contains only NuGet protocol fields. operatorAccount is the optional
\* local process environment selector; NuGet supplies no account or verb.
\* "other" covers any supplied selector that cannot name a configured account.
\* Two authorities can expose the same feed. A binding names one service
\* index, including the authority the operator chose.
Source(authority, index) == [authority |-> authority, index |-> index]
TeamFeed == Source("shared-host", "team-feed")
TeamFeedAlias == Source("organization-host", "team-feed")
SharedFeed == Source("shared-host", "shared-feed")
SiblingFeed == Source("shared-host", "sibling-feed")
Targets == {TeamFeed, TeamFeedAlias, SharedFeed, SiblingFeed}
Accounts == {"alice", "bob", "other"}
Profiles == {"alice-profile", "bob-profile"}
Operations == {"nugetSourceAuthentication"}
Entry(source, email, tenant, profile) ==
    [source |-> source, email |-> email, tenant |-> tenant, profile |-> profile]
Config == {Entry(TeamFeed, "alice", "tenant-a", "alice-profile"),
           Entry(TeamFeedAlias, "bob", "tenant-b", "bob-profile"),
           Entry(SharedFeed, "alice", "tenant-a", "alice-profile"),
           Entry(SharedFeed, "bob", "tenant-b", "bob-profile")}
Binding(b) == [target |-> b.source, account |-> b.email, profile |-> b.profile,
               provider |-> "entra", operations |-> Operations]
Bindings == {Binding(b) : b \in Config}

AllowUI == ~input.nonInteractive /\ input.canShowDialog
Request == [target |-> input.source, account |-> operatorAccount, profile |-> "unspecified",
            operation |-> "nugetSourceAuthentication", permission |-> IF AllowUI THEN "allowed" ELSE "forbidden"]
AccountMatches(b) == operatorAccount \in {"unspecified", b.email}
Matches == {b \in Config : b.source = input.source /\ AccountMatches(b)}
Invocation(b, gui) ==
    [source |-> b.source, email |-> b.email, tenant |-> b.tenant, profile |-> b.profile,
     scope |-> "ado-default", gui |-> gui]
Route(c, account) == [target |-> c.source, account |-> account, profile |-> c.profile,
                       provider |-> "entra", operation |-> "nugetSourceAuthentication"]
Call == {[route |-> Route(c, c.email), allowInteraction |-> c.gui] : c \in child}

\* A classified reply keeps process status independent of the complete frame.
\* Wrong tenant, wrong account and an inadmissible token are observable failures.
Frames == {"silent", "interactive", "ineligible", "failure", "incomplete"}
Reports == [exit : {"0", "1", "2"}, frame : Frames, email : Accounts, tenant : {"tenant-a", "tenant-b"}]
Usable(c, r) ==
    /\ r.exit = "0" /\ r.tenant = c.tenant
    /\ (r.frame = "silent" \/ (r.frame = "interactive" /\ c.gui))
Candidate == {[route |-> Route(c, r.email), quality |-> IF Usable(c, r) THEN "usable" ELSE "disallowed"] :
              c \in child, r \in report}
Delivered == {"basic", "unrestricted"}
Status == IF outcome \in Delivered THEN "delivered" ELSE outcome
Result == [status |-> Status, credentials |-> IF outcome \in Delivered
          THEN {[route |-> Route(c, c.email), quality |-> "usable"] : c \in child} ELSE {}]

Provider == INSTANCE BridgeProvider WITH request <- Request, call <- Call,
            prompted <- interactive, candidate <- Candidate, result <- Result
RefinesProvider == Provider!Spec
RefinesContract == Provider!Contract!Spec

Init ==
    /\ input \in [source : Targets,
                  nonInteractive : BOOLEAN, canShowDialog : BOOLEAN, retry : BOOLEAN]
    /\ operatorAccount \in Accounts \cup {"unspecified"}
    /\ child = {} /\ interactive = FALSE /\ report = {} /\ outcome = "pending"
Start(b, gui) ==
    /\ child = {} /\ child' = {Invocation(b, gui)}
    /\ UNCHANGED <<interactive, report, outcome>>
Prompt ==
    /\ \E c \in child : c.gui
    /\ ~interactive /\ report = {} /\ interactive' = TRUE
    /\ UNCHANGED <<child, report, outcome>>
Receive ==
    /\ child # {} /\ report = {}
    /\ \E r \in Reports : report' = {r}
    /\ UNCHANGED <<child, interactive, outcome>>
Finish(value) == outcome' = value /\ report' = {} /\ UNCHANGED <<child, interactive>>
Resolve ==
    \E c \in child, r \in report :
        IF Usable(c, r) /\ r.email = c.email THEN Finish("basic") ELSE Finish("failed")

\* NuGet can request acquisition again. Each message authorizes at most one
\* ordinary call. Only the downstream owns token renewal.
Step ==
    \/ \E b \in Matches : Matches = {b} /\ Start(b, AllowUI)
    \* Reading configuration or starting an eligible provider can also fail locally.
    \/ report = {} /\ Finish("failed")
    \/ Prompt \/ Receive \/ Resolve
    \/ \E reason \in {"cancelled", "timeout"} : Finish(reason)
Next == UNCHANGED <<input, operatorAccount>> /\ IF outcome = "pending" THEN Step ELSE UNCHANGED Vars
Spec == Init /\ [][Next]_Vars
=============================================================================
