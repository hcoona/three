-------------------------- MODULE GitEntraRequest --------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS FiniteSets

VARIABLES input, child, reply, outcome
Vars == <<input, child, reply, outcome>>
Targets == {"work", "shared", "unrecognized"}
Accounts == {"alice", "bob"}
Profiles == {"work-profile", "second-profile"}
Operations == {"gitHttps"}
Tenants == {"tenant-one", "tenant-two"}
Config(org, email, tenant, profile) ==
    [organization |-> org, email |-> email, tenant |-> tenant, profilePath |-> profile]
Configuration ==
    {Config("work", "alice", "tenant-one", "work-profile"),
     Config("shared", "alice", "tenant-one", "work-profile"),
     Config("shared", "bob", "tenant-two", "second-profile")}
Binding(b) ==
    [target |-> b.organization, account |-> b.email, provider |-> "entra",
     profile |-> b.profilePath, operations |-> Operations]
Bindings == {Binding(b) : b \in Configuration}

\* A normalized HTTPS organization and optional email follow Git parsing.
Username == IF input.username = "organization" THEN "unspecified" ELSE input.username
Request == [target |-> input.target, account |-> Username, profile |-> "unspecified",
            operation |-> "gitHttps", permission |-> "forbidden"]
Matches ==
    {b \in Configuration : b.organization = input.target /\ Username \in {"unspecified", b.email}}
Eligible == input.operation = "get" /\ Cardinality(Matches) = 1 /\ input.authtype

\* Destination is retained by the helper. The other fields describe child arguments.
Child(b) ==
    [destination |-> input.target, profile |-> b.profilePath, email |-> b.email,
     tenant |-> b.tenant, scope |-> "ado-default", strategy |-> "silentOnly"]
CallRoute(c) ==
    [target |-> c.destination, profile |-> c.profile, account |-> c.email,
     provider |-> "entra", operation |-> "gitHttps"]
Call == {[route |-> CallRoute(c), allowInteraction |-> c.strategy # "silentOnly"] : c \in child}

\* Framing/metadata are classified at the parser boundary; exit and identity vary independently.
Shapes == {"silentWam", "partial", "typedFailure", "interactive", "expired", "wrongTokenType", "unsafeBearer"}
ProcessReplies == [exit : {"0", "1", "2"}, shape : Shapes, email : Accounts, tenant : Tenants]
Material(c, r) ==
    [route |-> [CallRoute(c) EXCEPT !.account = r.email],
     quality |-> IF r.exit = "0" /\ r.shape = "silentWam" /\ r.tenant = c.tenant
                 THEN "usable" ELSE "disallowed"]
Candidate == {Material(c, r) : c \in child, r \in reply}
BearerReplies == {"ephemeralBearer", "bearer"}
Result ==
    IF outcome \in BearerReplies
    THEN [status |-> "delivered", credentials |-> {[route |-> CallRoute(c), quality |-> "usable"] : c \in child}]
    ELSE [status |-> outcome, credentials |-> {}]

Provider == INSTANCE BridgeProvider WITH request <- Request, call <- Call,
            prompted <- FALSE, candidate <- Candidate, result <- Result
RefinesBridgeProvider == Provider!Spec
RefinesBridgeContract == Provider!Contract!Spec

Init ==
    /\ input \in [operation : {"get", "store", "erase"}, target : Targets,
                 username : Accounts \cup {"unspecified", "organization"}, authtype : BOOLEAN]
    /\ child = {} /\ reply = {} /\ outcome = "pending"
Launch ==
    /\ child' = {Child(b) : b \in Matches} /\ UNCHANGED <<reply, outcome>>
CallProvider == child = {} /\ Eligible /\ Launch
Receive ==
    /\ child # {} /\ reply = {}
    /\ \E r \in ProcessReplies : reply' = {r}
    /\ UNCHANGED <<child, outcome>>
Finish(decision) == outcome' = decision /\ reply' = {} /\ UNCHANGED child

MatchesIdentity(c, r) == r.email = c.email /\ r.tenant = c.tenant
Accepts(c, r) == r.exit = "0" /\ r.shape = "silentWam" /\ MatchesIdentity(c, r)
ResolveReply ==
    \E c \in child, r \in reply :
        IF Accepts(c, r) THEN Finish("ephemeralBearer") ELSE Finish("failed")

Next ==
    /\ UNCHANGED input
    /\ \/ outcome # "pending" /\ UNCHANGED Vars
       \/ outcome = "pending"
          /\ \/ CallProvider
             \/ child = {} /\ ~Eligible /\ Finish("failed")
             \/ Receive \/ ResolveReply
             \/ child # {} /\ \E status \in {"cancelled", "timeout"} : Finish(status)
Spec == Init /\ [][Next]_Vars

=============================================================================
