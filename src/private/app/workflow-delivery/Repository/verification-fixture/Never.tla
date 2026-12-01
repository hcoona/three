---- MODULE Never ----
VARIABLE x
Init == x = FALSE
Next == UNCHANGED x
Spec == Init /\ [][Next]_x
Eventually == <>x
====
