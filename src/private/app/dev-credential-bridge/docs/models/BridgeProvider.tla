---------------------------- MODULE BridgeProvider ----------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

CONSTANT Bindings, Targets, Accounts, Profiles, Operations, Fault
VARIABLES request, call, prompted, candidate, result

Contract == INSTANCE BridgeContract WITH interaction <- prompted
Vars == <<request, call, prompted, candidate, result>>
Init == Contract!Init /\ candidate = {}
Pending == result.status = "pending"
Awaiting == Pending /\ call # {} /\ candidate = {}

Launch(b) ==
    /\ Pending /\ call = {}
    /\ (Contract!Authorized(request) = {b} \/ (Fault = "pickAmbiguous" /\ b \in Contract!Authorized(request)))
    /\ LET invocation == Contract!Invocation(b, request)
       IN call' = {IF Fault = "widenPermission" THEN [invocation EXCEPT !.allowInteraction = TRUE] ELSE invocation}
    /\ UNCHANGED <<prompted, candidate, result>>

Finish(status, credentials) ==
    /\ result' = [status |-> status, credentials |-> credentials] /\ candidate' = {}
    /\ UNCHANGED <<call, prompted>>

NeedsInteraction ==
    /\ Awaiting /\ ~prompted
    /\ IF (\E invocation \in call : invocation.allowInteraction) \/ Fault = "promptWithoutPermission"
       THEN /\ prompted' = TRUE /\ UNCHANGED <<call, candidate, result>>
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
    /\ LET invocation == CHOOSE c \in call : TRUE
           tested == IF Fault = "wrongTarget" THEN [item EXCEPT !.route.target = invocation.route.target] ELSE item
       IN IF Contract!EligibleCredential(tested, call)
          THEN Finish("delivered", candidate) ELSE Finish("failed", {})

Next ==
    /\ UNCHANGED request
    /\ \/ \E b \in Bindings : Launch(b)
       \/ Pending /\ (call = {} \/ Awaiting) /\ Finish("failed", {})
       \/ NeedsInteraction
       \/ Awaiting /\ \E item \in Materials : Receive(item)
       \/ \E item \in candidate : Resolve(item)
       \/ Pending /\ \E reason \in {"cancelled", "timeout"} : Finish(reason, {})
       \/ Fault = "deliverLate" /\ result.status = "cancelled"
          /\ \E c \in call : Finish("delivered", {Contract!Material(c.route, "usable")})
       \/ ~Pending /\ UNCHANGED Vars

Spec == Init /\ [][Next]_Vars
FinishedWithoutPendingMaterial == ~Pending => candidate = {}
=============================================================================
