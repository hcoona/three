--------------------------- MODULE RequestOracle ---------------------------
EXTENDS RequestWindow, TLC

RECURSIVE Digits(_)
Digits(seq) == IF Len(seq) = 0 THEN 0
               ELSE 10 * Digits(SubSeq(seq, 1, Len(seq) - 1)) + seq[Len(seq)]
Bit(b) == IF b THEN 1 ELSE 0
Emit == stop = "open" \/ PrintT(<<Digits(answers), Bit(stop = "aborted"),
                                 Bit(1 \in pending), Bit(2 \in pending),
                                 Bit(3 \in pending), Bit(completion)>>)
=============================================================================
