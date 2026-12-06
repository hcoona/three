------------------------- MODULE PythonEntraRequest -------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

\* A service is a normalized, full PyPI source. A username in the keyring
\* call names the HTTP credential form. The operator selects an account
\* independently of that username. The native helper checks that its reply
\* channel is a pipe before calling the provider.
VARIABLES input, selectedAccount, child, frame, result
Vars == <<input, selectedAccount, child, frame, result>>

Targets == {"team-index", "team-upload", "sibling-index"}
Accounts == {"alice", "bob", "other"}
Profiles == {"alice-profile", "bob-profile"}
Operations == {"install", "publish"}
Operation(source) == IF source = "team-upload" THEN "publish" ELSE "install"
Entry(source, account, profile, tenant) ==
    [source |-> source, account |-> account, profile |-> profile, tenant |-> tenant]
Config == {Entry("team-index", "alice", "alice-profile", "tenant-a"),
           Entry("team-index", "bob", "bob-profile", "tenant-b"),
           Entry("team-upload", "bob", "bob-profile", "tenant-b")}
Binding(b) == [target |-> b.source, account |-> b.account, profile |-> b.profile,
               provider |-> "entra", operations |-> {Operation(b.source)}]
Bindings == {Binding(b) : b \in Config}

Request == [target |-> input.source, account |-> selectedAccount, profile |-> "unspecified",
            operation |-> Operation(input.source), permission |-> "unknown"]
Matches == {b \in Config : b.source = input.source /\ selectedAccount \in {"unspecified", b.account}}
TransportAllowed == input.user \in {"unspecified", "EntraToken"}
Route(b, account) ==
    [target |-> b.source, account |-> account, profile |-> b.profile,
     provider |-> "entra", operation |-> Operation(b.source)]
Call == {[route |-> Route(b, b.account), allowInteraction |-> FALSE] : b \in child}

\* The process can exit independently of a complete credential response.
Frames == [exit : {"success", "failure"}, mode : {"silent", "interactive", "unusable"},
           account : Accounts, tenant : {"tenant-a", "tenant-b"}]
Valid(f, b) == f.exit = "success" /\ f.mode = "silent" /\ f.tenant = b.tenant
Material(b, account, quality) == [route |-> Route(b, account), quality |-> quality]
Candidate == {Material(b, f.account, IF Valid(f, b) THEN "usable" ELSE "disallowed")
              : b \in child, f \in frame}
Provider == INSTANCE BridgeProvider WITH request <- Request, call <- Call,
            prompted <- FALSE, candidate <- Candidate

Init ==
    /\ input \in [source : Targets, user : {"unspecified", "EntraToken", "other"},
                 output : {"pipe", "other"}]
    /\ selectedAccount \in Accounts \cup {"unspecified"}
    /\ child = {} /\ frame = {}
    /\ result = [status |-> "pending", credentials |-> {}]
Waiting == result.status = "pending" /\ frame = {}
Start(b, outputAllowed) ==
    /\ Waiting /\ child = {} /\ Matches = {b} /\ TransportAllowed /\ outputAllowed
    /\ child' = {b}
    /\ UNCHANGED <<frame, result>>
Receive ==
    /\ Waiting /\ child # {}
    /\ \E f \in Frames : frame' = {f}
    /\ UNCHANGED <<child, result>>
Finish(status, credentials) ==
    /\ result' = [status |-> status, credentials |-> credentials]
    /\ frame' = {} /\ UNCHANGED child
Resolve ==
    \E b \in child, f \in frame :
        IF Valid(f, b) /\ f.account = b.account
        THEN Finish("delivered", {Material(b, b.account, "usable")})
        ELSE Finish("failed", {})

Step ==
    \/ \E b \in Matches : Start(b, input.output = "pipe")
    \/ Receive \/ Resolve
    \/ Waiting /\ Finish("failed", {})
    \/ \E reason \in {"cancelled", "timeout"} : Finish(reason, {})
Next == UNCHANGED <<input, selectedAccount>> /\
        IF result.status = "pending" THEN Step ELSE UNCHANGED <<child, frame, result>>
Spec == Init /\ [][Next]_Vars
RefinesProvider == Provider!Spec
RefinesContract == Provider!Contract!Spec

EligibleLaunch ==
    \A b \in child : TransportAllowed /\ Matches = {b}
PipeBeforeLaunch == child # {} => input.output = "pipe"
NoPendingAfterReturn == result.status # "pending" => frame = {}
NoSilentPublish ==
    ~(input.source = "team-upload" /\ input.user = "EntraToken" /\ selectedAccount = "bob"
      /\ result.status = "delivered")

\* Fault alternatives check the model's binding and reply projections.
With(step) == Next \/ (UNCHANGED <<input, selectedAccount>> /\ result.status = "pending" /\ step)
HostOnly == With(child = {} /\ \E b \in Config : child' = {b} /\ UNCHANGED <<frame, result>>)
AllowAnyOutput == With(\E b \in Matches : Start(b, TRUE))
AcceptsUnconfirmed ==
    With(\E b \in child, f \in frame :
            f.exit = "failure" /\ f.mode = "silent" /\ f.account = b.account /\ f.tenant = b.tenant
            /\ Finish("delivered", {Material(b, b.account, "usable")}))
=============================================================================
