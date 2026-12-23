--------------------------- MODULE VoiceWindows ---------------------------
EXTENDS Naturals, FiniteSets

\* Each bar either has a down-stem half note on line 2 or lacks that line.
\* Without that line the low head can be absent, in a chord, or sequential.
\* Same background per panel. No rest, tie, pitch or image inference.
VARIABLES width, left, right, hidden
vars == <<width, left, right, hidden>>
Bars == 1..width
Paths == SUBSET Bars
Init == /\ width \in 1..4
        /\ left \in Paths
        /\ right \in {p \in Paths : Cardinality(p) = Cardinality(left)}
        /\ hidden \in Bars
Spec == Init /\ [][UNCHANGED vars]_vars

\* Two versions with the same number of bars containing a second line.
\* Intersection and union specify which bars occur twice, once or never.
SizeClass == {p \in Paths : Cardinality(p) = Cardinality(left)}
Matches == {pair \in SizeClass \X SizeClass :
    /\ pair[1] \intersect pair[2] = left \intersect right
    /\ pair[1] \union pair[2] = left \union right}
Changes(p) == Cardinality({i \in 1..(width-1) : (i \in p) # (i+1 \in p)})
Choices == {{pair[1],pair[2]} : pair \in Matches}
Flexible == width = 4 /\ Cardinality(left) = 2 /\ left \intersect right = {}
MatchedPairs ==
    /\ {left,right} \in Choices
    /\ Cardinality(Choices) = IF Flexible THEN 3 ELSE 1
    /\ Flexible => {Changes(pair[1]) : pair \in Matches} = {1,2,3}

\* Knowing all other sites cannot resolve a hidden site on the full panel.
\* But fixing the number of two-voice bars gives its answer away.
Possible(pool) == {p \in pool : p \ {hidden} = left \ {hidden}}
SingleEdits ==
    /\ Possible(Paths) = {left \ {hidden}, left \union {hidden}}
    /\ Possible(SizeClass) = {left}

\* With a half note on line 1, a single moving head plus an independent
\* lower head has the same two pitches and durations as a shared-stem dyad.
\* Count heads on this staff at each opening, not stems or lines.
Heads(p,shared) == [i \in Bars |-> IF shared \/ i \in p THEN 2 ELSE 1]
CountShortcut ==
    /\ {p \in Paths : Heads(p,FALSE) = Heads(left,FALSE)} = {left}
    /\ {p \in Paths : Heads(p,TRUE) = Heads(left,TRUE)} = Paths

\* Two opposing stems per bar. Units are quarters. A second line is
\* simultaneous; successive notes instead divide the bar between them.
Opposed(p) == [i \in Bars |->
    [up |-> <<0, IF i \in p THEN 2 ELSE 1>>,
     down |-> <<IF i \in p THEN 0 ELSE 1, 2>>]]
Overlap(x) == {i \in Bars : x[i].down[1] < x[i].up[2]}
Stems(p) == [i \in Bars |-> DOMAIN Opposed(p)[i]]
Timing == /\ Stems(left) = Stems(right)
          /\ Overlap(Opposed(left)) = left

\* Deliberately false controls for the distinct questions.
DirectionsSuffice == Stems(left) = Stems(right) => left = right
NoOtherPair == Choices = {{left,right}}
SameEndsSuffice ==
    (left \intersect {1,width} = right \intersect {1,width}) => left = right
=============================================================================
