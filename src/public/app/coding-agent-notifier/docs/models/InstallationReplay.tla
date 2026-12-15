-------------------- MODULE InstallationReplay --------------------
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS Installation

CONSTANTS BeforeUpgrade, UpgradeFailed, Upgraded, Uninstalled

ReplayInit == Init /\ intent = "upgrade" /\ refs = Targets

\* The server write fails after a desktop edit. Retry cleans the remaining
\* registration, then full uninstall starts from that upgraded state.
ReplayNext ==
    CASE phase = "start" -> Prepare
      [] phase = "desktop" -> Write("desktop")
      [] phase = "server" -> IF retried THEN Write("server")
                             ELSE IF "desktop" \in edits THEN Fail ELSE Edit("desktop")
      [] phase = "failed" -> Retry
      [] phase = "cleanup" -> RemoveHook
      [] phase = "binary" -> UpdateBinary
      [] phase = "extension" -> Finish
      [] phase = "done" -> IF intent = "upgrade" THEN BeginUninstall ELSE UNCHANGED Vars

ReplaySpec == ReplayInit /\ [][ReplayNext]_Vars /\ WF_Vars(ReplayNext)
Complete == <>(intent = "uninstall" /\ phase = "done")

Observed == refs
    \cup (IF binary # "absent" THEN {"binary"} ELSE {})
    \cup (IF binary = "old" THEN {"legacy"} ELSE {})
    \cup (IF hook THEN {"hook"} ELSE {})
    \cup (IF extension THEN {"extension"} ELSE {})
    \cup (IF "desktop" \in preserved THEN {"edit"} ELSE {})
    \cup (IF queue THEN {"queue"} ELSE {})

Matches ==
    /\ (phase = "start" /\ intent = "upgrade" /\ ~retried => Observed = BeforeUpgrade)
    /\ (phase = "failed" => Observed = UpgradeFailed)
    /\ (phase = "done" /\ intent = "upgrade" => retried /\ Observed = Upgraded)
    /\ (phase = "done" /\ intent = "uninstall" => Observed = Uninstalled)
=============================================================================
