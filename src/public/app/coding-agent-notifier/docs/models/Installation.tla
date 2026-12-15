-------------------- MODULE Installation --------------------
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS Naturals, FiniteSets

\* The two settings documents can be written or rolled back separately.
\* An external edit changes an unrelated setting after planning.
CONSTANT Fault
ASSUME Fault \in {"none", "overwrite", "earlyDelete", "uninstallFirst", "rewrite"}
VARIABLES intent, binary, hook, extension, refs, edits, preserved,
          planned, original, written, phase, retried
Vars == <<intent, binary, hook, extension, refs, edits, preserved,
          planned, original, written, phase, retried>>
Targets == {"desktop", "server"}
Stable == <<intent, edits, preserved, planned, original, written, retried>>
Artifacts == <<binary, hook, extension>>
Installing == intent # "uninstall"

\* A switch is an in-place upgrade. Either settings file may need repair.
Init ==
    /\ intent \in {"install", "switch", "uninstall"}
    /\ binary = (intent # "install")
    /\ hook = binary /\ extension = binary
    /\ IF intent = "switch" THEN refs \in SUBSET Targets
       ELSE refs = (IF binary THEN Targets ELSE {})
    /\ edits = {} /\ preserved = {} /\ planned = {} /\ original = refs
    /\ written = {} /\ phase = "start" /\ retried = FALSE

\* A later full removal acts on the files left by a successful switch.
BeginUninstall ==
    /\ intent = "switch" /\ phase = "done"
    /\ intent' = "uninstall" /\ phase' = "start" /\ retried' = FALSE
    /\ original' = refs /\ planned' = {} /\ written' = {}
    /\ UNCHANGED <<Artifacts, refs, edits, preserved>>

Prepare ==
    /\ phase = "start" /\ phase' = "desktop"
    /\ binary' = (Installing \/ binary) /\ hook' = (Installing \/ hook)
    /\ extension' = Installing
    /\ original' = refs /\ planned' = edits /\ written' = {}
    /\ UNCHANGED <<intent, refs, edits, preserved, retried>>

UninstallFirst ==
    /\ Fault = "uninstallFirst" /\ intent = "switch" /\ phase = "start" /\ extension
    /\ extension' = FALSE
    /\ UNCHANGED <<Stable, binary, hook, refs, phase>>

Edit(t) ==
    /\ phase \in {"desktop", "server", "rollback"} /\ t \notin edits
    /\ edits' = edits \cup {t} /\ preserved' = preserved \cup {t}
    /\ UNCHANGED <<intent, Artifacts, refs, planned, original, written, phase, retried>>

Write(t, restoring) ==
    /\ IF restoring THEN phase = "rollback" /\ t = "desktop" ELSE phase = t
    /\ (t \in edits) = (t \in planned) \/ Fault = "overwrite"
    /\ LET desired == IF restoring THEN t \in original ELSE Installing
       IN IF (t \in refs) = desired /\ Fault # "rewrite"
          THEN UNCHANGED <<refs, preserved, written>>
          ELSE /\ refs' = IF desired THEN refs \cup {t} ELSE refs \ {t}
               /\ preserved' = (preserved \ {t}) \cup (planned \cap {t})
               /\ written' = written \cup {t}
    /\ phase' = IF restoring THEN "failed" ELSE IF t = "desktop" THEN "server" ELSE "cleanup"
    /\ UNCHANGED <<intent, Artifacts, edits, planned, original, retried>>

Fail ==
    /\ phase \in {"desktop", "server", "rollback", "cleanup"}
    /\ phase' = IF phase = "server" /\ "desktop" \in written THEN "rollback" ELSE "failed"
    /\ binary' = IF Fault = "earlyDelete" THEN FALSE ELSE binary
    /\ UNCHANGED <<Stable, hook, extension, refs>>

Interrupt ==
    /\ phase \in {"desktop", "server", "rollback", "cleanup"}
    /\ phase' = "failed"
    /\ UNCHANGED <<Artifacts, Stable, refs>>

Retry ==
    /\ phase = "failed" /\ ~retried
    /\ retried' = TRUE /\ phase' = "start"
    /\ UNCHANGED <<intent, Artifacts, refs, edits, preserved, planned, original, written>>

Finish ==
    /\ phase = "cleanup" /\ phase' = "done"
    /\ binary' = Installing /\ hook' = Installing
    /\ UNCHANGED <<Stable, extension, refs>>

Next ==
    \/ Prepare \/ Fail \/ Interrupt \/ Retry \/ Finish \/ BeginUninstall \/ UninstallFirst
    \/ \E t \in Targets : Edit(t) \/ Write(t, FALSE)
    \/ Write("desktop", TRUE)
    \/ UNCHANGED Vars
Spec == Init /\ [][Next]_Vars

Preserved == edits = preserved
UsableReferences == /\ (refs # {} => hook /\ binary)
                    /\ (extension => binary)
Completed == phase = "done" =>
    /\ binary = Installing /\ hook = Installing /\ extension = Installing
    /\ refs = (IF Installing THEN Targets ELSE {})
SwitchContinuity == intent = "switch" =>
    /\ binary /\ hook /\ extension
    /\ original \subseteq refs
KeepCurrent == intent = "switch" => original \cap written = {}
NoPartialUninstall == ~(intent = "uninstall" /\ phase = "failed" /\ refs # {} /\ ~extension)
NoRecoveredUninstall == ~(intent = "uninstall" /\ retried /\ phase = "done")
=============================================================================
