---------------------------- MODULE WslInterop ----------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

\* Compose the adapters' selected binding with one Windows provider request.
\* The executable changes spelling across the mount. The profile stays native
\* to Windows. Pipe closure can race both frame receipt and provider exit.
VARIABLES adapter, profile, available, call, reply, status
Vars == <<adapter, profile, available, call, reply, status>>
Profiles == {"work", "personal"}
Clients == {"git", "nuget", "python", "npm"}
Invocation == [host |-> "windows", profile |-> profile, interactive |-> FALSE]
Init ==
    /\ adapter \in Clients /\ profile \in Profiles /\ available \in BOOLEAN
    /\ call = {} /\ reply = "none" /\ status = "ready"
Start ==
    /\ status = "ready" /\ available
    /\ call' = {Invocation} /\ status' = "running"
    /\ UNCHANGED reply
Receive ==
    /\ status = "running"
    /\ reply' \in {"valid", "invalid"} /\ status' = "received"
    /\ UNCHANGED call
End(outcome) ==
    /\ status' = outcome /\ reply' = "none"
    /\ UNCHANGED call
Advance ==
    \/ Start \/ Receive
    \/ status = "received" /\ reply = "valid" /\ End("delivered")
    \/ status \in {"ready", "running", "received"} /\ End("failed")
Next == (Advance /\ UNCHANGED <<adapter, profile, available>>) \/ UNCHANGED Vars
Spec == Init /\ [][Next]_Vars
BoundCall == call = {} \/ (available /\ call = {Invocation})
Released == status # "received" => reply = "none"
Confirmed == [][(status # "delivered" /\ status' = "delivered") =>
                (call = {Invocation} /\ reply = "valid")]_Vars
Terminal == [][(status \in {"failed", "delivered"} => (UNCHANGED Vars))]_Vars
=============================================================================
