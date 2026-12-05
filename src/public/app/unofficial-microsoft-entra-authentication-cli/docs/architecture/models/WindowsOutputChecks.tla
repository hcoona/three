------------------------- MODULE WindowsOutputChecks --------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS WindowsOutputHandoff

ConfirmationIsTimely ==
    Seen("confirmed") => Before("reported", "confirmed") /\ ~Before("cutoff", "confirmed")
ExitMatchesConfirmation ==
    exit # "running" => IF Seen("confirmed") THEN exit = TypedExit ELSE exit = "2"
FailedWriteCannotDeliver ==
    Seen("writeFailed") => ~Seen("writeReturned") /\ ~Seen("reported") /\ ~Seen("confirmed")
ControllerRank == IF exit # "running" THEN 0 ELSE IF Decided THEN 1 ELSE IF sample # "idle" THEN 2 ELSE 3
CutoffEnablesController == Seen("cutoff") /\ exit = "running" => ENABLED ControllerStep
BoundedControllerWork ==
    [][(Seen("cutoff") /\ exit = "running" /\ ControllerStep) => ControllerRank' < ControllerRank]_Vars
SingleDecision == ~(Seen("confirmed") /\ Seen("refused"))

\* Controls exercise the ordering and stability promised by the public contract.
ConfirmLate ==
    /\ exit = "running" /\ ~Decided /\ sample = "full" /\ Seen("cutoff")
    /\ Record("confirmed") /\ sample' = "idle" /\ UNCHANGED <<outcome, exit>>
LateConfirmationNext == Next \/ ConfirmLate
LoseConfirmationNext == Next \/ (exit = "running" /\ Seen("confirmed") /\ Seen("cutoff") /\ Finish("2"))

NoTimelySuccess == ~(outcome = "success" /\ Before("confirmed", "cutoff") /\ exit = "0")
NoTimelyFailure == ~(outcome = "denied" /\ ~Seen("cutoff") /\ exit = "1")
NoEarlyReportLoses == ~(Before("reported", "cutoff") /\ Seen("refused") /\ exit = "2")
NoLateReportLoses == ~(Before("cutoff", "reported") /\ Seen("refused") /\ exit = "2")
NoSampleStraddlesCutoff ==
    [][(sample = "full" /\ ~Seen("cutoff") /\ ~Decided) => ~Seen("cutoff")']_Vars
NoFullFailedTransportExit ==
    ~(Before("frameVisible", "writeFailed") /\ ~Seen("cutoff") /\ exit = "2")

\* Counterfactual: infer a successful writer return from complete bytes despite API failure.
PromoteFailedWriteNext ==
    Next \/ (exit = "running" /\ Seen("frameVisible") /\ Seen("writeFailed")
             /\ Record("writeReturned") /\ UNCHANGED <<outcome, sample, exit>>)

NoEmptyTransportExit == ~(Seen("writeFailed") /\ ~Seen("frameVisible") /\ ~Seen("partialFrame") /\ ~Seen("cutoff") /\ exit = "2")
NoPartialTransportExit == ~(Seen("writeFailed") /\ ~Seen("frameVisible") /\ Seen("partialFrame") /\ ~Seen("cutoff") /\ exit = "2")
=============================================================================
