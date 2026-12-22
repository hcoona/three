-------------------- MODULE Installation --------------------
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS Naturals

\* A dedicated 1.0.0 hook invokes a command absent from the new worker.
\* A queued event is pending at the start of each legacy installation.
CONSTANT Fault
ASSUME Fault \in {"none", "overwrite", "earlyDelete", "earlyReplace", "purge"}
VARIABLES intent, binary, hook, extension, queue, refs, edits, preserved,
          planned, phase, retried
Vars == <<intent, binary, hook, extension, queue, refs, edits, preserved,
          planned, phase, retried>>
Targets == {"desktop", "server"}
Artifacts == <<binary, hook, extension, queue>>
Settings == <<refs, edits, preserved, planned>>

Init ==
    /\ intent \in {"fresh", "upgrade", "uninstall"}
    /\ binary = (IF intent = "fresh" THEN "absent" ELSE "old")
    /\ hook = (binary = "old") /\ extension = hook /\ queue = hook
    /\ refs \in (IF hook THEN SUBSET Targets ELSE {{}})
    /\ edits = {} /\ preserved = {} /\ planned = {}
    /\ phase = "start" /\ retried = FALSE

Prepare ==
    /\ phase = "start" /\ phase' = (IF hook THEN "desktop" ELSE "cleanup")
    /\ extension' = (intent # "uninstall" /\ extension)
    /\ binary' = (IF Fault = "earlyReplace" /\ intent = "upgrade" THEN "new" ELSE binary)
    /\ planned' = edits
    /\ UNCHANGED <<intent, hook, queue, refs, edits, preserved, retried>>

\* A changed snapshot blocks a write. Retry skips already-clean targets.
Edit(t) ==
    /\ phase \in Targets /\ t \notin edits
    /\ edits' = edits \cup {t} /\ preserved' = preserved \cup {t}
    /\ UNCHANGED <<intent, Artifacts, refs, planned, phase, retried>>

Write(t) ==
    /\ phase = t
    /\ t \notin refs \/ (t \in edits) = (t \in planned) \/ Fault = "overwrite"
    /\ refs' = refs \ {t}
    /\ preserved' = IF t \in refs THEN (preserved \ {t}) \cup (planned \cap {t})
                    ELSE preserved
    /\ phase' = IF t = "desktop" THEN "server" ELSE "cleanup"
    /\ UNCHANGED <<intent, Artifacts, edits, planned, retried>>

Fail ==
    /\ phase \in {"desktop", "server", "cleanup", "binary", "extension"}
    /\ phase' = "failed"
    /\ binary' = IF Fault = "earlyDelete" \/ (phase = "extension" /\ intent = "fresh")
                 THEN "absent" ELSE binary
    /\ UNCHANGED <<intent, hook, extension, queue, Settings, retried>>

Interrupt ==
    /\ phase \in {"desktop", "server", "cleanup", "binary", "extension"}
    /\ phase' = "failed"
    /\ UNCHANGED <<intent, Artifacts, Settings, retried>>

Retry ==
    /\ phase = "failed" /\ ~retried
    /\ retried' = TRUE /\ phase' = "start"
    /\ UNCHANGED <<intent, Artifacts, Settings>>

RemoveHook ==
    /\ phase = "cleanup" /\ hook' = FALSE /\ phase' = "binary"
    /\ UNCHANGED <<intent, binary, extension, queue, Settings, retried>>

UpdateBinary ==
    /\ phase = "binary"
    /\ binary' = IF intent = "uninstall" THEN "absent" ELSE "new"
    /\ queue' = (queue /\ intent # "uninstall" /\ Fault # "purge")
    /\ phase' = IF intent = "uninstall" THEN "done" ELSE "extension"
    /\ UNCHANGED <<intent, hook, extension, Settings, retried>>

Finish ==
    /\ phase = "extension" /\ extension' = TRUE /\ phase' = "done"
    /\ UNCHANGED <<intent, binary, hook, queue, Settings, retried>>

BeginUninstall ==
    /\ phase = "done" /\ intent \in {"fresh", "upgrade"}
    /\ intent' = "uninstall" /\ phase' = "start" /\ retried' = FALSE
    /\ UNCHANGED <<Artifacts, Settings>>

Next ==
    \/ Prepare \/ Fail \/ Interrupt \/ Retry
    \/ \E t \in Targets : Edit(t) \/ Write(t)
    \/ RemoveHook \/ UpdateBinary \/ Finish \/ BeginUninstall
    \/ UNCHANGED Vars
Spec == Init /\ [][Next]_Vars

Preserved == edits = preserved
UsableReferences == /\ (refs # {} => hook)
                    /\ (hook => binary = "old")
                    /\ (extension => binary # "absent")
KeepQueue == intent = "upgrade" => queue
Completed == phase = "done" =>
    /\ ~hook /\ refs = {}
    /\ binary = (IF intent = "uninstall" THEN "absent" ELSE "new")
    /\ extension = (intent # "uninstall")
    /\ (intent = "uninstall" => ~queue)
NoPartialUninstall == ~(intent = "uninstall" /\ phase = "failed" /\ refs # {} /\ ~extension)
NoRecoveredUninstall == ~(intent = "uninstall" /\ retried /\ phase = "done")
=============================================================================
