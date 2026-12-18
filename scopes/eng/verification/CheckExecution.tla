--------------------------- MODULE CheckExecution ---------------------------
EXTENDS CheckoutExecution

VARIABLES target, builtFrom, inputs, status, offered, running

Base == [tree |-> "left", revision |-> "base", edits |-> "clean"]
Snapshots ==
    [tree : {"left", "right"}, revision : {"base", "candidate"},
     edits : {"clean", "C", "D"}]
    \union {[Base EXCEPT !.revision = "business"],
            [Base EXCEPT !.revision = "registration"],
            [Base EXCEPT !.revision = "dependency"],
            [Base EXCEPT !.edits = "registration"]}

\* C and D are independent rule edits. Registration changes only runtime data.
Source(s) ==
    [checkout |-> s,
     tool |-> [rule |-> IF s.edits \in {"C", "D"} THEN s.edits
                       ELSE IF s.revision = "candidate" THEN "B" ELSE "A",
               dependency |-> IF s.revision = "dependency" THEN "new" ELSE "old"]]

Init ==
    /\ target = Base /\ builtFrom = Base /\ inputs = Base
    /\ status = "ready" /\ offered = "local" /\ running = "local"
Next ==
    \/ /\ target' \in Snapshots /\ UNCHANGED <<builtFrom, inputs, status, offered, running>>
    \/ /\ builtFrom' \in Snapshots /\ UNCHANGED <<target, inputs, status, offered, running>>
    \/ /\ inputs' \in Snapshots /\ UNCHANGED <<target, builtFrom, status, offered, running>>
    \/ /\ status' \in {"ready", "failed", "missing", "unknown"}
       /\ UNCHANGED <<target, builtFrom, inputs, offered, running>>
    \/ /\ offered' \in {"local", "installed"}
       /\ UNCHANGED <<target, builtFrom, inputs, status, running>>
    \/ /\ running' \in {"local", "installed", "none"}
       /\ UNCHANGED <<target, builtFrom, inputs, status, offered>>

Request == Source(target)
Candidate == [origin |-> Source(builtFrom), output |-> offered,
              known |-> status # "unknown", succeeded |-> status # "failed",
              present |-> status # "missing"]
Selected == SelectBuild(Request, Candidate)

\* Independent expectations group the ordinary revisions and catalog edits.
Class(s) ==
    IF s.edits \in {"C", "D"} THEN s.edits
    ELSE IF s.revision \in {"candidate", "dependency"} THEN s.revision ELSE "base"
Expected == status = "ready" /\ Class(target) = Class(builtFrom)
ExactBuild == Selected = IF Expected THEN {offered} ELSE {}
OneCheckout ==
    MayAnswer(Request, Selected, running, inputs) <=>
        Expected /\ running = offered /\ inputs = target

RequireRevision(a, b) == a.tool = b.tool /\ a.checkout.revision = b.checkout.revision
RequireWorktree(a, b) == a.tool = b.tool /\ a.checkout.tree = b.checkout.tree
ReuseDirty(a, b) ==
    \/ a.tool = b.tool
    \/ /\ a.checkout.tree = b.checkout.tree /\ a.checkout.revision = b.checkout.revision
       /\ a.checkout.edits # "clean" /\ b.checkout.edits # "clean"
IgnoreDependency(a, b) == a.tool.rule = b.tool.rule
RequireLocal(t, b) == IF Usable(t, b) /\ b.output = "local" THEN {b.output} ELSE {}
TrustUnknown(t, b) == IF Usable(t, [b EXCEPT !.known = TRUE]) THEN {b.output} ELSE {}
FallBackToInstalled(t, b) ==
    IF ~b.succeeded THEN {"installed"} ELSE IF Usable(t, b) THEN {b.output} ELSE {}
AssumeOutput(t, b) == IF Usable(t, [b EXCEPT !.present = TRUE]) THEN {b.output} ELSE {}
IgnoreWorktree(a, b) == a.revision = b.revision /\ a.edits = b.edits
IgnoreRevision(a, b) == a.tree = b.tree /\ a.edits = b.edits
MixCheckouts(t, selected, executable, observed) == executable \in selected
TrustPath(t, selected, executable, observed) == observed = t.checkout /\ selected # {}
=============================================================================
