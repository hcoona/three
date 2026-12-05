------------------------- MODULE WindowsOutputChecks --------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS WindowsOutputHandoff

\* The source passes these even though it fails the stronger public refinement.
TypedExitHasFrame == exit \in {"0", "1"} => Seen("frameVisible") /\ exit = TypedExit
PublishedInTimeWins == exit # "running" /\ Before("published", "watchdogRead") => exit = TypedExit
CutoffBeforeObservation == exit # "running" /\ Before("watchdogRead", "writeReturned") => exit = "2"

\* An allowed transport failure can have complete bytes when observation came too late.
NoReadableFrameAfterCutoff ==
    ~(Before("watchdogRead", "frameVisible") /\ Seen("published") /\ exit = "2")
NoReadableFrameBeforeCutoff ==
    ~(Before("frameVisible", "watchdogRead") /\ Before("watchdogRead", "writeReturned") /\ exit = "2")
=============================================================================
