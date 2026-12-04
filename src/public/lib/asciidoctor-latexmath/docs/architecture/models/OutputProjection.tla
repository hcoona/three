--------------------------- MODULE OutputProjection -------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS RenderDecisions

CONSTANTS Policy, Variation, SameDocument, KeepExistingOnHit, SeparateTargets
ASSUME /\ Policy \in CachePolicies
       /\ Variation \in {"preamble", "engine"}

VARIABLES completed, cache, files, references
vars == <<completed, cache, files, references>>

\* The cache interface here exposes only complete, validated entries.
Variants == 1..2
Steps == 1..(IF SameDocument THEN 2 ELSE 3)
Empty == 0
Input(variant) ==
    IF variant = 1 THEN ExamplePdfRequest
    ELSE IF Variation = "engine" THEN ExampleXeLatexRequest
    ELSE [ExamplePdfRequest EXCEPT !.preamble = "preamble-b"]
Key(variant) == CacheKey(Policy, Input(variant))
Keys == {Key(variant) : variant \in Variants}
OutputTarget(variant) ==
    LET stemsDiffer == TargetStem(Policy, Input(1)) # TargetStem(Policy, Input(2))
    IN IF SeparateTargets /\ stemsDiffer THEN variant ELSE 1

Init ==
    /\ completed = 0
    /\ cache = [key \in Keys |-> Empty]
    /\ files = [target \in Variants |-> Empty]
    /\ references = [step \in Steps |-> [target |-> Empty, selected |-> Empty, hit |-> FALSE]]

CompleteRequest ==
    LET step == completed + 1
        variant == IF step = 2 THEN 2 ELSE 1
        key == Key(variant)
        target == OutputTarget(variant)
        hit == cache[key] # Empty
        selected == IF hit THEN cache[key] ELSE variant
    IN  /\ step \in Steps
        /\ completed' = step
        /\ cache' = IF hit THEN cache ELSE [cache EXCEPT ![key] = selected]
        /\ files' = IF hit /\ KeepExistingOnHit /\ files[target] # Empty
                     THEN files ELSE [files EXCEPT ![target] = selected]
        /\ references' = [references EXCEPT ![step] =
                                 [target |-> target, selected |-> selected, hit |-> hit]]

Spec == Init /\ [][CompleteRequest]_vars

LiveReferences == IF SameDocument THEN 1..completed ELSE {completed} \ {0}

OutputMatchesSelection ==
    \A step \in LiveReferences :
        files[references[step].target] = references[step].selected

=============================================================================
