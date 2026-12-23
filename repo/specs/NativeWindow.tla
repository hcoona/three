-------------------------- MODULE NativeWindow ---------------------------
EXTENDS Naturals, Sequences

\* PLATFORM-013. One full attempt after selection. The wire may finish
\* anywhere in the window; only the foreground records observations.
CONSTANTS Profiles, Input(_)
VARIABLES profile, wire, drained, native, isolated, bound, calls, failed, gaps
vars == <<profile, wire, drained, native, isolated, bound, calls, failed, gaps>>
facts == Input(profile)
Init ==
    /\ profile \in Profiles
    /\ wire = "new" /\ drained = FALSE /\ native = "pending"
    /\ isolated = FALSE /\ bound = FALSE
    /\ calls = <<>> /\ failed = {} /\ gaps = {}

Start ==
    /\ wire = "new"
    /\ wire' = IF facts.child THEN "created" ELSE "unavailable"
    /\ calls' = IF facts.child THEN Append(calls, "start") ELSE calls
    /\ UNCHANGED <<profile, drained, native, isolated, bound, failed, gaps>>
Submit ==
    /\ wire = "created"
    /\ wire' = IF facts.send THEN "running" ELSE "unavailable"
    /\ calls' = Append(calls, IF facts.send THEN "send" ELSE "reap")
    /\ UNCHANGED <<profile, drained, native, isolated, bound, failed, gaps>>

Drain ==
    /\ wire = "running" /\ wire' = "returned" /\ drained' = TRUE
    /\ UNCHANGED <<profile, native, isolated, bound, calls, failed, gaps>>

Record(k) ==
    /\ calls' = Append(calls, k)
    /\ failed' = failed \cup (facts.fail \cap {k})
    /\ gaps' = gaps \cup (facts.missing \cap {k})

\* Native discovery, dispatch and sealing are serial in this caller.
\* The Node stage includes establishing that no workspace is required.
\* The cost hint never determines which native checks are required.
MayOverlap == facts.workspace
NodeWork == facts.node
Fallback == isolated /\ wire = "closed"
Dotnet ==
    /\ native = "pending"
    /\ ((MayOverlap /\ wire \in {"running", "returned"}) \/ Fallback)
    /\ native' = "dotnet" /\ Record("dotnet")
    /\ UNCHANGED <<profile, wire, drained, isolated, bound>>
AfterNode == "node"
Node ==
    /\ native = "dotnet" /\ native' = AfterNode
    /\ Record(IF NodeWork THEN "node" ELSE "noNode")
    /\ UNCHANGED <<profile, wire, drained, isolated, bound>>

\* Include gem discovery even when it establishes an empty set.
Ruby ==
    /\ native = "node" /\ native' = "closed" /\ Record("ruby")
    /\ UNCHANGED <<profile, wire, drained, isolated, bound>>

Joinable == wire = "unavailable"
            \/ (wire = "returned" /\ (~MayOverlap \/ native = "closed"))
AfterJoin == "closed"
Join ==
    /\ Joinable /\ wire' = AfterJoin /\ Record("shared")
    /\ UNCHANGED <<profile, drained, native, isolated, bound>>
CanIsolate == wire = "closed"
Isolate ==
    /\ ~isolated /\ CanIsolate /\ isolated' = TRUE /\ Record("isolated")
    /\ UNCHANGED <<profile, wire, drained, native, bound>>
CanBind == isolated /\ native = "closed"
Bind ==
    /\ ~bound /\ CanBind /\ bound' = TRUE /\ Record("bind")
    /\ UNCHANGED <<profile, wire, drained, native, isolated>>

Next == Start \/ Submit \/ Drain \/ Dotnet \/ Node \/ Ruby \/ Join \/ Isolate \/ Bind
        \/ (bound /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)
===========================================================================
