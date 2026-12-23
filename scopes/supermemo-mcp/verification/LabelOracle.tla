---------------------------- MODULE LabelOracle ----------------------------
EXTENDS LabelRead, TLC
Emit == IF phase = "done" THEN PrintT(<<probe, reply, result>> \o calls) ELSE TRUE
=============================================================================
