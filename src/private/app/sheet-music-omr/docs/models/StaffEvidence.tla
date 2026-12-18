--------------------------- MODULE StaffEvidence ---------------------------
EXTENDS Naturals, Sequences, FiniteSets

\* One voice in 2/4, lengths in eighths. A join i links attacks i and i+1.
\* A repeated staff step is not a repeated address. These are invented bars.
Lengths == {<<1,1,1,1>>, <<2,1,1>>, <<1,2,1>>, <<1,1,2>>}
Sites(d) == {i \in 1..(Len(d)-1) : d[i] = 1 /\ d[i+1] = 1}
Phrases(d) == {[step |-> [i \in DOMAIN d |-> IF i = 2 THEN h ELSE i-1],
                ticks |-> d, joins |-> edges] :
               h \in {1,2}, edges \in SUBSET Sites(d)}
Bars == UNION {Phrases(d) : d \in Lengths}

\* Forward spelling and an inverse that reads BOTH ends of each edge.
Flag(b,i) ==
    CASE i-1 \in b.joins -> IF i \in b.joins THEN "continue" ELSE "end"
      [] OTHER -> IF i \in b.joins THEN "start" ELSE "none"
Spelling(b) == [i \in DOMAIN b.ticks |->
    [row |-> b.step[i], value |-> b.ticks[i], flag |-> Flag(b,i)]]
Rebuild(x) ==
    [step |-> [i \in DOMAIN x |-> x[i].row],
     ticks |-> [i \in DOMAIN x |-> x[i].value],
     joins |-> {i \in 1..(Len(x)-1) :
         x[i].flag \in {"start","continue"} /\ x[i+1].flag \in {"continue","end"}}]

\* Observation abstracts away every other clue to an unverified join.
\* Attacks, positions and lengths are known; checked gaps include negatives.
Cue(b,covered) ==
    [step |-> b.step, ticks |-> b.ticks,
     decisions |-> [i \in covered |-> i \in b.joins]]
Choices(c) == {b \in Bars : Cue(b,DOMAIN c.decisions) = c}
LocalCheck(c,x) ==
    LET b == Rebuild(x)
    IN IF b.step # c.step \/ b.ticks # c.ticks \/
          (\E i \in DOMAIN c.decisions : c.decisions[i] # (i \in b.joins))
       THEN "conflict"
       ELSE IF Sites(b.ticks) = DOMAIN c.decisions THEN "verified" ELSE "unknown"

VARIABLES printed, proposed, checked
vars == <<printed, proposed, checked>>
Init == /\ printed \in Bars /\ proposed \in Bars
        /\ checked \in SUBSET Sites(printed.ticks)
Spec == Init /\ [][UNCHANGED vars]_vars
cue == Cue(printed,checked)
possible == Choices(cue)
result == LocalCheck(cue,Spelling(proposed))

Reversible == Rebuild(Spelling(proposed)) = proposed
Coverage ==
    /\ printed \in possible
    /\ Cardinality(possible) = 2^Cardinality(Sites(printed.ticks) \ checked)
    /\ result = IF proposed \notin possible THEN "conflict"
                ELSE IF Cardinality(possible) = 1 THEN "verified" ELSE "unknown"
    /\ (result = "verified" => proposed = printed)

\* Deliberately false controls: equal counts do not imply the same endpoints;
\* a blank observation is not a verified break; three options can be too few.
CountsSuffice ==
    (printed.step = proposed.step /\ printed.ticks = proposed.ticks /\
     Cardinality(printed.joins) = Cardinality(proposed.joins)) => printed = proposed
SilenceIsABreak ==
    \A i \in Sites(printed.ticks) \ checked : i \notin printed.joins
ThreeCoverAll == Cardinality(possible) <= 3
=============================================================================
