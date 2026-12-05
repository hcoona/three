---------------------------- MODULE NpmEntraRun ------------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

\* One explicit operator selection and one trusted command. The request
\* authorizes credential delivery to the process against the selected registry.
VARIABLES request, call, prompted, material, config, launch, status
Vars == <<request, call, prompted, material, config, launch, status>>

Targets == {"tools", "libraries", "unbound"}
Accounts == {"alice", "bob"}
Profiles == {"alice-profile", "bob-profile"}
Operations == {"npmCommand"}
Entry(target, account, profile) ==
    [target |-> target, account |-> account, profile |-> profile,
     provider |-> "entra", operations |-> Operations]
Bindings == {Entry("tools", "alice", "alice-profile"), Entry("tools", "bob", "bob-profile"),
             Entry("libraries", "alice", "alice-profile")}
Result == [status |-> IF launch # {} THEN "delivered" ELSE status,
           credentials |-> {p.credential : p \in launch}]
Contract == INSTANCE BridgeContract WITH interaction <- prompted, result <- Result

Init ==
    /\ request \in [target : Targets, account : Accounts, profile : Profiles,
                    operation : Operations, permission : {"forbidden", "allowed"}]
    /\ call = {} /\ prompted = FALSE /\ material = {} /\ config = {} /\ launch = {}
    /\ status = "pending"
Pending == status = "pending"
Start(b) ==
    /\ Pending /\ call = {} /\ Contract!Authorized(request) = {b}
    /\ call' = {Contract!Invocation(b, request)}
    /\ UNCHANGED <<prompted, material, config, launch, status>>
Prompt ==
    /\ Pending /\ ~prompted /\ material = {} /\ config = {}
    /\ \E current \in call : current.allowInteraction
    /\ prompted' = TRUE
    /\ UNCHANGED <<call, material, config, launch, status>>
Receive ==
    /\ Pending /\ call # {} /\ material = {} /\ config = {}
    /\ \E current \in call, target \in Targets, quality \in {"usable", "disallowed"} :
        material' = {Contract!Material([current.route EXCEPT !.target = target], quality)}
    /\ UNCHANGED <<call, prompted, config, launch, status>>
Template(source, hasToken) == [target |-> source, containsToken |-> hasToken]
Stage(c) ==
    /\ Pending /\ c \in material /\ Contract!EligibleCredential(c, call) /\ config = {}
    /\ config' = {Template(c.route.target, FALSE)}
    /\ UNCHANGED <<call, prompted, material, launch, status>>
Spawn(c, file) ==
    /\ Pending /\ c \in material /\ Contract!EligibleCredential(c, call)
    /\ file \in config /\ file.target = c.route.target
    /\ launch' = {[target |-> file.target, credential |-> c]}
    /\ material' = {} /\ status' = "running"
    /\ UNCHANGED <<call, prompted, config>>
Stop(reason) ==
    /\ Pending /\ reason \in {"failed", "cancelled", "timeout"}
    /\ material' = {} /\ config' = {} /\ status' = reason
    /\ UNCHANGED <<call, prompted, launch>>
Finish ==
    /\ status = "running" /\ status' = "done" /\ config' = {}
    /\ UNCHANGED <<call, prompted, material, launch>>
Next ==
    /\ UNCHANGED request
    /\ \/ \E b \in Bindings : Start(b)
       \/ Prompt \/ Receive
       \/ \E c \in material : Stage(c)
       \/ \E c \in material, file \in config : Spawn(c, file)
       \/ \E outcome \in {"failed", "cancelled", "timeout"} : Stop(outcome)
       \/ Finish
       \/ ~Pending /\ status # "running" /\ UNCHANGED Vars
Spec == Init /\ [][Next]_Vars
RefinesDelivery == Contract!Spec

\* The output file can record the registry and an environment variable name.
NoTokenInConfig == \A file \in config : ~file.containsToken
ReleasedMaterial == ~Pending => material = {}
CleanReturn == status \in {"done", "failed", "cancelled", "timeout"} => config = {}
AvailableToScript == \A p \in launch : p.target = p.credential.route.target
NoBobLaunch == ~(request.account = "bob" /\ \E p \in launch : p.credential.route.account = "bob")

SecretInConfig ==
    Next \/ (UNCHANGED <<request, call, prompted, material, launch, status>>
       /\ Pending /\ \E c \in material : config' = {Template(c.route.target, TRUE)})
=============================================================================
