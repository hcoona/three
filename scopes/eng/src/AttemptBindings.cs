using System.Text.Json;

namespace Eng;

internal sealed partial class Assessment
{
    private static (string, string) Identity(JsonElement row) => (row.Field("owner").Text(), row.Field("id").Text());

    private void Bindings()
    {
        var trace = evidence.Field("trace");
        var gaps = Check("bindings").Gaps;
        if (!trace.Field("requirements").Items().Any() || !trace.Field("guides").Items().Any()
            || !trace.Field("observations").IsObject() || trace.Field("decisions").ValueKind != JsonValueKind.Array)
        {
            Unknown("trace");
        }
        var decisions = new Dictionary<(string, string), JsonElement>();
        foreach (var row in trace.Field("decisions").Items())
        {
            var link = row.Field("declaration");
            if (!decisions.TryAdd(Identity(link), link))
            {
                gaps.Add("duplicate decision");
            }
        }
        foreach (var entry in evidence.Field("decisionDeclarations").Items())
        {
            if (!decisions.Remove(Identity(entry), out var expected) || !JsonElement.DeepEquals(entry, expected))
            {
                gaps.Add("unexpected decision");
            }
        }
        if (decisions.Count != 0 || evidence.Field("decisionDeclarations").ValueKind != JsonValueKind.Array)
        {
            gaps.Add("decision inventory");
        }

        References(gaps);
        var runs = Configurations(gaps);
        var declarations = new Dictionary<(string, string), JsonElement>();
        var bases = evidence.Field("basisLinks");
        var required = new HashSet<string>();
        foreach (var row in trace.Field("requirements").Items())
        {
            var link = row.Field("declaration");
            var (owner, id) = Identity(link);
            var reference = link.Field("requirement").Text();
            if (owner == "" || id == "" || reference == "" || !declarations.TryAdd((owner, id), link)
                || !required.Add(reference) || !row.Field("bases").Items().Any()
                || !SameBases(row.Field("bases"), bases.Field(reference)))
            {
                gaps.Add("requirement inventory");
            }
        }
        if (!bases.Keys().SetEquals(required))
        {
            gaps.Add("basis inventory");
        }
        foreach (var row in evidence.Field("requirements").Items())
        {
            var key = Identity(row);
            var label = key.Item1 + " " + key.Item2;
            if (!declarations.Remove(key, out var link)
                || !row.Keys().SetEquals(link.Keys().Concat(["checks", "modelChecks"]))
                || !SameFields(row, link, [.. link.Keys()]))
            {
                gaps.Add(label + " declaration");
                continue;
            }
            var config = link.Field("config").Text();
            var models = row.Field("modelChecks");
            var actual = models.Fields().SelectMany(p => p.Value.Names().Select(item => (p.Key, item))).ToArray();
            var wanted = runs.GetValueOrDefault(config);
            if (!models.IsObject() || models.Fields().Any(p => !p.Value.NonemptyNames())
                || (config.Length == 0 ? actual.Length != 0 : wanted == null || !wanted.SetEquals(actual)))
            {
                gaps.Add(label + " model " + config);
            }
            if (!ValidChecks(row))
            {
                gaps.Add(label + " test " + link.Field("test").Text() + "::" + link.Field("witness").Text());
            }
        }
        foreach (var (owner, id) in declarations.Keys)
        {
            gaps.Add(owner + " " + id + " declaration");
        }
    }

    private static bool SameBases(JsonElement first, JsonElement second) =>
        second.ValueKind == JsonValueKind.Array && JsonElement.DeepEquals(first, second);

    private bool Observed(string suite, string item) => plan.Suites.Contains(suite)
        && selected.Field(suite).Names().Contains(item)
        && outcomes.Field(suite).Field(item).ValueKind == JsonValueKind.Array;

    private static (string File, string Method) NativeSource(JsonElement location)
    {
        try
        {
            return (location.Field("file").Text(), location.Field("method").Text());
        }
        catch (InvalidOperationException)
        {
            // GetString rejects unpaired JSON surrogates on access, not at
            // parse time. Lose this location, not the other execution facts.
            return ("", "");
        }
    }

    private static string LeafTitle(JsonElement value)
    {
        try
        {
            return value.Text();
        }
        catch (InvalidOperationException)
        {
            // As for native source names, retain independent failures.
            return "";
        }
    }

