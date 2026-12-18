---------------------------- MODULE LayoutOracle ---------------------------
EXTENDS PhysicalLayout, TLC

\* Independent expected outcomes for each pair, not reconstructed
\* from a successful scan. The repo and host filenames are examples.
VARIABLES layout, extra
Layouts == {"peer", "nested", "group", "category", "oldRoot", "missing",
            "asset", "omittedSlot", "wrongCase", "inTests"}
Extras == {"none", "repo", "host", "loose", "unclaimed", "atSlot", "orphan",
           "caseSlot", "data", "ignoredHelper"}
Init == layout \in Layouts /\ extra \in Extras
Next == UNCHANGED <<layout, extra>>
A == <<"scopes", "A">>
B == CASE layout = "peer" -> <<"scopes", "B">>
       [] layout = "category" -> <<"scopes", "libraries", "B">>
       [] layout = "oldRoot" -> <<"B">>
       [] layout = "missing" -> <<"scopes", "Unknown", "scopes", "B">>
       [] layout = "asset" -> <<"repo", "B">>
       [] layout = "omittedSlot" -> Append(A, "B")
       [] layout = "wrongCase" -> <<"Scopes", "B">>
       [] layout = "inTests" -> A \o <<"tests", "B">>
       [] OTHER -> A \o <<"scopes", "B">>

ExtraFile ==
    CASE extra = "repo" -> <<"repo", "tests", "case">>
      [] extra = "host" -> <<"README.md">>
      [] extra = "loose" -> <<"notes.txt">>
      [] extra = "unclaimed" -> A \o <<"scopes", "Other", "data">>
      [] extra = "caseSlot" -> A \o <<"Scopes", "data">>
      [] extra = "data" -> A \o <<"src", "scopes", "data">>
      [] extra = "atSlot" -> <<"scopes", "loose">>
      [] extra = "orphan" -> <<"scopes", "Other", "data">>
      [] OTHER -> <<>>
Known == {<<"README.md">>, <<"repo", "tests", "case">>}
Files == {Append(A, "note"), Append(B, "B.csproj")} \cup ({ExtraFile} \ {<<>>})
Claimed == IF extra = "ignoredHelper"
           THEN {B \o <<"scopes", "Loose", "Helper.csproj">>} ELSE {}
Accepted == Fits({A, B}, PlacementInputs(Files, Claimed), Known)
ExactLayout == Accepted = (layout \in {"peer", "nested", "group"} /\
                           extra \in {"none", "repo", "host", "data"})
Emit == PrintT(<<layout, extra, IF Accepted THEN 1 ELSE 0>>)

TrustMap(roots, r) == TRUE
SkipFiles(rs, p, s) == TRUE
GitOnly(git, projects) == git
LiteralSlot(s) == s = "scopes"
=============================================================================
