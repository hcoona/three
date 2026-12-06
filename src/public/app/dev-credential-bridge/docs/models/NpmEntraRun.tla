---------------------------- MODULE NpmEntraRun ------------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

\* One explicit operator selection and one trusted command. The request
\* authorizes credential delivery to the process against the selected registry.
VARIABLES request, call, prompted, material, environment, status
Vars == <<request, call, prompted, material, environment, status>>

Registry(authority, feed) == [authority |-> authority, feed |-> feed]
Tools == Registry("shared-host", "tools")
ToolsAlias == Registry("organization-host", "tools")
Libraries == Registry("shared-host", "libraries")
Unbound == Registry("shared-host", "unbound")
Targets == {Tools, ToolsAlias, Libraries, Unbound}
Accounts == {"alice", "bob"}
Profiles == {"alice-profile", "bob-profile"}
Operations == {"npmCommand"}
Entry(target, account, profile) ==
    [target |-> target, account |-> account, profile |-> profile,
     provider |-> "entra", operations |-> Operations]
Bindings == {Entry(Tools, "alice", "alice-profile"), Entry(Tools, "bob", "bob-profile"),
             Entry(ToolsAlias, "bob", "bob-profile"), Entry(Libraries, "alice", "alice-profile")}
Result == [status |-> status,
           credentials |-> {[entry.credential EXCEPT !.route.target = entry.registry]
                            : entry \in environment}]
Contract == INSTANCE BridgeContract WITH interaction <- prompted, result <- Result

Init ==
    /\ request \in [target : Targets, account : Accounts, profile : Profiles,
                    operation : Operations, permission : {"forbidden", "allowed"}]
    /\ call = {} /\ prompted = FALSE /\ material = {} /\ environment = {}
    /\ status = "pending"
Pending == status = "pending"
Start(b) ==
    /\ Pending /\ call = {} /\ Contract!Authorized(request) = {b}
    /\ call' = {Contract!Invocation(b, request)}
    /\ UNCHANGED <<prompted, material, environment, status>>
Prompt ==
    /\ Pending /\ ~prompted /\ material = {}
    /\ \E current \in call : current.allowInteraction
    /\ prompted' = TRUE
    /\ UNCHANGED <<call, material, environment, status>>
Receive ==
    /\ Pending /\ call # {} /\ material = {}
    /\ \E current \in call, target \in Targets, quality \in {"usable", "disallowed"} :
        material' = {Contract!Material([current.route EXCEPT !.target = target], quality)}
    /\ UNCHANGED <<call, prompted, environment, status>>
Spawn(c, registry) ==
    /\ Pending /\ c \in material /\ Contract!EligibleCredential(c, call)
    /\ environment' = {[registry |-> registry, credential |-> c]}
    /\ material' = {} /\ status' = "delivered"
    /\ UNCHANGED <<call, prompted>>
Stop(reason) ==
    /\ Pending /\ reason \in {"failed", "cancelled", "timeout"}
    /\ material' = {} /\ status' = reason
    /\ UNCHANGED <<call, prompted, environment>>
Next ==
    /\ UNCHANGED request
    /\ \/ \E b \in Bindings : Start(b)
       \/ Prompt \/ Receive
       \/ \E c \in material : Spawn(c, c.route.target)
       \/ \E outcome \in {"failed", "cancelled", "timeout"} : Stop(outcome)
       \/ ~Pending /\ UNCHANGED Vars
Spec == Init /\ [][Next]_Vars
RefinesDelivery == Contract!Spec

ReleasedMaterial == ~Pending => material = {}
NoBobLaunch == ~(request.account = "bob"
                 /\ \E entry \in environment : entry.credential.route.account = "bob")
NoAliasLaunch == \A entry \in environment : entry.registry # ToolsAlias

WrongRegistry ==
    Next \/ (UNCHANGED request
       /\ \E c \in material, registry \in Targets :
            /\ registry.feed = c.route.target.feed
            /\ registry.authority # c.route.target.authority
            /\ Spawn(c, registry))
=============================================================================
