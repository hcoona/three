using System.Text.Json;

namespace Eng;

// The paid-for work is the full plan and its actual native expansion,
// never a projection of whichever receipts happened to arrive.
internal sealed class AttemptPlan
{
    public HashSet<string> Processes { get; } = ["eng build", "trace", "plan", "files", "pytest selection"];
    public HashSet<string> Suites { get; } = ["repository", "models"];
    public HashSet<string> Gaps { get; } = [];
    public bool Known { get; private set; } = true;

    private void Unknown(string issue)
    {
        Gaps.Add(issue);
        Known = false;
    }

    public static AttemptPlan Reconcile(AssessmentOrder order, JsonElement evidence)
    {
        var result = new AttemptPlan();
        var expansion = evidence.Field("expansion");
        var plan = evidence.Field("plan");
        var inputs = plan.Field("inputs");
        var steps = plan.Field("steps");
        if (plan.Field("coverage").Text() != "full" || !inputs.IsObject()
            || !steps.Keys().SetEquals(VerificationPlan.FullSteps().Keys)
            || steps.Fields().Any(p => string.IsNullOrWhiteSpace(p.Value.Text()))
            || !order.Request.Matches(evidence.Field("impact").Field("subject"), merge: true))
        {
            result.Unknown("plan");
        }
        if (!order.FullHistory)
        {
            result.Unknown("message scope");
        }
        if (!expansion.Field("commits").SameSet(order.Commits))
        {
            result.Gaps.Add("message inventory");
        }
        foreach (var commit in order.Commits)
        {
            result.Processes.Add("message " + commit);
        }
        var observed = evidence.Field("inputs");
        foreach (var (key, name) in new[] { ("configurations", "TLC configuration"), ("dotnetSources", "C# test input") })
        {
            var required = inputs.Field(key);
            if (inputs.IsObject() && (!required.SameSet(observed.Field(name))
                || !required.SameSet(observed.Field(name + " observed"))))
            {
                result.Gaps.Add(name + " plan");
            }
        }

        result.Python(inputs, expansion, evidence.Field("pytestExecutions"), observed, order.Checkout);
        result.Dotnet(inputs, expansion);
        result.Node(inputs, expansion, evidence);
        result.Ruby(inputs, evidence);
        result.Processes.UnionWith(result.Suites);
        var exits = evidence.Field("exits").Keys();
        foreach (var missing in result.Processes.Except(exits))
        {
            result.Gaps.Add(missing + " exit");
        }
        foreach (var extra in exits.Except(result.Processes))
        {
            result.Gaps.Add(extra + " unexpected exit");
        }
        var selected = evidence.Field("selected");
        var outcomes = evidence.Field("outcomes");
        foreach (var name in result.Suites.Union(selected.Keys()).Union(outcomes.Keys()))
        {
            var cases = selected.Field(name);
            if (!result.Suites.Contains(name) || !cases.NonemptyNames())
            {
                result.Unknown(name + " cases");
            }
            else if (!cases.SameSet(outcomes.Field(name).Keys()))
            {
                result.Gaps.Add(name + " cases");
            }
        }
        return result;
    }

