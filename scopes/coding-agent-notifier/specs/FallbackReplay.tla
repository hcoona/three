------------------------- MODULE FallbackReplay -------------------------
EXTENDS SessionLifecycle
CONSTANT WaitForSummary

\* FR-009: two interactive turns. The first idle has a current summary.
\* No root content arrives before or after the second eligible idle.
Drive ==
    CASE s.turn = 1 /\ s.open /\ s.summary = Summary!Empty ->
           Internal([s EXCEPT !.summary = Summary!Summary(1, 1, TRUE)])
      [] s.turn = 1 /\ s.open /\ s.summary # Summary!Empty -> Stop(TRUE)
      [] s.turn = 1 /\ ~s.open -> Internal(Begin(2, "interactive"))
      [] s.turn = 2 /\ s.open /\ ~WaitForSummary -> Stop(TRUE)
      [] OTHER -> UNCHANGED Vars

Replay == Init /\ s.mode = "interactive" /\ [][Drive]_Vars /\ WF_Vars(Drive)
MissingCompletes == <>(s.turn = 2 /\ s.result = "fallback"
                       /\ decisions = <<TRUE, TRUE>>)
=========================================================================
