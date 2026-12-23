--------------------------- MODULE ToolRecovery ---------------------------
EXTENDS RenderDecisions

\* One seed PDF, three new documents and a stable explicit output path.
\* Only the first command is faulty. On the last request the tool has
\* disappeared again and the destination was replaced between documents.
VARIABLES scenario, fault, policy, entries, matches, history
vars == <<scenario, fault, policy, entries, matches, history>>

Base == CacheKey(CommandCache, ExamplePdfRequest)
Override == CacheKey(CommandCache, ExampleCommandOverride)
Keys == {Base, Override}
Initial == {"warm", "absent", "stale", "cold", "orphan", "damaged",
            "malformed", "changed", "bypass"}
InitialEntry(s) ==
    IF s \in {"cold", "orphan", "damaged", "malformed"} THEN s ELSE "valid"

Init ==
    /\ scenario \in Initial
    /\ fault \in {"missing", "exit"}
    /\ policy \in {"abort", "log"}
    /\ entries = [k \in Keys |-> IF k = Base THEN InitialEntry(scenario) ELSE "cold"]
    /\ matches = (scenario = "warm")
    /\ history = <<>>

Reusable(entry) == entry = "valid"
Partition(s) == IF s = "changed" THEN Override ELSE Base
PresentError(reason) == reason
Keep(hit, same) == hit /\ same
Publish(cached, success) == cached /\ success

Request ==
    LET step == Len(history) + 1
        tool == CASE step = 1 -> fault [] step = 2 -> "ok" [] OTHER -> "missing"
        key == Partition(scenario)
        enabled == CacheEnabled(scenario = "bypass" /\ step < 3, "on", "on")
        hit == enabled /\ Reusable(entries[key])
        ok == hit \/ tool = "ok"
        replace == ok /\ ~Keep(hit, matches /\ step < 3)
        store == ~hit /\ Publish(enabled, ok)
        result == CASE hit -> "hit"
                    [] ok -> "render"
                    [] OTHER -> policy
        cause == IF ok THEN "-" ELSE PresentError(tool)
        bit(b) == IF b THEN 1 ELSE 0
    IN  /\ step <= 3
        /\ entries' = IF store THEN [entries EXCEPT ![key] = "valid"] ELSE entries
        /\ matches' = IF replace THEN TRUE ELSE matches /\ step < 3
        /\ history' = Append(history, <<result, cause, bit(~hit), bit(replace), bit(store)>>)
        /\ UNCHANGED <<scenario, fault, policy>>

Done == Len(history) = 3
Next == Request \/ (Done /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)
=============================================================================