    private void Python(JsonElement inputs, JsonElement expansion, JsonElement batches, JsonElement observed,
        string checkout)
    {
        var projects = expansion.Field("python");
        if (!projects.Keys().Contains(""))
        {
            Unknown("pytest projects");
        }
        var manifests = inputs.Field("pytestManifests");
        if (inputs.IsObject() && (!manifests.UniqueNames()
            || projects.Fields().Any(p => !p.Value.UniqueNames())
            || !inputs.Field("pytestModules").SameSet(projects.Fields().SelectMany(p => p.Value.Names()))))
        {
            Unknown("pytest module inventory");
        }
        // Match the driver's nearest-project boundary, including the
        // shared root. A matching observation in two wrong places is
        // still not evidence for this project's files.
        var roots = projects.Keys().OrderByDescending(p => p.Length)
            .Select(p => (Project: p, Prefix: Path.Join(checkout, p) + Path.DirectorySeparatorChar)).ToArray();
        foreach (var project in projects.Keys())
        {
            var shared = project == "";
            if (!shared && inputs.IsObject() && !manifests.Names().Contains(project + "/pyproject.toml"))
            {
                Unknown("unexpected pytest project " + project);
            }
            var suffix = shared ? "" : " " + project;
            var label = "pytest selection" + suffix;
            var discovered = observed.Field(label);
            var sessions = batches.Field(shared ? "." : project).Field("workers").Items()
                .Select(worker => worker.Field("session").Field("modules")).ToArray();
            var executed = sessions.SelectMany(paths => paths.Names()).ToHashSet();
            if (sessions.Any(paths => !paths.NonemptyNames()) || !discovered.SameSet(executed)
                || executed.Any(file => roots.FirstOrDefault(r =>
                    file.StartsWith(r.Prefix, StringComparison.Ordinal)).Project != project)
                || projects.Field(project).Names().Any(p => !executed.Contains(Path.Join(checkout, p))))
            {
                Unknown(label + " modules");
            }
            Processes.Add(label);
            Processes.Add("pytest execution" + suffix);
            if (!shared)
            {
                Suites.Add("python " + project);
            }
            else
            {
                var slots = batches.Field(".").Field("order").Field("assignments").Keys();
                Processes.UnionWith(slots.Where(PytestSlots.Peer));
            }
        }
    }

    private void Ruby(JsonElement inputs, JsonElement evidence)
    {
        var projects = inputs.Field("rubyProjects");
        var tests = inputs.Field("rubyTests");
        var records = evidence.Field("rubyExecutions");
        if (inputs.IsObject() && (!projects.UniqueNames() || !tests.UniqueNames()))
        {
            Unknown("Ruby inventory");
        }
        var required = new HashSet<string>();
        var assigned = new List<string>();
        foreach (var path in projects.Names())
        {
            var name = "ruby " + path;
            required.Add(name);
            Suites.Add(name);
            Processes.UnionWith(["eng " + name, name + " install", name + " style", name + " list"]);
            var project = new RepoPath(path);
            var member = project.Parent;
            var selection = records.Field(name).Field("order").Field("examples");
            var files = new HashSet<string>();
            foreach (var row in selection.Items())
            {
                var file = row.Field("file").Text();
                if (!file.StartsWith("./tests/", StringComparison.Ordinal)
                    || !file.EndsWith("_spec.rb", StringComparison.Ordinal)
                    || !row.Field("id").Text().StartsWith(file + "[", StringComparison.Ordinal))
                {
                    Unknown(name + " file");
                    continue;
                }
                files.Add(member.Join(file[2..]).Value);
            }
            if (files.Count == 0 || !evidence.Field("selected").Field(name)
                .SameSet(selection.Items().Select(r => r.Field("id").Text())))
            {
                Unknown(name + " selection");
            }
            assigned.AddRange(files);
        }
        if (inputs.IsObject() && (!required.SetEquals(records.Keys()) || !tests.SameSet(assigned)))
        {
            Unknown("Ruby projects or test files");
        }
    }

