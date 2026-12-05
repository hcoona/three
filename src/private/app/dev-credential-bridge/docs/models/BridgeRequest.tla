----------------------------- MODULE BridgeRequest ----------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS FiniteSets

CONSTANT Fault
VARIABLES request, call, prompted, candidate, result

Vars == <<request, call, prompted, candidate, result>>
Targets == {"read-repo", "shared-repo", "package-feed", "unbound"}
Accounts == {"alice", "bob"}
Operations == {"read", "publish"}
Bindings ==
    { [target |-> "read-repo", account |-> "alice", provider |-> "first",
       operations |-> {"read"}],
      [target |-> "shared-repo", account |-> "alice", provider |-> "first",
       operations |-> Operations],
      [target |-> "shared-repo", account |-> "bob", provider |-> "second",
       operations |-> Operations],
      [target |-> "package-feed", account |-> "alice", provider |-> "second",
       operations |-> Operations] }

Abstract == INSTANCE BridgeContract WITH interaction <- prompted
RefinesBridgeContract == Abstract!Spec

Init == Abstract!Init /\ candidate = {}
Pending == result.status = "pending"
AwaitingProvider == Pending /\ call # {} /\ candidate = {}
Matches == Abstract!Authorized(request)

Finish(status, credentials) ==
    /\ result' = [status |-> status, credentials |-> credentials]
    /\ candidate' = {}
    /\ UNCHANGED <<call, prompted>>

Launch(binding) ==
    /\ Pending /\ call = {}
    /\ \/ Matches = {binding}
       \/ Fault = "pickAmbiguous" /\ binding \in Matches
    /\ call' = {binding}
    /\ UNCHANGED <<prompted, candidate, result>>

Reject ==
    /\ Pending /\ call = {} /\ Cardinality(Matches) # 1
    /\ Finish("failed", {})

ProviderRequiresInteraction ==
    /\ AwaitingProvider /\ ~prompted
    /\ IF request.permission = "allowed" \/ Fault = "promptWithoutPermission"
       THEN /\ prompted' = TRUE
            /\ UNCHANGED <<call, candidate, result>>
       ELSE Finish("failed", {})

Capture(material) ==
    /\ AwaitingProvider
    /\ candidate' = {material}
    /\ UNCHANGED <<call, prompted, result>>

Resolve(material) ==
    /\ Pending /\ candidate = {material}
    /\ LET checkedMaterial == IF Fault = "wrongTarget"
                              THEN [material EXCEPT !.target = request.target]
                              ELSE material
       IN IF Abstract!EligibleCredential(checkedMaterial, request, call)
          THEN Finish("delivered", candidate)
          ELSE Finish("failed", {})

ProviderFails == AwaitingProvider /\ Finish("failed", {})
Interrupt(outcome) == Pending /\ Finish(outcome, {})

DeliverLate ==
    /\ Fault = "deliverLate" /\ result.status = "cancelled"
    /\ \E binding \in call :
        Finish("delivered", {[binding |-> binding, target |-> request.target,
                              operation |-> request.operation, quality |-> "usable"]})

ProviderMaterials == [binding : Bindings, target : Targets, operation : Operations,
                      quality : {"usable", "disallowed"}]

Next ==
    /\ UNCHANGED request
    /\ \/ \E binding \in Bindings : Launch(binding)
       \/ Reject \/ ProviderRequiresInteraction \/ ProviderFails
       \/ \E material \in ProviderMaterials : Capture(material) \/ Resolve(material)
       \/ \E outcome \in {"cancelled", "timeout"} : Interrupt(outcome)
       \/ DeliverLate
       \/ ~Pending /\ UNCHANGED <<call, prompted, candidate, result>>

Spec == Init /\ [][Next]_Vars

FinishedWithoutPendingMaterial == ~Pending => candidate = {}
=============================================================================
