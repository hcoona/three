using System.Text.Json;

namespace Eng;

internal sealed record CheckFindings(string[] Failures, string[] Gaps);
internal sealed record AttemptDecision(AssessmentRequest Request, string Invocation, string OrderHash, string EvidenceHash,
    bool ScopeKnown, bool Passed, Dictionary<string, CheckFindings> Checks, string[] Failures, string[] Gaps);

internal sealed partial class Assessment(AssessmentOrder order, JsonElement evidence)
{
    private sealed class Findings
    {
        public HashSet<string> Failures { get; } = [];
        public HashSet<string> Gaps { get; } = [];
        public CheckFindings Freeze() => new([.. Failures.Order(StringComparer.Ordinal)], [.. Gaps.Order(StringComparer.Ordinal)]);
    }

    private readonly Dictionary<string, Findings> checks = [];
    private readonly JsonElement inputs = evidence.Field("inputs");
    private readonly JsonElement expansion = evidence.Field("expansion");
    private readonly JsonElement exits = evidence.Field("exits");
    private readonly JsonElement selected = evidence.Field("selected");
    private readonly JsonElement outcomes = evidence.Field("outcomes");
    private readonly AttemptPlan plan = AttemptPlan.Reconcile(order, evidence);
    private bool known = true;

    private Findings Check(string name)
    {
        if (!checks.TryGetValue(name, out var result))
        {
            checks.Add(name, result = new());
        }
        return result;
    }

    private void Unknown(string issue)
    {
        known = false;
        Check("scope").Gaps.Add(issue);
    }

    internal AttemptDecision Decide(string orderHash, string evidenceHash)
    {
        Check("scope").Gaps.UnionWith(plan.Gaps);
        Collect();
        Integrity();
        Processes();
        Cases();
        Adapters();
        Bindings();

        var all = new Findings();
        foreach (var check in checks.Values)
        {
            all.Failures.UnionWith(check.Failures);
            all.Gaps.UnionWith(check.Gaps);
        }
        var summary = all.Freeze();
        var scopeKnown = plan.Known && known;
        return new(order.Request, order.Invocation, orderHash, evidenceHash, scopeKnown,
            scopeKnown && all.Failures.Count == 0 && all.Gaps.Count == 0,
            checks.ToDictionary(p => p.Key, p => p.Value.Freeze()), summary.Failures, summary.Gaps);
    }

    private void Collect()
    {
        var upstream = evidence.Field("findings");
        var failed = upstream.Field("failures");
        var gaps = upstream.Field("gaps");
        var result = Check("collection");
        if (!failed.UniqueNames() || !gaps.UniqueNames() || upstream.Keys().Count != 2)
        {
            result.Gaps.Add("collection findings");
        }
        result.Failures.UnionWith(failed.Names().Where(n => n.Length > 0));
        result.Gaps.UnionWith(gaps.Names().Where(n => n.Length > 0));
    }

    private void Integrity()
    {
        var lost = Check("integrity").Gaps;
        string[] sections = ["plan", "impact", "trace", "decisionDeclarations", "basisLinks", "requirements",
            "pytestExecutions", "subtests", "dotnetSetup", "dotnetExecutions", "nativeLocations",
            "nodeSetup", "nodeExecutions", "nodeDiagnostics", "nodeTitles", "rubyExecutions", "findings"];
        string[] mandatory = ["request", "tools", "inputs", "selected", "outcomes", "exits", "expansion",
            "requirements", "findings", "subtests", "trace", "basisLinks", "decisionDeclarations", "plan", "impact"];
        foreach (var key in mandatory.Except(evidence.Keys()))
        {
            lost.Add("missing " + key);
        }
        if (evidence.Keys().Except(sections).Except(mandatory).Except(["conflictingExits"]).Any()
            || order.Sections.Keys.Except(sections).Any())
        {
            lost.Add("unexpected assessment field");
        }
        foreach (var key in sections.Where(k => evidence.Keys().Contains(k) || order.Sections.ContainsKey(k)))
        {
            if (!evidence.Field(key).Sealed(order.Sections.GetValueOrDefault(key)))
            {
                lost.Add("changed " + key);
                if (key is "impact" or "plan" or "trace")
                {
                    known = false;
                }
            }
        }
        void Table(string name, Dictionary<string, string> seals)
        {
            var rows = evidence.Field(name);
            if (!rows.IsObject())
            {
                lost.Add(name);
            }
            foreach (var key in seals.Keys.Union(rows.Keys()))
            {
                if (!rows.Field(key).Sealed(seals.GetValueOrDefault(key)))
                {
                    lost.Add($"changed {name} {key}");
                    if (name is "selected" or "expansion" or "tools")
                    {
                        known = false;
                    }
                }
            }
        }
        Table("selected", order.Selections);
        Table("outcomes", order.Outcomes);
        Table("subtests", order.Subtests);
        Table("tools", order.Tools);
        Table("inputs", order.Inputs);
        Table("expansion", order.Expansion);
        if (!expansion.Keys().SetEquals(["commits", "python", "frameworks", "builds", "members", "commands", "nodeVersions"])
            || !expansion.Field("python").IsObject() || !expansion.Field("frameworks").IsObject()
            || !expansion.Field("builds").IsObject() || !expansion.Field("members").IsObject()
            || !expansion.Field("commands").IsObject())
        {
            Unknown("expansion");
        }
        string[] inventory = ["python", "uv", "dotnet", "dotnet --version", "dotnet --list-runtimes",
            "hk", "pkl", "java", "github:tlaplus/tlaplus", "shfmt", "apm"];
        if (inventory.Any(t => string.IsNullOrWhiteSpace(evidence.Field("tools").Field(t).Text())))
        {
            Unknown("tool inventory");
        }
        foreach (var name in new[] { "criteria", "automation", "deleted" })
        {
            if (!inputs.Field(name).UniqueNames())
            {
                lost.Add("review " + name);
            }
        }
    }

