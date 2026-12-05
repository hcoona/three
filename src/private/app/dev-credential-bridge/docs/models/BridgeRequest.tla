----------------------------- MODULE BridgeRequest ----------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS FiniteSets

CONSTANT Fault
VARIABLES request, state

Vars == <<request, state>>
Targets == {"read-repo", "shared-repo", "package-feed", "unbound"}
Accounts == {"alice", "bob"}
Bindings ==
    { [target |-> "read-repo", account |-> "alice", provider |-> "first",
       operations |-> {"read"}],
      [target |-> "shared-repo", account |-> "alice", provider |-> "first",
       operations |-> {"read", "publish"}],
      [target |-> "shared-repo", account |-> "bob", provider |-> "second",
       operations |-> {"read", "publish"}],
      [target |-> "package-feed", account |-> "alice", provider |-> "second",
       operations |-> {"read", "publish"}] }

Init ==
    /\ request \in [target : Targets, account : Accounts \cup {"unspecified"},
                    operation : {"read", "publish"},
                    permission : {"unknown", "forbidden", "allowed"}]
    /\ state = [stage |-> "received", candidates |-> {}, chosen |-> {},
                 launched |-> FALSE, prompted |-> FALSE, material |-> {},
                 result |-> [status |-> "pending", credentials |-> {}]]

Advance(stage) == [state EXCEPT !.stage = stage]
Finish(status, credentials) ==
    [Advance("finished") EXCEPT
     !.result = [status |-> status, credentials |-> credentials], !.material = {}]

MatchTarget ==
    /\ state.stage = "received"
    /\ state' = [Advance("matched") EXCEPT
                 !.candidates = {b \in Bindings : b.target = request.target}]

MatchAccountAndOperation ==
    /\ state.stage = "matched"
    /\ state' = [Advance("resolved") EXCEPT
                 !.candidates = {b \in state.candidates :
                     /\ (request.account = "unspecified" \/ b.account = request.account)
                     /\ request.operation \in b.operations}]

Select(binding) ==
    /\ state.stage = "resolved"
    /\ binding \in state.candidates
    /\ (Cardinality(state.candidates) = 1 \/ Fault = "pickAmbiguous")
    /\ state' = [Advance("ready") EXCEPT !.chosen = {binding}]

Reject ==
    /\ state.stage = "resolved"
    /\ Cardinality(state.candidates) # 1
    /\ state' = Finish("failed", {})

Launch ==
    /\ state.stage = "ready"
    /\ state' = [Advance("pendingProvider") EXCEPT !.launched = TRUE]

ProviderRequiresInteraction ==
    /\ state.stage = "pendingProvider"
    /\ ~state.prompted
    /\ state' = Advance("needsInteraction")

HandleInteraction ==
    /\ state.stage = "needsInteraction"
    /\ state' = IF request.permission = "allowed" \/ Fault = "promptWithoutPermission"
                 THEN [Advance("pendingProvider") EXCEPT !.prompted = TRUE]
                 ELSE Finish("failed", {})

Capture(binding, target, operation, quality) ==
    /\ state.stage = "pendingProvider"
    /\ state' = [Advance("candidate") EXCEPT
                 !.material = {[binding |-> binding, target |-> target,
                                operation |-> operation, quality |-> quality]}]

ValidateAndDeliver ==
    /\ state.stage = "candidate"
    /\ LET candidate == CHOOSE item \in state.material : TRUE IN
        state' =
            IF /\ candidate.binding \in state.chosen
               /\ (candidate.target = request.target \/ Fault = "wrongTarget")
               /\ candidate.operation = request.operation
               /\ candidate.quality = "usable"
            THEN Finish("delivered", {candidate})
            ELSE Finish("failed", {})

ProviderFails ==
    /\ state.stage = "pendingProvider"
    /\ state' = Finish("failed", {})

Interrupt(outcome) ==
    /\ state.stage # "finished"
    /\ state' = Finish(outcome, {})

DeliverLate ==
    /\ Fault = "deliverLate"
    /\ state.launched
    /\ state.result.status = "cancelled"
    /\ \E binding \in state.chosen :
        state' = Finish("delivered", {[binding |-> binding, target |-> request.target,
                                       operation |-> request.operation, quality |-> "usable"]})

Done == state.stage = "finished" /\ UNCHANGED state

Next ==
    /\ UNCHANGED request
    /\ \/ MatchTarget \/ MatchAccountAndOperation
       \/ \E binding \in Bindings : Select(binding)
       \/ Reject \/ Launch \/ ProviderRequiresInteraction \/ HandleInteraction
       \/ \E binding \in Bindings, target \in Targets,
             operation \in {"read", "publish"}, quality \in {"usable", "disallowed"} :
              Capture(binding, target, operation, quality)
       \/ ValidateAndDeliver \/ ProviderFails
       \/ \E outcome \in {"cancelled", "timeout"} : Interrupt(outcome)
       \/ DeliverLate \/ Done

Spec == Init /\ [][Next]_Vars

Abstract == INSTANCE BridgeContract WITH
    Bindings <- Bindings,
    Targets <- Targets,
    Accounts <- Accounts,
    request <- request,
    call <- IF state.launched THEN state.chosen ELSE {},
    interaction <- state.prompted,
    result <- state.result

RefinesBridgeContract == Abstract!Spec
FinishedWithoutPendingMaterial == state.stage = "finished" => state.material = {}
=============================================================================
