--------------------------- MODULE SerialOracle ---------------------------
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS NotificationHistory

\* Restrict the snapshot candidate: no new admission while a call is pending.
\* The driver waits for return; the model only sees entry.
SerialInit == Init /\ policy = "snapshot"
SerialNext == Next /\ (pending # {} => UNCHANGED history)

\* The driver supplies i. At entry the listener reads the argument, not the
\* monitor. Only the named overload also supplies a name.
ExpectedEntry(i) ==
    LET s == history[i]
    IN IF target = "default" THEN <<i, s.value>> ELSE <<i, s.name, s.value>>

Emit ==
    pending = {} =>
        PrintT(<<target, [i \in DOMAIN history |-> Label(history[i])],
                 [k \in DOMAIN calls |-> ExpectedEntry(calls[k])]>>)
=============================================================================