    private void Dotnet(JsonElement inputs, JsonElement expansion)
    {
        var frameworks = expansion.Field("frameworks");
        var builds = expansion.Field("builds");
        if (inputs.IsObject())
        {
            var projects = inputs.Field("dotnetProjects");
            if (!projects.NonemptyNames())
            {
                Unknown(".NET project inventory");
            }
            foreach (var missing in projects.Names().Except(frameworks.Keys()))
            {
                Unknown("restore " + missing);
            }
            foreach (var extra in frameworks.Keys().Except(projects.Names()))
            {
                Unknown("unexpected restore " + extra);
            }
        }
        HashSet<string> targets = [];
        foreach (var (project, choices) in frameworks.Fields())
        {
            if (!choices.NonemptyNames())
            {
                Unknown("restore " + project);
            }
            foreach (var framework in choices.Names())
            {
                var name = $"native {project} [{framework}]";
                if (!targets.Add(name))
                {
                    Unknown(name + " duplicate target");
                }
                switch (builds.Field(name).Text())
                {
                    case "tests":
                        Suites.Add(name);
                        Processes.Add("eng " + name);
                        break;
                    case "helper":
                        break;
                    default:
                        Unknown(name + " build");
                        break;
                }
            }
        }
        foreach (var extra in builds.Keys().Except(targets))
        {
            Unknown(extra + " unexpected build");
        }
    }

    // Reconcile the planned conventional files against *each* runtime,
    // independently of case outcomes. One file can supply many test IDs.
    private static bool NodeFiles(JsonElement files, JsonElement evidence, string version)
    {
        var assigned = new List<string>();
        foreach (var member in evidence.Field("nodeSetup").Field(version).Field("members").Items())
        {
            var path = member.Field("path").Text();
            var suite = $"node {version} {path} test";
            var discovered = new HashSet<string>();
            foreach (var item in evidence.Field("selected").Field(suite).Names())
            {
                var id = item.Split("::", 2);
                if (id is not [{ Length: > 0 }, { Length: > 0 }])
                {
                    return false;
                }
                if (VerificationPlan.NodeTest().IsMatch(id[0]))
                {
                    discovered.Add("tests/" + id[0]);
                }
            }
            var steps = member.Field("steps").Names();
            if (!member.Field("tests").SameSet(discovered)
                || (discovered.Count > 0 && (!steps.Contains("test") || !steps.Contains("typecheck"))))
            {
                return false;
            }
            assigned.AddRange(discovered.Select(file => path + "/" + file));
        }
        return files.SameSet(assigned);
    }

    private void Node(JsonElement inputs, JsonElement expansion, JsonElement evidence)
    {
        var tools = evidence.Field("tools");
        var versions = expansion.Field("nodeVersions");
        var members = expansion.Field("members");
        var commands = expansion.Field("commands");
        if (inputs.IsObject())
        {
            var files = inputs.Field("nodeTests");
            var workspace = inputs.Field("nodeWorkspace");
            if (!files.UniqueNames() || workspace.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
            {
                Unknown("node inventory");
            }
            else if (workspace.ValueKind == JsonValueKind.True || files.Names().Length != 0)
            {
                if (!versions.NonemptyNames() || !versions.SameSet(tools.Field("node").Text().Split(", ")))
                {
                    Unknown("node runtime selection");
                }
            }
            else if (!versions.UniqueNames() || versions.Names().Length != 0)
            {
                Unknown("unexpected node selection");
            }
        }
        HashSet<string> projects = [];
        foreach (var version in versions.Names())
        {
            if (inputs.IsObject() && !NodeFiles(inputs.Field("nodeTests"), evidence, version))
            {
                Unknown("node " + version + " test files");
            }
            var packages = members.Field(version);
            if (!packages.NonemptyNames())
            {
                Unknown("node " + version + " members");
            }
            foreach (var member in packages.Names())
            {
                var prefix = $"node {version} {member}";
                var steps = commands.Field(prefix);
                if (!projects.Add(prefix) || !steps.UniqueNames())
                {
                    Unknown(prefix + " commands");
                }
                foreach (var step in steps.Names())
                {
                    var label = prefix + " " + step;
                    Processes.Add(label);
                    Processes.Add("eng " + label);
                    if (step == "test")
                    {
                        Suites.Add(label);
                    }
                }
            }
        }
        foreach (var extra in members.Keys().Except(versions.Names()))
        {
            Unknown("unexpected runtime " + extra);
        }
        foreach (var extra in commands.Keys().Except(projects))
        {
            Unknown(extra + " unexpected member");
        }
    }
}
