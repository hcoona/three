-------------------------- MODULE EntraAuthority --------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

\* After unique binding selection, with the existing account, scope and
\* interaction checks. The caller selector survives provider routing.
VARIABLES selector, profile, route, actual, authority, delivered
vars == <<selector, profile, route, actual, authority, delivered>>
Tenants == {"fixed", "other", "msa"}
Init ==
    /\ selector \in (Tenants \cup {"common", "organizations"})
    /\ profile \in {"single", "multi", "legacy"}
    /\ route = "none" /\ actual = "none" /\ authority = "none"
    /\ delivered = FALSE
Start ==
    /\ route = "none" /\ (profile # "single" \/ selector = "fixed")
    /\ route' = IF profile = "legacy" /\ selector = "common"
                  THEN "organizations+passthrough" ELSE selector
    /\ UNCHANGED <<actual, authority, delivered>>
Receive ==
    /\ route # "none" /\ actual = "none"
    /\ actual' \in Tenants \cup {"zero", "alias"}
    /\ authority' \in Tenants \cup {"untrusted", "alias"}
    /\ UNCHANGED <<route, delivered>>
Permit ==
    /\ actual \in Tenants
    /\ authority = actual
    /\ CASE selector = "common" -> TRUE
          [] selector = "organizations" -> actual # "msa"
          [] OTHER -> selector = actual
Deliver ==
    /\ delivered = FALSE /\ delivered' = TRUE
    /\ UNCHANGED <<route, actual, authority>>
Step == Start \/ Receive \/ (Deliver /\ Permit) \/ UNCHANGED vars
Fixed == UNCHANGED <<selector, profile>>
Next == Fixed /\ Step
SkipAuthority == Fixed /\ (Step \/ (Deliver /\ actual = "fixed" /\ selector = "common"))
Spec == Init /\ [][Next]_vars
Bound ==
    /\ (profile = "single" /\ route # "none" => selector = "fixed")
    /\ (selector = "organizations" => route \in {"none", "organizations"})
Confirmed ==
    delivered => /\ actual \in Tenants /\ authority = actual
                 /\ (selector \in Tenants => selector = actual)
                 /\ (selector = "organizations" => actual # "msa")
=============================================================================
