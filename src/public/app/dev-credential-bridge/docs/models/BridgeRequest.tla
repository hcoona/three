----------------------------- MODULE BridgeRequest ----------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

VARIABLES request, call, prompted, candidate, result

Targets == {"shared-repo", "package-feed", "unbound"}
Accounts == {"alice", "bob"}
Profiles == {"developer", "publisher"}
Operations == {"read", "publish"}
Binding(target, account, profile, provider, ops) ==
    [target |-> target, account |-> account, profile |-> profile, provider |-> provider, operations |-> ops]
Bindings ==
    {Binding("shared-repo", "alice", "developer", "first", {"read"}),
     Binding("shared-repo", "bob", "developer", "first", {"read"}),
     Binding("package-feed", "alice", "developer", "second", {"read"}),
     Binding("package-feed", "alice", "publisher", "second", Operations)}

Provider == INSTANCE BridgeProvider
Init == Provider!Init
Spec == Provider!Spec
RefinesBridgeContract == Provider!Contract!Spec
FinishedWithoutPendingMaterial == Provider!FinishedWithoutPendingMaterial
ExplicitSelectorsPreserved ==
    \A c \in call :
        /\ c.route.target = request.target /\ c.route.operation = request.operation
        /\ request.account \in {"unspecified", c.route.account}
        /\ request.profile \in {"unspecified", c.route.profile}
        /\ c.allowInteraction = (request.permission = "allowed")
\* Each mutation adds exactly one faulty transition to the ordinary provider.
WithMutation(step) == Provider!Next \/ (UNCHANGED request /\ step)
AmbiguousLaunch ==
    /\ Provider!Pending /\ call = {}
    /\ \E b \in Provider!Contract!Authorized(request) : Provider!Invoke(Provider!Contract!Invocation(b, request))
WidenPermission ==
    /\ Provider!Pending /\ call = {}
    /\ \E b \in Bindings : /\ Provider!Contract!Authorized(request) = {b}
                            /\ Provider!Invoke([Provider!Contract!Invocation(b, request) EXCEPT !.allowInteraction = TRUE])
UnpermittedPrompt == Provider!Awaiting /\ ~prompted /\ Provider!Prompt
WrongTarget ==
    \E c \in call, item \in candidate :
        /\ Provider!Contract!EligibleCredential([item EXCEPT !.route.target = c.route.target], call)
        /\ Provider!Finish("delivered", candidate)
LateDelivery ==
    /\ result.status = "cancelled"
    /\ \E c \in call : Provider!Finish("delivered", {Provider!Contract!Material(c.route, "usable")})
AmbiguousNext == WithMutation(AmbiguousLaunch)
WidenedNext == WithMutation(WidenPermission)
PromptNext == WithMutation(UnpermittedPrompt)
WrongTargetNext == WithMutation(WrongTarget)
LateDeliveryNext == WithMutation(LateDelivery)

WrongProfileOnly ==
    \E c \in call, item \in candidate :
        /\ item.quality = "usable" /\ item.route.profile # c.route.profile
        /\ [item.route EXCEPT !.profile = c.route.profile] = c.route
NoProfileRejection ==
    [][(WrongProfileOnly) => result'.status # "failed"]_Provider!Vars
NoExplicitPublish == ~(request.profile = "publisher" /\ request.operation = "publish" /\ result.status = "delivered")
NoInterruptAfterReceipt ==
    [][(candidate # {} /\ result.status = "pending") => result'.status # "cancelled"]_Provider!Vars
=============================================================================
