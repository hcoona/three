-------------------- MODULE SummaryHandoff --------------------
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS Naturals

\* Distinct turns have distinct assignments. Zero denotes another
\* assignment or a missing payload, never the current turn.
Summary(turn, nonce, valid) == [turn |-> turn, nonce |-> nonce, valid |-> valid]
Empty == Summary(0, 0, FALSE)
Possible(t) ==
    {Empty, Summary(t, t, TRUE), Summary(t, 0, TRUE), Summary(t, t, FALSE)}
    \cup IF t = 2 THEN {Summary(1, 1, TRUE)} ELSE {}

\* The caller supplies the workspace/session partition and the decision
\* whether a handoff can still satisfy this stop.
Resolve(t, summary, pending, checkNonce) ==
    IF pending THEN "wait"
    ELSE IF summary.turn = t /\ (summary.nonce = t \/ ~checkNonce) /\ summary.valid
         THEN "summary"
         ELSE "fallback"
=============================================================================
