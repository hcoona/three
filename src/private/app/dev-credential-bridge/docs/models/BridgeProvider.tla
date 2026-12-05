---------------------------- MODULE BridgeProvider ----------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

CONSTANT Bindings, Targets, Accounts, Profiles, Operations
VARIABLES request, call, prompted, candidate, result

Contract == INSTANCE BridgeContract WITH interaction <- prompted
Vars == <<request, call, prompted, candidate, result>>
Init == Contract!Init /\ candidate = {}
Pending == result.status = "pending"
Awaiting == Pending /\ call # {} /\ candidate = {}

Invoke(invocation) ==
    /\ call' = {invocation}
    /\ UNCHANGED <<prompted, candidate, result>>
Launch(b) ==
    /\ Pending /\ call = {} /\ Contract!Authorized(request) = {b}
    /\ Invoke(Contract!Invocation(b, request))

Finish(status, credentials) ==
    /\ result' = [status |-> status, credentials |-> credentials] /\ candidate' = {}
    /\ UNCHANGED <<call, prompted>>

Prompt == prompted' = TRUE /\ UNCHANGED <<call, candidate, result>>
NeedsInteraction ==
    /\ Awaiting /\ ~prompted
    /\ IF \E invocation \in call : invocation.allowInteraction
       THEN Prompt
       ELSE Finish("failed", {})

\* A downstream provider can return any classified item. No second provider is tried.
Materials ==
    {Contract!Material([provider |-> b.provider, profile |-> profile, account |-> account,
                        target |-> target, operation |-> op], quality) :
     b \in Bindings, profile \in Profiles, account \in Accounts, target \in Targets,
     op \in Operations, quality \in {"usable", "disallowed"}}
Receive(item) ==
    /\ Awaiting /\ candidate' = {item} /\ UNCHANGED <<call, prompted, result>>
Resolve(item) ==
    /\ Pending /\ candidate = {item}
    /\ IF Contract!EligibleCredential(item, call) THEN Finish("delivered", candidate) ELSE Finish("failed", {})

Next ==
    /\ UNCHANGED request
    /\ \/ \E b \in Bindings : Launch(b)
       \/ Pending /\ (call = {} \/ Awaiting) /\ Finish("failed", {})
       \/ NeedsInteraction
       \/ Awaiting /\ \E item \in Materials : Receive(item)
       \/ \E item \in candidate : Resolve(item)
       \/ Pending /\ \E reason \in {"cancelled", "timeout"} : Finish(reason, {})
       \/ ~Pending /\ UNCHANGED Vars

Spec == Init /\ [][Next]_Vars
FinishedWithoutPendingMaterial == ~Pending => candidate = {}
=============================================================================
