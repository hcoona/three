------------------------ MODULE CheckOriginalInputs -------------------------
EXTENDS OriginalInputs

VARIABLES example, condition, pair, reviewed, confirmed

\* A human selected the first addition and kept the second in the file.
Actions == {"read", "propose", "commit", "rewrite", "mixed", "stageAll", "restore", "unknown"}
Effect(a) ==
    LET selection == IF a \in {"commit", "stageAll"} THEN {<<"note", "first">>} ELSE {}
        changed == CASE a = "propose" -> {"derived"}
                     [] a = "rewrite" -> {"note"}
                     [] a = "mixed" -> {"derived", "chat"}
                     [] OTHER -> {}
        temporary == IF a = "restore" THEN {"note"} ELSE {}
    IN [known |-> a # "unknown", protected |-> {"note", "chat"}, moves |-> {},
        writes |-> changed \cup temporary, changed |-> changed,
        selected |-> selection,
        submitted |-> IF a = "stageAll" THEN {<<"note", "both">>} ELSE selection]

AgentBoundary ==
    example \in Actions =>
        (CanAct(Effect(example)) <=> example \in {"read", "propose", "commit"})

\* Tokens stand for exact stored content. A change in the nested export
\* can be a correction or an attribution error, depending on the evidence.
Old == [note |-> <<"must", "retain">>, chat |-> <<"user", "question">>]
Cases == {"same", "new", "append", "heading", "edit", "shorten", "both", "move", "delete"}
Candidate(c) ==
    CASE c = "same" -> Old
      [] c = "new" -> [note |-> Old.note, chat |-> Old.chat, extra |-> <<"source">>]
      [] c = "append" -> [Old EXCEPT !.note = Append(@, "decision")]
      [] c = "heading" -> [Old EXCEPT !.note = <<"title">> \o @ \o <<"decision">>]
      [] c = "edit" -> [Old EXCEPT !.chat = <<"speaker", "question">>]
      [] c = "shorten" -> [Old EXCEPT !.note = <<"retain">>]
      [] c = "both" -> [Old EXCEPT !.note = Append(@, "decision"),
                                    !.chat = <<"speaker", "question">>]
      [] c = "move" -> [note |-> Old.note, extra |-> Old.chat]
      [] c = "delete" -> [note |-> Old.note]

ExactChanges ==
    example \in Cases =>
        Changes(Old, Candidate(example)) =
            [added |-> IF example \in {"new", "move"} THEN {"extra"} ELSE {},
             appended |-> IF example \in {"append", "both"} THEN {"note"} ELSE {},
             edited |-> CASE example \in {"edit", "both"} -> {"chat"}
                          [] example \in {"heading", "shorten"} -> {"note"}
                          [] OTHER -> {},
             lost |-> IF example \in {"delete", "move"} THEN {"chat"} ELSE {}]

Paths == {"note", "chat", "extra"}
Conditions == {"clear", "concern", "unsupported", "partial", "self",
               "untrusted", "incomplete", "partialDecision", "untrustedDecision"}
Comparison ==
    [old |-> Old, new |-> Candidate(example), complete |-> condition # "incomplete",
     references |-> TRUE,
     supported |-> IF condition = "unsupported" \/ example = "shorten" THEN {} ELSE Paths]
Review ==
    [pair |-> reviewed, independent |-> condition # "self",
     trusted |-> condition # "untrusted",
     paths |-> IF condition = "partial" THEN {"note"} ELSE Paths,
     concerns |-> IF condition \in {"concern", "partialDecision"} THEN Paths ELSE {}]
Decision ==
    [pair |-> confirmed, trusted |-> condition # "untrustedDecision",
     paths |-> IF condition = "partialDecision" THEN {"chat"} ELSE Paths]

\* Predict the outcome directly from the example and its observations.
Expected ==
    IF condition = "incomplete" THEN FALSE
    ELSE IF example = "same" THEN TRUE
    ELSE /\ example \in {"new", "append", "heading", "edit", "both"}
         /\ reviewed = pair
         /\ CASE condition = "clear" -> example \in {"new", "append"} \/ confirmed = pair
              [] condition = "concern" -> confirmed = pair
              [] condition = "partial" -> example = "append" \/
                                           (example = "heading" /\ confirmed = pair)
              [] condition = "partialDecision" -> example = "edit" /\ confirmed = pair
              [] condition = "untrustedDecision" -> example \in {"new", "append"}
              [] OTHER -> FALSE

ReviewOutcome ==
    example \in Cases =>
        (Satisfied(pair, Comparison, Review, Decision) <=> Expected)

\* Hold the protected delta fixed across two bases and two candidate IDs.
\* Refresh each kind of evidence separately. Older results can remain
\* visible after either revision changes.
Pairs == [base : {"B1", "B2"}, candidate : {"C1", "C2"}, moves : {{}}]
None == [base |-> "", candidate |-> "", moves |-> {}]
Init ==
    /\ example = "read" /\ condition = "clear"
    /\ pair = [base |-> "B1", candidate |-> "C1", moves |-> {}]
    /\ reviewed = None /\ confirmed = None

Next ==
    \/ /\ example \in Actions
       /\ UNCHANGED <<pair, reviewed, confirmed>>
       /\ \/ /\ example' \in Actions /\ UNCHANGED condition
          \/ /\ example' \in Cases /\ condition' \in Conditions
    \/ /\ example \in Cases
       /\ UNCHANGED <<example, condition>>
       /\ \/ /\ pair' \in Pairs /\ UNCHANGED <<reviewed, confirmed>>
          \/ /\ reviewed' = pair /\ UNCHANGED <<pair, confirmed>>
          \/ /\ confirmed' = pair /\ UNCHANGED <<pair, reviewed>>

\* Each override drops one protection.
AllowWrites(a) == a.known /\ a.submitted = a.selected
CheckFinalOnly(a) ==
    a.known /\ a.changed \cap a.protected = {} /\ a.submitted = a.selected
StageAll(a) == a.known /\ a.writes \cap a.protected = {}
TrustLength(old, new) == Len(new) > Len(old)
SkipEdits(d, concerns) == concerns
IgnoreConcerns(d, concerns) == d.edited
OnlyCandidate(p, e) ==
    IF e.trusted /\ p.candidate = e.pair.candidate THEN e.paths ELSE {}
OnlyBase(p, e) ==
    IF e.trusted /\ p.base = e.pair.base THEN e.paths ELSE {}
TrustClaim(p, e) == IF p = e.pair THEN e.paths ELSE {}
=============================================================================
