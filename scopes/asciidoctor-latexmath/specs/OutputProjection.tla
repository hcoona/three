--------------------------- MODULE OutputProjection -------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS RenderDecisions

CONSTANTS Policy, Variation, SameDocument, KeepExistingOnHit, SeparateTargets, MixedTargetOrder
ASSUME /\ Policy \in CachePolicies
       /\ Variation \in {"preamble", "engine"}
       /\ MixedTargetOrder \in {"none", "explicit-first", "automatic-first"}
       /\ (MixedTargetOrder # "none" => SameDocument)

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
Explicit(step) ==
    \/ MixedTargetOrder = "explicit-first" /\ step = 1
    \/ MixedTargetOrder = "automatic-first" /\ step = 2

PathClaimedByAnother(target, variant) ==
    \E previous \in 1..completed :
        /\ references[previous].target = target
        /\ references[previous].selected # variant

OutputTarget(step, variant) ==
    IF MixedTargetOrder # "none"
    THEN IF SeparateTargets /\ PathClaimedByAnother(1, variant)
         THEN IF Explicit(step) THEN Empty ELSE 2
         ELSE 1
    ELSE LET stemsDiffer == TargetStem(Policy, Input(1)) # TargetStem(Policy, Input(2))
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
        target == OutputTarget(step, variant)
        hit == cache[key] # Empty
        selected == IF hit THEN cache[key] ELSE variant
    IN  /\ step \in Steps
        /\ completed' = step
        /\ IF target = Empty
           THEN UNCHANGED <<cache, files, references>>
           ELSE /\ cache' = IF hit THEN cache ELSE [cache EXCEPT ![key] = selected]
                /\ files' = IF hit /\ KeepExistingOnHit /\ files[target] # Empty
                             THEN files ELSE [files EXCEPT ![target] = selected]
                /\ references' = [references EXCEPT ![step] =
                                        [target |-> target, selected |-> selected, hit |-> hit]]

Spec == Init /\ [][CompleteRequest]_vars

LiveReferences ==
    {step \in (IF SameDocument THEN 1..completed ELSE {completed} \ {0}) :
        references[step].target # Empty}

OutputMatchesSelection ==
    \A step \in LiveReferences :
        files[references[step].target] = references[step].selected

MixedTargetsFollowClaims ==
    (MixedTargetOrder # "none" /\ completed = 2) =>
        /\ references[1].target = 1
        /\ IF Explicit(2)
           THEN /\ references[2].target = Empty
                /\ cache[Key(2)] = Empty
           ELSE references[2].target = 2

=============================================================================
