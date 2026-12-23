---------------------------- MODULE PopupWatch -----------------------------
EXTENDS Naturals, Sequences
\* SM-002. A poll sees a popup identity (1..3), no window (4), or a
\* window with no usable popup (5..7). Output: 0 quiet, 1..3 show, 4 wait.
CONSTANT Fault
VARIABLES history, current, emitted, stopped
vars == <<history, current, emitted, stopped>>

Popups == 1..3
Gap == 4
Init ==
    /\ history = <<>> /\ current = 0
    /\ emitted = <<>> /\ stopped = FALSE

\* 1 and 2 share only the window. 1 and 3 share only the menu.
Suppress(sample) ==
    CASE Fault = "Repeat" -> FALSE
      [] Fault = "WindowOnly" -> current = sample \/ {current, sample} = {1, 2}
      [] Fault = "MenuOnly" -> current = sample \/ {current, sample} = {1, 3}
      [] OTHER -> current = sample

Poll(sample) ==
    /\ Len(history) < 3
    /\ history' = Append(history, sample)
    /\ UNCHANGED stopped
    /\ IF sample \in Popups
       THEN /\ current' = sample
            /\ emitted' = Append(emitted, IF Suppress(sample) THEN 0 ELSE sample)
       ELSE IF sample = Gap
            THEN /\ current' = IF Fault = "ClearGap" THEN 0 ELSE current
                 /\ emitted' = Append(emitted, 0)
            ELSE /\ current' = IF Fault = "KeepOld" THEN current ELSE 0
                 /\ emitted' = Append(emitted, IF current = 0 THEN 0 ELSE 4)

Interrupt ==
    /\ stopped' = (Fault # "IgnoreStop")
    /\ UNCHANGED <<history, current, emitted>>

Next ==
    IF stopped THEN UNCHANGED vars
    ELSE (\E sample \in 1..7 : Poll(sample)) \/ Interrupt
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)
Completion == <>stopped

\* Independently reconstruct the display from the last window observation.
Shown(h) ==
    LET seen == {i \in DOMAIN h : h[i] # Gap}
    IN IF seen = {} THEN 0
       ELSE LET last == CHOOSE i \in seen : \A j \in seen : j <= i
            IN IF h[last] \in Popups THEN h[last] ELSE 0

Expected(i) ==
    LET before == Shown(SubSeq(history, 1, i - 1))
        after == Shown(SubSeq(history, 1, i))
    IN IF before = after THEN 0 ELSE IF after = 0 THEN 4 ELSE after

ExactDisplay ==
    /\ current = Shown(history)
    /\ Len(emitted) = Len(history)
    /\ \A i \in DOMAIN history : emitted[i] = Expected(i)
=============================================================================
