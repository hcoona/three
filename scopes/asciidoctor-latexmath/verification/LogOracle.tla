------------------------------ MODULE LogOracle -----------------------------
EXTENDS ConversionLog, TLC

Good(d) == CASE d = "pair" -> 2 [] d \in {"single","mixed"} -> 1 [] OTHER -> 0
Expected(i) ==
    LET d == docs[i]
        count == Good(d)
        rendered == IF count > 0 /\ (i = 1 \/ Good(docs[1]) = 0) THEN 1 ELSE 0
        summary == IF d # "empty" /\ (i = 1 \/ docs[1] = "empty") THEN 1 ELSE 0
    IN  <<rendered, count-rendered, Bit(d \in {"failure","mixed"}), summary, count, Bit(count > 0)>>
Exact == \A i \in DOMAIN results : results[i] = Expected(i)
Returns == <>Done
Emit == IF Done THEN PrintT(<<docs[1],docs[2],results>>) ELSE TRUE

Carry(n) == n
Again(known) == TRUE
Failed(ok) == TRUE
=============================================================================
