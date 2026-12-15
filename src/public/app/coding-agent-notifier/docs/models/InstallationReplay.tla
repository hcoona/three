-------------------- MODULE InstallationReplay --------------------
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS Installation

CONSTANTS BeforeSwitch, SwitchFailed, Switched, UninstallFailed, Uninstalled

ReplayInit == Init /\ intent = "switch" /\ refs = {"desktop"}

\* Both first attempts fail at the server write. During removal an
\* intervening desktop edit prevents rollback of the first write.
ReplayNext ==
    CASE phase = "start" -> Prepare
      [] phase = "desktop" -> Write("desktop", FALSE)
      [] phase = "server" -> IF retried THEN Write("server", FALSE) ELSE Fail
      [] phase = "rollback" -> IF "desktop" \in edits THEN Fail ELSE Edit("desktop")
      [] phase = "failed" -> Retry
      [] phase = "cleanup" -> Finish
      [] phase = "done" -> IF intent = "switch" THEN BeginUninstall ELSE UNCHANGED Vars

\* Only the replay driver must advance; the general model has no fairness assumption.
ReplaySpec == ReplayInit /\ [][ReplayNext]_Vars /\ WF_Vars(ReplayNext)
Complete == <>(intent = "uninstall" /\ phase = "done")

Observed == refs
    \cup (IF binary THEN {"binary"} ELSE {})
    \cup (IF hook THEN {"hook"} ELSE {})
    \cup (IF extension THEN {"extension"} ELSE {})
    \cup (IF "desktop" \in preserved THEN {"edit"} ELSE {})

Matches ==
    /\ phase = "start" /\ ~retried =>
        Observed = (IF intent = "switch" THEN BeforeSwitch ELSE Switched)
    /\ phase = "failed" =>
        Observed = (IF intent = "switch" THEN SwitchFailed ELSE UninstallFailed)
    /\ phase = "done" =>
        retried /\ Observed = (IF intent = "switch" THEN Switched ELSE Uninstalled)
=============================================================================