    private static bool ConsistentTitle(string item, string title) =>
        title.Length > 0 && item.Split("::", 2) is [_, var full]
        && (full == title || full.EndsWith(" > " + title, StringComparison.Ordinal));

    // The inventory and a valid sibling call cannot recover attribution
    // or multiplicity. Check the projection before reducing links to sets.
    private void References(HashSet<string> gaps)
    {
        var expected = order.References.Keys.ToHashSet();
        void Match(string label, JsonElement links)
        {
            if (!expected.Remove(label) || !links.IsObject() || !links.Sealed(order.References.GetValueOrDefault(label)))
            {
                gaps.Add(label + " references");
            }
        }
        foreach (var (project, batch) in evidence.Field("pytestExecutions").Fields())
        {
            Match(project == "." ? "pytest execution" : "pytest execution " + project, batch.Field("configurations"));
        }
        var titles = evidence.Field("nodeTitles");
        var tests = plan.Suites.Where(s => s.StartsWith("node ", StringComparison.Ordinal)).ToHashSet();
        foreach (var (suite, names) in titles.Fields())
        {
            Match(suite, names);
            if (!tests.Remove(suite) || !selected.Field(suite).SameSet(names.Keys())
                || names.Fields().Any(p => !ConsistentTitle(p.Key, LeafTitle(p.Value))))
            {
                gaps.Add(suite + " titles");
            }
        }
        foreach (var missing in tests)
        {
            gaps.Add(missing + " titles");
        }
        foreach (var (suite, locations) in evidence.Field("nativeLocations").Fields())
        {
            Match(suite, locations);
            var files = inputs.Field(suite).Names().ToHashSet();
            if (!suite.StartsWith("native ", StringComparison.Ordinal)
                || !selected.Field(suite).SameSet(locations.Keys())
                || locations.Fields().Select(p => NativeSource(p.Value))
                    .Any(source => !files.Contains(source.File) || string.IsNullOrWhiteSpace(source.Method)))
            {
                gaps.Add(suite + " source locations");
            }
        }
        foreach (var missing in expected)
        {
            gaps.Add(missing + " references");
        }
    }

    private Dictionary<string, HashSet<(string, string)>> Configurations(HashSet<string> gaps)
    {
        var runs = new Dictionary<string, HashSet<(string, string)>>();
        foreach (var (project, batch) in evidence.Field("pytestExecutions").Fields())
        {
            foreach (var (slot, rows) in batch.Field("configurations").Fields())
            {
                var suite = project == "." ? "models" : "python " + project;
                var assigned = batch.Field("order").Field("assignments").Field(slot).Names().ToHashSet();
                foreach (var row in rows.Items())
                {
                    if (row.Names() is not [var config, var test] || !assigned.Contains(test)
                        || !Observed(suite, test + " call"))
                    {
                        gaps.Add("TLC binding");
                        continue;
                    }
                    if (!runs.ContainsKey(config))
                    {
                        runs.Add(config, []);
                    }
                    runs[config].Add((suite, test + " call"));
                }
            }
        }
        if (!inputs.Field("TLC configuration observed").SameSet(runs.Keys))
        {
            gaps.Add("TLC binding inventory");
        }
        return runs;
    }

    // Verify membership of a supplied binding without parsing source,
    // discovering tests, or substituting a different passing witness.
    private bool PythonWitness(string file, string witness, string suite, string item)
    {
        if (!item.EndsWith(" call", StringComparison.Ordinal)
            || !(suite is "repository" or "models" || suite.StartsWith("python ", StringComparison.Ordinal)))
        {
            return false;
        }
        var node = item[..^5];
        var parts = node.Split('[', 2)[0].Split("::");
        var isolated = suite.StartsWith("python ", StringComparison.Ordinal);
        var project = isolated ? suite[7..] : ".";
        if (parts.Length < 2 || (isolated ? project + "/" : "") + parts[0] != file || parts[^1] != witness)
        {
            return false;
        }

        // A module in the project's union may belong to a different
        // worker. Only the slot assigned this case can attest its file.
        var batch = evidence.Field("pytestExecutions").Field(project);
        var assignments = batch.Field("order").Field("assignments");
        var issuers = assignments.Fields().Where(p => p.Value.Names().Contains(node)).ToArray();
        if (issuers is not [var issuer] || !(suite switch
        {
            "repository" => issuer.Key == "repository",
            "models" => issuer.Key == "models" || PytestSlots.Peer(issuer.Key),
            _ => issuer.Key == "isolated",
        }))
        {
            return false;
        }
        var sessions = batch.Field("workers").Items().Where(w => w.Field("slot").Text() == issuer.Key)
            .Select(w => w.Field("session")).ToArray();
        return sessions is [var session] && session.Field("cases").Names().Contains(node)
            && session.Field("modules").Names().Contains(Path.Join(order.Checkout, file));
    }

