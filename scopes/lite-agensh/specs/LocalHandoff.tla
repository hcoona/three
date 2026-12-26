-------------------------- MODULE LocalHandoff --------------------------
EXTENDS Naturals, TLC

\* LA-REQ-019. Start after the ownership and recovery checks. One
\* coordinator listener or a root's three stdio endpoints. A full set
\* may still be refused. Model up to one new invocation after bind failure.
CONSTANT Fault
VARIABLES role, capacity, allowed, again, phase, held, admitted, clients,
          fenced, atDecision, answer
inputs == <<role, capacity, allowed, again>>
work == <<clients, fenced, atDecision, answer>>
vars == <<inputs, phase, held, admitted, work>>
Need == IF role = "run" THEN 1 ELSE 3

Init ==
    /\ role \in {"run", "root"} /\ capacity \in 0..Need
    /\ allowed \in BOOLEAN /\ (~allowed => capacity = Need)
    /\ again = FALSE /\ phase = "binding" /\ held = 0 /\ admitted = FALSE
    /\ clients = {} /\ fenced = FALSE /\ atDecision = FALSE /\ answer = "none"

Bind ==
    /\ phase = "binding" /\ held < capacity /\ held' = held + 1
    /\ UNCHANGED <<inputs, phase, admitted, work>>

Ready ==
    /\ phase = "binding" /\ (held = Need \/ (Fault = "ready" /\ role = "run"))
    /\ phase' = "bound" /\ UNCHANGED <<inputs, held, admitted, work>>

Reject ==
    /\ (\/ phase = "binding" /\ held = capacity /\ capacity < Need
        \/ phase = "bound" /\ ~allowed)
    /\ phase' = "closing" /\ UNCHANGED <<inputs, held, admitted, work>>

Admit ==
    /\ allowed
    /\ (\/ phase = "bound"
        \/ phase = "binding" /\ held = capacity
           /\ (\/ Fault = "launch" /\ role = "root" /\ held = 2
               \/ Fault = "epoch" /\ role = "run" /\ held = 0))
    /\ phase' = "active" /\ admitted' = TRUE
    /\ UNCHANGED <<inputs, held, work>>

\* One connected but silent client and one peer operation. Accept is
\* dispatch to a handler, not the OS queue or a collaboration commit.
Accept ==
    /\ role = "run" /\ (phase = "active" \/ (Fault = "serve" /\ phase = "bound"))
    /\ \E c \in {"silent", "peer"} \ clients : clients' = clients \cup {c}
    /\ UNCHANGED <<inputs, phase, held, admitted, fenced, atDecision, answer>>

Fence ==
    /\ phase = "active" /\ role = "run" /\ ~fenced /\ fenced' = TRUE
    /\ UNCHANGED <<inputs, phase, held, admitted, clients, atDecision, answer>>

Decide ==
    /\ "peer" \in clients /\ answer = "none"
    /\ atDecision' = fenced
    /\ answer' = IF ~fenced \/ Fault = "stale" THEN "commit" ELSE "stale"
    /\ UNCHANGED <<inputs, phase, held, admitted, clients, fenced>>

Stop ==
    /\ phase = "active" /\ phase' = "closing" /\ fenced' = TRUE
    /\ UNCHANGED <<inputs, held, admitted, clients, atDecision, answer>>

\* A joined task no longer requires its address. The caller may never
\* receive the reply, even for a committed transaction.
Join ==
    /\ phase = "closing"
    /\ \E c \in clients : clients' = clients \ {c}
    /\ UNCHANGED <<inputs, phase, held, admitted, fenced, atDecision, answer>>

Release ==
    /\ phase = "closing" /\ (clients = {} \/ Fault = "drop")
    /\ phase' = "released"
    /\ held' = IF Fault = "leak" /\ capacity < Need THEN held ELSE 0
    /\ UNCHANGED <<inputs, admitted, work>>

Reopen ==
    /\ phase = "released" /\ capacity < Need /\ ~again
    /\ capacity' = Need /\ again' = TRUE /\ phase' = "binding"
    /\ UNCHANGED <<role, allowed, held, admitted, work>>

Finish ==
    /\ phase = "released" /\ phase' = "done"
    /\ UNCHANGED <<inputs, held, admitted, work>>

Next == Bind \/ Ready \/ Reject \/ Admit \/ Accept \/ Fence \/ Decide
        \/ Stop \/ Join \/ Release \/ Reopen \/ Finish
        \/ (phase = "done" /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)

BoundFirst == phase = "bound" => held = Need
Admitted == admitted => allowed /\ capacity = Need /\ phase # "binding"
                        /\ (phase = "active" => held = Need)
Authorized == clients # {} => admitted
Fenced ==
    \/ answer = "none"
    \/ answer = "stale" /\ atDecision
    \/ answer = "commit" /\ ~atDecision
Drained == phase = "released" => clients = {}
Released == phase = "released" => held = 0
Concludes == <>(phase = "done")
Record ==
    phase # "done" \/
        PrintT(<<role, capacity, allowed, again, admitted, atDecision, answer, fenced>>)
=========================================================================
