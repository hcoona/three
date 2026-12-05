---------------------------- MODULE BridgeContract ----------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

CONSTANT Bindings, Targets, Accounts, Profiles, Operations
VARIABLES request, call, interaction, result

Vars == <<request, call, interaction, result>>
Permissions == {"unknown", "forbidden", "allowed"}
Requests == [target : Targets, account : Accounts \cup {"unspecified"},
             profile : Profiles \cup {"unspecified"}, operation : Operations, permission : Permissions]

Authorized(r) ==
    {binding \in Bindings :
        /\ binding.target = r.target
        /\ r.operation \in binding.operations
        /\ r.account \in {"unspecified", binding.account}
        /\ r.profile \in {"unspecified", binding.profile}}

Route(b, r) ==
    [provider |-> b.provider, profile |-> b.profile, account |-> b.account,
     target |-> b.target, operation |-> r.operation]
Invocation(b, r) == [route |-> Route(b, r), allowInteraction |-> r.permission = "allowed"]
Material(route, quality) == [route |-> route, quality |-> quality]
EligibleCredential(candidate, invocation) ==
    /\ invocation # {}
    /\ candidate.quality = "usable"
    /\ \E actual \in invocation : candidate.route = actual.route

Init ==
    /\ request \in Requests
    /\ call = {}
    /\ interaction = FALSE
    /\ result = [status |-> "pending", credentials |-> {}]

Call(binding) ==
    /\ call = {}
    /\ result.status = "pending"
    /\ Authorized(request) = {binding}
    /\ call' = {Invocation(binding, request)}
    /\ UNCHANGED <<request, interaction, result>>

BeginInteraction ==
    /\ call # {}
    /\ result.status = "pending"
    /\ request.permission = "allowed"
    /\ ~interaction
    /\ interaction' = TRUE
    /\ UNCHANGED <<request, call, result>>

Deliver(candidate) ==
    /\ call # {}
    /\ result.status = "pending"
    /\ EligibleCredential(candidate, call)
    /\ result' = [status |-> "delivered", credentials |-> {candidate}]
    /\ UNCHANGED <<request, call, interaction>>

Stop(outcome) ==
    /\ result.status = "pending"
    /\ outcome \in {"failed", "cancelled", "timeout"}
    /\ result' = [status |-> outcome, credentials |-> {}]
    /\ UNCHANGED <<request, call, interaction>>

Next ==
    \/ \E binding \in Bindings : Call(binding)
    \/ BeginInteraction
    \/ \E invocation \in call : Deliver(Material(invocation.route, "usable"))
    \/ \E outcome \in {"failed", "cancelled", "timeout"} : Stop(outcome)

Spec == Init /\ [][Next]_Vars
=============================================================================