    private void Processes()
    {
        var conflicts = evidence.Field("conflictingExits");
        if (!exits.IsObject() || (conflicts.ValueKind != JsonValueKind.Undefined && !conflicts.IsObject()))
        {
            Check("integrity").Gaps.Add("process records");
        }
        foreach (var name in plan.Processes.Union(exits.Keys()).Union(order.Codes.Keys).Union(conflicts.Keys()))
        {
            var check = Check(name);
            var code = exits.Field(name).Number();
            var recorded = order.Codes.GetValueOrDefault(name) ?? [];
            var other = conflicts.Field(name);
            var codes = other.Items().Select(i => i.Number()).ToArray();
            if (code == null || recorded.Length == 0 || recorded[0] != code)
            {
                check.Gaps.Add(name + " exit");
            }
            if (recorded.Length > 1 || other.ValueKind != JsonValueKind.Undefined)
            {
                check.Gaps.Add(name + " conflicting exits");
            }
            // A later zero cannot cancel an earlier nonzero, even for extra work.
            foreach (var value in codes.Append(code).Concat(recorded.Cast<int?>()))
            {
                if (value is not null and not 0)
                {
                    check.Failures.Add(name);
                }
                if (value is null or < 0)
                {
                    check.Gaps.Add(name);
                }
            }
        }
    }

    private void Cases()
    {
        var children = evidence.Field("subtests");
        if (!children.IsObject())
        {
            Check("integrity").Gaps.Add("subtests");
        }
        foreach (var suite in plan.Suites.Union(selected.Keys()).Union(outcomes.Keys()).Union(children.Keys()))
        {
            var check = Check(suite);
            var wanted = selected.Field(suite).Names().ToHashSet();
            var results = outcomes.Field(suite).Fields().ToDictionary(p => p.Key, p => p.Value);
            var subtests = children.Field(suite);
            if (!plan.Suites.Contains(suite) || !outcomes.Field(suite).IsObject()
                || (subtests.ValueKind != JsonValueKind.Undefined && !subtests.IsObject()))
            {
                check.Gaps.Add(suite + " cases");
            }
            foreach (var item in wanted.Union(results.Keys).Union(subtests.Keys()))
            {
                var label = suite + " " + item;
                var states = results.GetValueOrDefault(item).Names().ToHashSet();
                if (states.Contains("failed"))
                {
                    check.Failures.Add(label);
                }
                if (!wanted.Contains(item) || !(states.SetEquals(["passed"]) || states.SetEquals(["failed"])))
                {
                    check.Gaps.Add(label);
                }
                var siblings = subtests.Field(item);
                if (siblings.ValueKind != JsonValueKind.Undefined && !siblings.Keys().Any())
                {
                    check.Gaps.Add(label);
                }
                foreach (var (state, count) in siblings.Fields())
                {
                    if (state == "failed" && count.Number() > 0)
                    {
                        check.Failures.Add(label);
                    }
                    if (count.Number() is null or <= 0 || state is not ("passed" or "failed"))
                    {
                        check.Gaps.Add(label);
                    }
                }
            }
        }
    }
}
