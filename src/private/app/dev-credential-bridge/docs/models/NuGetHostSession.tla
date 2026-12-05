---------------------------- MODULE NuGetHostSession ----------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

\* One NuGet process, one scheme and server. Each identity stands for the
\* account, tenant and profile selected by the operator. All sources here
\* share that authority. An absent binding admits no identity.
CONSTANT SourceSets
VARIABLES sources, cached, delivery
Vars == <<sources, cached, delivery>>

Authorized(s) == CASE s \in {"feed-a", "feed-c"} -> {"alice"}
                   [] s = "feed-b" -> {"bob"}
                   [] OTHER -> {}
Use(s, id) == delivery' = {[source |-> s, identity |-> id]}

Init == sources \in SourceSets /\ cached = {} /\ delivery = {}
\* A successful plugin response has the exact-source contract checked by
\* NuGetEntraRequest. Unsuccessful responses release no new material.
FromPlugin(s) == \E id \in Authorized(s) : cached = {} /\ cached' = {id} /\ Use(s, id)
FromCache(s) == \E id \in cached : Use(s, id) /\ UNCHANGED cached
Evict == cached' = {} /\ UNCHANGED delivery

Next == UNCHANGED sources /\ (Evict \/ \E s \in sources : FromPlugin(s) \/ FromCache(s))
Spec == Init /\ [][Next]_Vars
AuthorizedUse == \A d \in delivery : d.identity \in Authorized(d.source)
=============================================================================
