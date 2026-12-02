using WorkflowDelivery.CI;
using WorkflowDelivery.Platform;

namespace WorkflowDelivery.Repository;

internal sealed record VerificationPreset(string? NativePreset, RegisteredVerification[] Checks,
    bool NuGetPreparation = false)
{
    internal static string RegistrationPath(string preset) =>
        $"src/private/app/workflow-delivery/Repository/verification-presets/{preset}.json";

    internal static bool IsNative(string ecosystem, string preset) => ecosystem switch
    {
        "dotnet" => preset == DotNetPackageChecks.Preset,
        "node" => preset == NodeQualityChecks.Preset,
        "python" => preset == PythonPackageChecks.Preset,
        "ruby" => preset == RubyProjectChecks.Preset || RubyPackageChecks.Presets.Contains(preset),
        _ => false,
    };
}

internal sealed record RegisteredVerification(CheckKey Key, string Runner, bool Required,
    CheckKey[] Prerequisites, string[] NativeProjects, VerificationOperation Operation);

internal sealed record VerificationInputs(string Revision, VerificationUnit[] Units,
    SharedInput[] Inputs)
{
    internal RepositoryFacts Attach(RepositoryFacts facts) => Revision == facts.Revision
        ? facts with { Verification = Units, SharedInputs = [.. facts.SharedInputs, .. Inputs] }
        : throw new InvalidDataException("Different verification and native fact revisions.");

    internal static async Task<Dictionary<string, string>> ReadVersionsAsync(
        GitMaterialization checkout, string[] tools,
        CancellationToken token)
    {
        var names = tools.ToDictionary(VerificationOperation.ToolId, tool => tool,
            StringComparer.Ordinal);
        string output = await NativeProcess.RunAsync("python", checkout.Root,
            ["-I", "eng/scripts/locked_tool_versions.py", .. names.Keys], token);
        var versions = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (string line in output.Split('\n', StringSplitOptions.RemoveEmptyEntries))
        {
            string[] pair = line.TrimEnd('\r').Split('=', 2);
            if (pair.Length != 2 || string.IsNullOrWhiteSpace(pair[1]) ||
                !names.TryGetValue(pair[0], out string? tool) || !versions.TryAdd(tool, pair[1]))
                throw new InvalidDataException("Invalid committed verification tool selection.");
        }
        if (versions.Count != names.Count)
            throw new InvalidDataException("Missing committed verification tool selection.");
        return versions;
    }

    internal IEnumerable<ProjectFacts> InputOnlyProjects(
        IEnumerable<(string Id, string Directory)> sources, IEnumerable<ProjectFacts> owners)
    {
        var referenced = Units.SelectMany(unit => unit.NativeProjects.Prepend(unit.Work.Key.Target))
            .ToHashSet(StringComparer.Ordinal);
        referenced.ExceptWith(owners.Select(owner => owner.Id));
        return sources.Where(source => referenced.Contains(source.Id)).Select(source =>
            new ProjectFacts(source.Id, source.Directory, [], [], null, null, [], [],
                CheckOrigin.NativeRetained));
    }

    // .NET and Node hydrate ordinary check definitions lazily. Resolve prerequisite targets
    // without selecting every sibling check in those projects or release units.
    internal static HashSet<string> ProjectsToResolve(RepositoryFacts facts,
        ReleaseUnitDeclaration[] releases, IEnumerable<string> selected)
    {
        var result = selected.ToHashSet(StringComparer.Ordinal);
        if (facts.Verification is not { Length: > 0 } units) return result;
        var adoptedKeys = units.Select(unit => unit.Work.Key).ToHashSet();
        var targets = units.SelectMany(unit => unit.Work.Prerequisites)
            .Where(key => !adoptedKeys.Contains(key)).Select(key => key.Target)
            .ToHashSet(StringComparer.Ordinal);
        if (targets.Count == 0) return result;
        var membership = releases.Where(unit => unit.Builds.Any(build =>
            targets.Contains($"release/{unit.Id}/{build.Id}"))).Select(unit => unit.Id)
            .ToHashSet(StringComparer.Ordinal);
        foreach (ProjectFacts project in facts.Projects.Where(project =>
            targets.Contains(project.Id) || targets.Contains(project.Directory)))
        {
            result.Add(project.Id);
            if (project.ReleaseUnit is { } unit) membership.Add(unit);
        }
        result.UnionWith(facts.Projects.Where(project => project.ReleaseUnit is { } unit &&
            membership.Contains(unit)).Select(project => project.Id));
        return result;
    }
}

// Project YAML selects only a preset name. The application-owned registration in each Git
// tree describes finite operations; its basis edges survive a rename or retirement.
internal sealed class VerificationPresetReader(GitMaterialization checkout)
{
    private readonly QualitySelectionReader selections = new(checkout.Root,
        checkout.ReadOptionalTextAsync);
    private readonly Dictionary<string, QualitySelection> adoptions = new(StringComparer.Ordinal);

    internal bool RequiresNuGetPreparation => adoptions.Values.Any(
        selection => selection.Verification?.NuGetPreparation == true);

