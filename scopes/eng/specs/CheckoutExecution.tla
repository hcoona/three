-------------------------- MODULE CheckoutExecution -------------------------
\* ENG-004. An installed tool and a direct build obey the same rule.
SameTool(requested, origin) == requested.tool = origin.tool

Usable(requested, build) ==
    /\ build.known /\ build.succeeded /\ build.present
    /\ SameTool(requested, build.origin)

SelectBuild(requested, build) ==
    IF Usable(requested, build) THEN {build.output} ELSE {}

\* Every invocation still reads the selected checkout, including local edits.
SameCheckout(requested, observed) == requested = observed

MayAnswer(requested, selected, running, inputs) ==
    /\ running \in selected
    /\ SameCheckout(requested.checkout, inputs)
=============================================================================
