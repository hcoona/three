------------------------- MODULE WindowsOutputChecks --------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS WindowsOutputHandoff

\* The source passes these even though it fails the stronger public refinement.
TypedExitHasFrame == exit \in {"0", "1"} => Seen("frameVisible") /\ exit = TypedExit
PublicationBeforeSampleWins == exit # "running" /\ Before("published", "watchdogRead") => exit = TypedExit
SampleBeforePublication == exit # "running" /\ Before("watchdogRead", "published") => exit = "2"

NormalExitMatches ==
    exit # "running" /\ ~Seen("cutoff") =>
        IF Seen("writeFailed") THEN exit = "2"
        ELSE Seen("writeReturned") /\ Seen("published") /\ exit = TypedExit
FailedWriteCannotDeliver ==
    Seen("writeFailed") => ~Seen("writeReturned") /\ ~Seen("published")
NoFullFailedTransportExit ==
    ~(Before("frameVisible", "writeFailed") /\ ~Seen("cutoff") /\ exit = "2")

\* Counterfactual: infer a successful writer return from complete bytes despite API failure.
PromoteFailedWriteNext ==
    Next \/ (exit = "running" /\ Seen("frameVisible") /\ Seen("writeFailed")
             /\ Record("writeReturned"))

NoEmptyTransportExit ==
    ~(Seen("writeFailed") /\ ~Seen("frameVisible") /\ ~Seen("partialFrame") /\ ~Seen("cutoff") /\ exit = "2")
NoPartialTransportExit ==
    ~(Seen("writeFailed") /\ ~Seen("frameVisible") /\ Seen("partialFrame") /\ ~Seen("cutoff") /\ exit = "2")

\* Restrict the first refinement probe to the worker observing a complete write in time.
ObservationBeforeExpiry == (~Seen("cutoff") /\ Seen("cutoff")') => Seen("writeReturned")
\* For the opposite ordering, even ExceededBound has returned before the writer observes completion.
DetectionBeforeObservation == (~Seen("writeReturned") /\ Seen("writeReturned")') => Seen("boundDetected")
ExpiredBeforeObservationYieldsTransport ==
    exit # "running" /\ Before("cutoff", "writeReturned") => exit = "2"

LaterPublicationRepairsSample ==
    ~(Before("writeReturned", "cutoff") /\ Before("watchdogRead", "published") /\ exit = "2")

\* An allowed transport failure can have complete bytes when observation came too late.
NoReadableFrameAfterCutoff ==
    ~(Before("watchdogRead", "frameVisible") /\ Seen("published") /\ exit = "2")
NoReadableFrameBeforeCutoff ==
    ~(Before("frameVisible", "cutoff") /\ Before("watchdogRead", "writeReturned") /\ exit = "2")
=============================================================================