    internal async Task<QualitySelection?> ReadAsync(string directory, string ecosystem,
        CancellationToken token)
    {
        QualitySelection? selection = await selections.ReadAsync(directory, ecosystem, token);
        if (selection is null || VerificationPreset.IsNative(ecosystem, selection.Preset))
            return selection;
        if (selection.Verification is null)
            throw new InvalidDataException("Unknown verification preset: " + selection.Preset);
        adoptions[directory] = selection;
        return selection;
    }

    internal async Task<VerificationInputs?> BindAsync(
        IEnumerable<(string Id, string Directory)> owners, CancellationToken token,
        IEnumerable<(string Id, string Directory)>? additionalSubjects = null,
        RegisteredVerification[]? nugetPreparation = null)
    {
        if (adoptions.Count == 0) return null;
        var directories = owners.ToDictionary(owner => owner.Id, owner => owner.Directory,
            StringComparer.Ordinal);
        // Only ordinary quality owners have native obligations selected by a catalog edit.
        var nativePolicies = directories.Where(owner => adoptions.ContainsKey(owner.Value))
            .ToLookup(owner => VerificationPreset.RegistrationPath(adoptions[owner.Value].Preset),
                owner => owner.Key, StringComparer.Ordinal);
        foreach (var (id, directory) in additionalSubjects ?? [])
            if (!directories.TryAdd(id, directory) && directories[id] != directory)
                throw new InvalidDataException("Ambiguous native verification subject: " + id);
        var entries = checkout.Revision.Entries.ToDictionary(entry => entry.Path,
            StringComparer.Ordinal);
        var bindings = new Dictionary<string, HashSet<CheckKey>>(StringComparer.Ordinal);
        var resolved = new HashSet<QualitySelection>();
        var definitions = new List<(string Preset, RegisteredVerification Check)>();
        var keys = new HashSet<CheckKey>();
        foreach (QualitySelection selection in adoptions.Values.DistinctBy(item => item.Preset))
            foreach (RegisteredVerification check in selection.Verification!.Checks.Concat(
                selection.Verification.NuGetPreparation ? nugetPreparation ??
                    throw new InvalidDataException("Missing NuGet preparation facts.") : []))
            {
                token.ThrowIfCancellationRequested();
                ImpactPlanner.ValidateKey(check.Key);
                if (!directories.TryGetValue(check.Key.Target, out string? directory))
                    throw new InvalidDataException("Unresolved verification owner: " +
                        check.Key.Target);
                // A catalog may serve several projects. Each owner opts in at each endpoint.
                if (!adoptions.TryGetValue(directory, out QualitySelection? adoption) ||
                    adoption.Preset != selection.Preset) continue;
                if (!keys.Add(check.Key) ||
                    check.NativeProjects.Any(id => !directories.ContainsKey(id)))
                    throw new InvalidDataException("Unresolved verification owner, dependency " +
                        "or duplicate key: " + check.Key);
                check.Operation.Validate(check.Runner);
                resolved.Add(adoption);
                foreach (string path in check.Operation.FileInputs().Append(adoption.SourcePath)
                    .Append(VerificationPreset.RegistrationPath(selection.Preset))
                    .Concat(check.Operation.Inputs.SelectMany(ExpandInput)))
                {
                    if (!entries.TryGetValue(path, out GitEntry? entry) ||
                        entry.ObjectType != "blob" || entry.Mode is not ("100644" or "100755"))
                        throw new InvalidDataException("Missing regular verification input: " +
                            path);
                    if (!bindings.TryGetValue(path, out var consumers))
                        bindings.Add(path, consumers = []);
                    consumers.Add(check.Key);
                }
                definitions.Add((selection.Preset, check));
            }
        if (!resolved.SetEquals(adoptions.Values))
            throw new InvalidDataException(
                "A verification declaration has no registered native owner.");

        string[] tools = definitions.SelectMany(item => item.Check.Operation.Tools())
            .Distinct(StringComparer.Ordinal).ToArray();
        var versions = await VerificationInputs.ReadVersionsAsync(checkout, tools, token);
        return new(checkout.Revision.Commit, definitions.Select(item =>
        {
            RegisteredVerification check = item.Check;
            var dimensions = check.Operation.Tools().ToDictionary(tool => tool,
                tool => versions[tool], StringComparer.Ordinal);
            return new VerificationUnit(item.Preset, new(check.Key, dimensions, check.Runner,
                check.Required, check.Prerequisites, Verification: check.Operation),
                check.NativeProjects);
        }).ToArray(), bindings.Select(pair => new SharedInput(pair.Key,
            [.. nativePolicies[pair.Key]], [.. pair.Value])).ToArray());

        IEnumerable<string> ExpandInput(string input)
        {
            if (entries.ContainsKey(input)) return [input];
            string prefix = input + "/";
            string[] files = entries.Keys.Where(path =>
                path.StartsWith(prefix, StringComparison.Ordinal)).ToArray();
            if (files.Length == 0)
                throw new InvalidDataException("Missing regular verification input: " + input);
            return files;
        }
    }
}
