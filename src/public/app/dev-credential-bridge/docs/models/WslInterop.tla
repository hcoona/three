---------------------------- MODULE WslInterop ----------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

\* Compose the adapters' selected binding with one Windows provider request.
\* The executable changes spelling across the mount. The profile stays native
\* to Windows. Pipe closure can race both frame receipt and provider exit.
VARIABLES adapter, profile, available, call, reply, exited, status
Vars == <<adapter, profile, available, call, reply, exited, status>>
Profiles == {"work", "personal"}
Clients == {"git", "nuget", "python", "npm"}
Invocation == [host |-> "windows", profile |-> profile, interactive |-> FALSE]
Init ==
    /\ adapter \in Clients /\ profile \in Profiles /\ available \in BOOLEAN
    /\ call = {} /\ reply = "none" /\ exited = "pending" /\ status = "ready"
Start ==
    /\ status = "ready" /\ available
    /\ call' = {Invocation} /\ status' = "running"
    /\ UNCHANGED <<reply, exited>>
Receive ==
    /\ status = "running" /\ reply = "none"
    /\ reply' \in {"valid", "invalid"}
    /\ UNCHANGED <<call, exited, status>>
ObserveExit ==
    /\ status = "running" /\ exited = "pending"
    /\ exited' \in {"success", "failure"}
    /\ UNCHANGED <<call, reply, status>>
End(outcome) ==
    /\ status' = outcome /\ reply' = "none"
    /\ UNCHANGED <<call, exited>>
Advance ==
    \/ Start \/ Receive \/ ObserveExit
    \/ status = "running" /\ reply = "valid" /\ exited = "success" /\ End("delivered")
    \/ status \in {"ready", "running"} /\ End("failed")
Fixed == UNCHANGED <<adapter, profile, available>>
Next == (Advance /\ Fixed) \/ UNCHANGED Vars
EarlyDelivery == Next \/ (Fixed /\ status = "running" /\ reply = "valid" /\ End("delivered"))
Spec == Init /\ [][Next]_Vars
BoundCall == call = {} \/ (available /\ call = {Invocation})
Released == status # "running" => reply = "none"
Confirmed == [][(status # "delivered" /\ status' = "delivered") =>
                (call = {Invocation} /\ reply = "valid" /\ exited = "success")]_Vars
Terminal == [][(status \in {"failed", "delivered"} => (UNCHANGED Vars))]_Vars
=============================================================================
