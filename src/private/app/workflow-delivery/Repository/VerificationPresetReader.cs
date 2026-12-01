using System.Text.Json;
using WorkflowDelivery.CI;
using WorkflowDelivery.Platform;

namespace WorkflowDelivery.Repository;

internal sealed record VerificationPreset(string? NativePreset, RegisteredVerification[] Checks);
internal sealed record RegisteredVerification(CheckKey Key, string Runner, bool Required,
    CheckKey[] Prerequisites, string[] NativeProjects, VerificationOperation Operation);

internal sealed record VerificationInputs(string Revision, VerificationUnit[] Units,
    SharedInput[] Inputs)
{
    internal RepositoryFacts Attach(RepositoryFacts facts) => Revision == facts.Revision
        ? facts with { Verification = Units, SharedInputs = [.. facts.SharedInputs, .. Inputs] }
        : throw new InvalidDataException("Different verification and native fact revisions.");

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
    private const string Catalog =
        "src/private/app/workflow-delivery/Repository/verification-presets";
    private readonly QualitySelectionReader selections = new(checkout.Root,
        checkout.ReadOptionalTextAsync);
    private readonly Dictionary<string, VerificationPreset> presets = new(StringComparer.Ordinal);
    private readonly Dictionary<string, QualitySelection> adoptions = new(StringComparer.Ordinal);

    internal async Task<QualitySelection?> ReadAsync(string directory, string ecosystem,
        CancellationToken token)
    {
        QualitySelection? selection = await selections.ReadAsync(directory, ecosystem, token);
        if (selection is null || Ordinary(ecosystem, selection.Preset)) return selection;
        string name = selection.Preset;
        if (!name.StartsWith(ecosystem + "/", StringComparison.Ordinal) ||
            name.Count(c => c == '/') != 1)
            throw new InvalidDataException("Unknown verification preset: " + name);
        ImpactPlanner.ValidatePath(name);
        if (!presets.TryGetValue(name, out VerificationPreset? preset))
        {
            string? text = await checkout.ReadOptionalTextAsync(RegistrationPath(name), token);
            if (text is null)
                throw new InvalidDataException("Unknown verification preset: " + name);
            try
            {
                using JsonDocument document = StrictJson.Parse(text);
                preset = document.RootElement.Deserialize(TransferJson.Default.VerificationPreset);
            }
            catch (JsonException exception)
            {
                throw new InvalidDataException("Invalid verification preset: " + name, exception);
            }
            if (preset is null || preset.Checks.Length == 0 ||
                (preset.NativePreset is { } native && !Ordinary(ecosystem, native)))
                throw new InvalidDataException("Unresolved verification preset: " + name);
            presets.Add(name, preset);
        }
        adoptions[directory] = selection;
        return selection with { Verification = preset };
    }

    internal async Task<VerificationInputs?> BindAsync(
        IEnumerable<(string Id, string Directory)> owners, CancellationToken token)
    {
        if (adoptions.Count == 0) return null;
        var directories = owners.ToDictionary(owner => owner.Id, owner => owner.Directory,
            StringComparer.Ordinal);
        var entries = checkout.Revision.Entries.ToDictionary(entry => entry.Path,
            StringComparer.Ordinal);
        var bindings = new Dictionary<string, HashSet<CheckKey>>(StringComparer.Ordinal);
        var resolved = new HashSet<QualitySelection>();
        var definitions = new List<(string Preset, RegisteredVerification Check)>();
        var keys = new HashSet<CheckKey>();
        foreach ((string name, VerificationPreset preset) in presets)
            foreach (RegisteredVerification check in preset.Checks)
            {
                token.ThrowIfCancellationRequested();
                ImpactPlanner.ValidateKey(check.Key);
                if (!directories.TryGetValue(check.Key.Target, out string? directory))
                    throw new InvalidDataException("Unresolved verification owner: " +
                        check.Key.Target);
                // A catalog may serve several projects. Each owner opts in at each endpoint.
                if (!adoptions.TryGetValue(directory, out QualitySelection? adoption) ||
                    adoption.Preset != name) continue;
                if (!keys.Add(check.Key) ||
                    check.NativeProjects.Any(id => !directories.ContainsKey(id)))
                    throw new InvalidDataException("Unresolved verification owner, dependency " +
                        "or duplicate key: " + check.Key);
                check.Operation.Validate(check.Runner);
                resolved.Add(adoption);
                foreach (string path in check.Operation.DirectInputs().Append(adoption.SourcePath)
                    .Append(RegistrationPath(name)))
                {
                    if (!entries.TryGetValue(path, out GitEntry? entry) ||
                        entry.ObjectType != "blob" || entry.Mode is not ("100644" or "100755"))
                        throw new InvalidDataException("Missing regular verification input: " +
                            path);
                    if (!bindings.TryGetValue(path, out var consumers))
                        bindings.Add(path, consumers = []);
                    consumers.Add(check.Key);
                }
                definitions.Add((name, check));
            }
        if (!resolved.SetEquals(adoptions.Values))
            throw new InvalidDataException(
                "A verification declaration has no registered native owner.");

        string[] tools = definitions.SelectMany(item => item.Check.Operation.Tools())
            .Distinct(StringComparer.Ordinal).ToArray();
        var versions = await ReadVersionsAsync(tools, token);
        // The registry also chooses the ordinary baseline for every native owner governed
        // by the declaration. A registry edit can therefore change ordinary obligations.
        var nativePolicies = directories.Where(owner => adoptions.ContainsKey(owner.Value))
            .ToLookup(owner => RegistrationPath(adoptions[owner.Value].Preset), owner => owner.Key,
                StringComparer.Ordinal);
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
    }

    private async Task<Dictionary<string, string>> ReadVersionsAsync(string[] tools,
        CancellationToken token)
    {
        var names = tools.ToDictionary(tool => tool switch
        {
            "tlaplus" => "github:tlaplus/tlaplus",
            "alloy" => "github:AlloyTools/org.alloytools.alloy",
            _ => tool,
        }, tool => tool, StringComparer.Ordinal);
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

    private static string RegistrationPath(string preset) => $"{Catalog}/{preset}.json";

    private static bool Ordinary(string ecosystem, string preset) => ecosystem switch
    {
        "dotnet" => preset == DotNetPackageChecks.Preset,
        "node" => preset == NodeQualityChecks.Preset,
        "python" => preset == PythonPackageChecks.Preset,
        "ruby" => preset == RubyProjectChecks.Preset || RubyPackageChecks.Presets.Contains(preset),
        _ => false,
    };
}
