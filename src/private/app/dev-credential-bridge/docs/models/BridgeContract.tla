---------------------------- MODULE BridgeContract ----------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS FiniteSets

CONSTANT Bindings, Targets, Accounts
VARIABLES request, call, interaction, result

Vars == <<request, call, interaction, result>>
Operations == {"read", "publish"}
Permissions == {"unknown", "forbidden", "allowed"}
Requests == [target : Targets, account : Accounts \cup {"unspecified"},
             operation : Operations, permission : Permissions]

Authorized(r) ==
    {binding \in Bindings :
        /\ binding.target = r.target
        /\ r.operation \in binding.operations
        /\ r.account \in {"unspecified", binding.account}}

EligibleCredential(candidate) ==
    /\ candidate.target = request.target
    /\ candidate.binding \in call
    /\ candidate.operation = request.operation
    /\ candidate.quality = "usable"

Init ==
    /\ request \in Requests
    /\ call = {}
    /\ interaction = FALSE
    /\ result = [status |-> "pending", credentials |-> {}]

Call(binding) ==
    /\ call = {}
    /\ result.status = "pending"
    /\ Authorized(request) = {binding}
    /\ call' = {binding}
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
    /\ EligibleCredential(candidate)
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
    \/ \E binding \in Bindings, target \in Targets, operation \in Operations :
        Deliver([binding |-> binding, target |-> target,
                 operation |-> operation, quality |-> "usable"])
    \/ \E outcome \in {"failed", "cancelled", "timeout"} : Stop(outcome)

Spec == Init /\ [][Next]_Vars
=============================================================================
