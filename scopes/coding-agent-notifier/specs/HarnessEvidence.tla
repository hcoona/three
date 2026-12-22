-------------------------- MODULE HarnessEvidence --------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS Naturals, Sequences

CONSTANT Profile
VARIABLES left, right, leftDecisions, rightDecisions
ASSUME Profile \in {"complete", "unscoped", "noRequestId", "noTurnId",
                   "noOrigin", "stopOnly", "perChannel"}

\* Two conversations may independently reuse an identifier. The two
\* channels can also describe the very same underlying request.
Fact(scope, kind, id, root, finished, channel) ==
    [scope |-> scope, kind |-> kind, id |-> id, root |-> root,
     finished |-> finished, channel |-> channel]
Questions ==
    {Fact(s, "question", id, r, FALSE, c) :
        s \in 1..2, id \in 1..2, r \in BOOLEAN, c \in {"hook", "extension"}}
Stops ==
    {Fact(s, "completion", id, r, done, "hook") :
        s \in 1..2, id \in 1..2, r \in BOOLEAN, done \in BOOLEAN}
Facts == Questions \cup Stops

\* Erasing a field models loss of information. This never infers the
\* presence or absence of a field in a particular runtime.
HideIdentity(f) ==
    \/ f.kind = "question" /\ Profile = "noRequestId"
    \/ f.kind = "completion" /\ Profile = "noTurnId"

Observe(f) ==
    [scope |-> IF Profile = "unscoped" THEN 0 ELSE f.scope,
     kind |-> f.kind,
     id |-> IF HideIdentity(f) THEN 0 ELSE f.id,
     root |-> IF Profile = "noOrigin" THEN TRUE ELSE f.root,
     finished |-> IF Profile = "stopOnly" THEN TRUE ELSE f.finished,
     channel |-> IF Profile = "complete" THEN "hidden" ELSE f.channel]

Pair == INSTANCE ObservationPair WITH Depth <- 2
Spec == Pair!Spec
SameView == Pair!SameView
Sufficient == Pair!Sufficient

\* A candidate observer derives keys from visible inputs alone. Compare
\* every decision to the abstract history, including the negative ones.
VisibleKey(v) ==
    IF Profile = "perChannel" THEN <<v.scope, v.kind, v.id, v.channel>>
    ELSE <<v.scope, v.kind, v.id>>
Actionable(v) == v.root = TRUE /\ (v.kind = "question" \/ v.finished = TRUE)
Decision(h, i) ==
    LET current == Observe(h[i])
    IN  /\ Actionable(current)
        /\ ~\E j \in 1..(i-1) :
            LET prior == Observe(h[j])
            IN Actionable(prior) /\ VisibleKey(prior) = VisibleKey(current)

Projected == INSTANCE NotificationIntent
    WITH history <- left, decisions <- [i \in DOMAIN left |-> Decision(left, i)]
RefinesIntent == Projected!Spec

\* A witness rules out vacuity. A second source can repeat an already
\* accepted question even if it labels it with a different channel.
NoCrossChannelReplay ==
    ~(Len(left) = 2 /\ left[1].channel # left[2].channel
      /\ leftDecisions = <<TRUE, FALSE>>
      /\ [left[1] EXCEPT !.channel = left[2].channel] = left[2])
=============================================================================