    private bool NodeChecks(JsonElement links, string file, string witness)
    {
        var versions = expansion.Field("nodeVersions");
        if (!versions.NonemptyNames() || links.Keys().Count != versions.GetArrayLength())
        {
            return false;
        }
        var delivery = witness == "test:delivery";
        foreach (var version in versions.Names())
        {
            var members = expansion.Field("members").Field(version).Names()
                .Where(m => file.StartsWith(m + "/tests/", StringComparison.Ordinal)).ToArray();
            if (members is not [var member])
            {
                return false;
            }
            var suite = $"node {version} {member} test" + (delivery ? ":delivery" : "");
            var items = links.Field(suite);
            var record = evidence.Field("nodeExecutions").Field(suite);
            if (!plan.Processes.Contains(suite) || exits.Field(suite).Number() is not int code
                || record.Field("admitted").ValueKind != JsonValueKind.True)
            {
                return false;
            }
            if (delivery)
            {
                var path = record.Field("order").Field("deliveryFile").Text();
                if (code != 0 || !items.SameSet(Array.Empty<string>()) || !NodeExecution.DeliveryPath(path)
                    || member + "/" + path != file || !inputs.Field(suite).SameSet(new[] { file }))
                {
                    return false;
                }
                continue;
            }
            var titles = evidence.Field("nodeTitles").Field(suite);
            var matches = selected.Field(suite).Names().Where(item =>
                item.Split("::", 2) is [var relative, _] && member + "/tests/" + relative == file
                && LeafTitle(titles.Field(item)) == witness).ToArray();
            if (matches.Length == 0 || !items.SameSet(matches) || matches.Any(item => !Observed(suite, item)))
            {
                return false;
            }
        }
        return true;
    }

    // A sealed list can still be a proper subset. A compiled file requires
    // a source map even when that target reports no rows for this method.
    private bool NativeChecks(JsonElement links, string file, string witness)
    {
        var expected = new HashSet<string>();
        foreach (var suite in plan.Suites)
        {
            if (!suite.StartsWith("native ", StringComparison.Ordinal) || !inputs.Field(suite).Names().Contains(file))
            {
                continue;
            }
            var locations = evidence.Field("nativeLocations").Field(suite);
            if (!locations.IsObject())
            {
                return false;
            }
            var ids = locations.Fields().Where(p => NativeSource(p.Value) == (file, witness))
                .Select(p => p.Key).ToArray();
            if (ids.Length == 0)
            {
                continue;
            }
            if (!plan.Processes.Contains(suite) || exits.Field(suite).Number() == null
                || !links.Field(suite).SameSet(ids) || ids.Any(id => !Observed(suite, id)))
            {
                return false;
            }
            expected.Add(suite);
        }
        return expected.Count != 0 && links.Keys().SetEquals(expected);
    }

    private bool ValidChecks(JsonElement row)
    {
        var links = row.Field("checks");
        if (!links.IsObject())
        {
            return false;
        }
        if (row.Field("manual").ValueKind != JsonValueKind.Undefined)
        {
            return !string.IsNullOrWhiteSpace(row.Field("manual").Text()) && links.Keys().Count == 0;
        }
        var file = row.Field("test").Text();
        var witness = row.Field("witness").Text();
        if (links.Keys().Count == 0 || file == "" || witness == "")
        {
            return false;
        }
        if (file.EndsWith(".cs", StringComparison.Ordinal))
        {
            return NativeChecks(links, file, witness);
        }
        if (file.EndsWith(".rb", StringComparison.Ordinal))
        {
            return RubyCheck(links, file, witness);
        }
        if (!file.EndsWith(".py", StringComparison.Ordinal))
        {
            return NodeChecks(links, file, witness);
        }
        foreach (var (suite, items) in links.Fields())
        {
            if (!plan.Processes.Contains(suite) || exits.Field(suite).Number() == null || !items.NonemptyNames())
            {
                return false;
            }
            foreach (var item in items.Names())
            {
                if (!Observed(suite, item) || !PythonWitness(file, witness, suite, item))
                {
                    return false;
                }
            }
        }
        return true;
    }
}
