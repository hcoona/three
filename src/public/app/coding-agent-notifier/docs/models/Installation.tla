-------------------- MODULE Installation --------------------
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS Naturals, FiniteSets

\* The two settings documents can be written or rolled back separately.
\* An external edit changes an unrelated setting after planning.
CONSTANT Fault
ASSUME Fault \in {"none", "overwrite", "earlyDelete"}
VARIABLES install, binary, hook, extension, refs, edits, preserved,
          planned, original, phase, retried
Vars == <<install, binary, hook, extension, refs, edits, preserved,
          planned, original, phase, retried>>
Targets == {"desktop", "server"}
Stable == <<install, edits, preserved, planned, original, retried>>
Artifacts == <<binary, hook, extension>>

Init ==
    /\ install \in BOOLEAN
    /\ binary \in BOOLEAN /\ (install \/ binary)
    /\ hook = binary /\ extension = binary
    /\ refs = (IF binary THEN Targets ELSE {})
    /\ edits = {} /\ preserved = {} /\ planned = {} /\ original = refs
    /\ phase = "start" /\ retried = FALSE

Prepare ==
    /\ phase = "start" /\ phase' = "desktop"
    /\ binary' = (install \/ binary) /\ hook' = (install \/ hook)
    /\ extension' = install
    /\ original' = refs /\ planned' = edits
    /\ UNCHANGED <<install, refs, edits, preserved, retried>>

Edit(t) ==
    /\ phase \in {"desktop", "server", "rollback"} /\ t \notin edits
    /\ edits' = edits \cup {t} /\ preserved' = preserved \cup {t}
    /\ UNCHANGED <<install, binary, hook, extension, refs, planned, original, phase, retried>>

Write(t, restoring) ==
    /\ IF restoring THEN phase = "rollback" /\ t = "desktop" ELSE phase = t
    /\ (t \in edits) = (t \in planned) \/ Fault = "overwrite"
    /\ refs' = IF (IF restoring THEN t \in original ELSE install)
               THEN refs \cup {t} ELSE refs \ {t}
    /\ preserved' = (preserved \ {t}) \cup (planned \cap {t})
    /\ phase' = IF restoring THEN "failed" ELSE IF t = "desktop" THEN "server" ELSE "cleanup"
    /\ UNCHANGED <<install, binary, hook, extension, edits, planned, original, retried>>

Fail ==
    /\ phase \in {"desktop", "server", "rollback", "cleanup"}
    /\ phase' = IF phase = "server" THEN "rollback" ELSE "failed"
    /\ binary' = IF Fault = "earlyDelete" THEN FALSE ELSE binary
    /\ UNCHANGED <<install, hook, extension, refs, edits, preserved, planned, original, retried>>

Interrupt ==
    /\ phase \in {"desktop", "server", "rollback", "cleanup"}
    /\ phase' = "failed"
    /\ UNCHANGED <<Artifacts, Stable, refs>>

Retry ==
    /\ phase = "failed" /\ ~retried
    /\ retried' = TRUE /\ phase' = "start"
    /\ UNCHANGED <<install, binary, hook, extension, refs, edits, preserved, planned, original>>

Finish ==
    /\ phase = "cleanup" /\ phase' = "done"
    /\ binary' = install /\ hook' = install
    /\ UNCHANGED <<Stable, extension, refs>>

Next ==
    \/ Prepare \/ Fail \/ Interrupt \/ Retry \/ Finish
    \/ \E t \in Targets : Edit(t) \/ Write(t, FALSE)
    \/ Write("desktop", TRUE)
    \/ UNCHANGED Vars
Spec == Init /\ [][Next]_Vars

Preserved == edits = preserved
UsableReferences == /\ (refs # {} => hook /\ binary)
                    /\ (extension => binary)
Completed == phase = "done" =>
    /\ binary = install /\ hook = install /\ extension = install
    /\ refs = (IF install THEN Targets ELSE {})
NoPartialUninstall == ~(~install /\ phase = "failed" /\ refs # {} /\ ~extension)
NoRecoveredUninstall == ~(~install /\ retried /\ phase = "done")
=============================================================================
