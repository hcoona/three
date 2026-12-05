----------------------------- MODULE BridgeRequest ----------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

CONSTANT Fault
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
Spec == Provider!Spec
RefinesBridgeContract == Provider!Contract!Spec
FinishedWithoutPendingMaterial == Provider!FinishedWithoutPendingMaterial
ExplicitSelectorsPreserved ==
    \A c \in call :
        /\ c.route.target = request.target /\ c.route.operation = request.operation
        /\ request.account \in {"unspecified", c.route.account}
        /\ request.profile \in {"unspecified", c.route.profile}
        /\ c.allowInteraction = (request.permission = "allowed")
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
