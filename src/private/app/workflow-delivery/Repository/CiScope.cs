using System.Text.Json;
using System.Text.RegularExpressions;
using Microsoft.Extensions.FileSystemGlobbing;
using WorkflowDelivery.CI;
using WorkflowDelivery.Ecosystems;
using WorkflowDelivery.Platform;
using YamlDotNet.Core;
using YamlDotNet.Serialization;

namespace WorkflowDelivery.Repository;

internal sealed record RecordTaskOwner(string Script, string Rule);
// Committed root HK and Renovate configuration text read at one endpoint.
internal sealed record ToolingConfiguration(string? Hk, string? Renovate);
// NuGetPreparationUnits lists the registered NuGet units whose native preparation applies.
internal sealed record CiScopeApplicability(bool Mise, bool AzureAuth, bool Scholarly,
    bool Renovate,
    string[] NuGetPreparationUnits, bool GithubReleaseNativePreparation,
    SortedDictionary<string, string[]> Reasons)
{
    internal bool NuGetNativePreparation => NuGetPreparationUnits.Length != 0;
}

// Finite retained-job applicability and repository responsibility for changed coordinates.
// Native .NET/PNPM/Python/Ruby facts still own product consumption; a present coordinate
// without any responsibility or native consumer remains an explicit planning failure.
internal static partial class CiScope
{
    internal const string FamilyCatalog = "docs/governance/record-families.yaml";
    // check_repository_records.py imports this matcher; the record-control task owns it.
    internal const string RecordMatcher = "eng/scripts/repository_path_patterns.py";
    // The root HK configuration; native Pkl imports name the local modules it consumes.
    internal const string HkConfiguration = "hk.pkl";
    internal const string RenovateConfiguration = "renovate.json";
    // Every CI .NET test job runs this report after its tests.
    internal const string SkippedTestSummary = "eng/scripts/Write-SkippedTestSummary.ps1";
    private const string ModelRunner = "eng/scripts/check_workflow_delivery_models.py";
    private const string RenovateWorkflow = ".github/workflows/renovate.yml";
    private const string Azure = "src/private/app/azureauth-credprovider";
    private const string Scholarly = "src/private/lib/scholarly-publication";
    internal const string FixtureProductsRoot =
        "tests/private/app/workflow-delivery/fixtures/products";
    internal static readonly string[] ManagedControlRoots =
        ["src/private/app/workflow-delivery", "tests/private/app/workflow-delivery"];
    // Inputs of every retained job: the workflow itself and its locked tools.
    private static readonly string[] AllInputs = [".github/workflows/ci.yml",
        "eng/scripts/Bootstrap-CiControl.ps1", "eng/scripts/locked_tool_versions.py",
        "mise.toml", "mise.lock", "eng/dotnet-frameworks/mise.toml",
        "eng/dotnet-frameworks/mise.lock"];
    private static readonly string[] PythonInputs = ["pyproject.toml", "uv.lock", "uv.toml",
        ".python-version", ".config/uv/uv.toml", "conftest.py", "pytest.ini",
        "eng/scripts/sync_python_version.py", "eng/scripts/test-python.sh"];
    private static readonly string[] NuGetUnits =
        [.. ReleaseUnitCatalog.NuGetUnits.Select(unit => unit.Id)];
    private static readonly (string Id, bool Smoke, string[] Roots)[] NuGetUnitRoots =
    [.. ReleaseUnitCatalog.NuGetUnits.Select(unit =>
        (unit.Id, unit.SmokeFixture, ReleaseUnitCatalog.NuGetPreparationRoots(unit)))];
    private static readonly string[] NuGetPreparationRoots =
        [.. ManagedControlRoots, .. NuGetUnitRoots.SelectMany(unit => unit.Roots)];
    private static readonly string[] GithubReleasePreparationRoots =
        [.. ManagedControlRoots,
            .. ReleaseUnitCatalog.GithubReleaseUnits.Select(unit => unit.ProductDirectory)];
    private static readonly string[] RubyInputs = ["Gemfile", "Gemfile.lock", ".ruby-version"];

    internal static CiScopeApplicability Select(string[] changed, GitComparison comparison,
        bool full, string[] resourceInputs, IEnumerable<string>? impactedDotNetProjects = null)
    {
        string[] gems = GemRoots(comparison.Basis).Union(GemRoots(comparison.Candidate),
            StringComparer.Ordinal).ToArray();
        var reasons = new SortedDictionary<string, SortedSet<string>>(StringComparer.Ordinal)
        {
            ["validation"] = new(StringComparer.Ordinal) { "source conformance" },
            ["mise"] = new(StringComparer.Ordinal),
            ["azureauth"] = new(StringComparer.Ordinal),
            ["scholarly"] = new(StringComparer.Ordinal),
            ["renovate"] = new(StringComparer.Ordinal),
        };
        var nuget = new SortedSet<string>(full ? NuGetUnits : [], StringComparer.Ordinal);
        if (impactedDotNetProjects is not null)
        {
            var impacted = impactedDotNetProjects.ToHashSet(StringComparer.Ordinal);
            foreach (NuGetReleaseUnit unit in ReleaseUnitCatalog.NuGetUnits
                         .Where(unit => impacted.Contains(unit.ProjectPath)))
                nuget.Add(unit.Id);
        }
        bool githubRelease = full;
        foreach (string path in changed)
        {
            foreach (string job in Jobs(path, gems).Where(reasons.ContainsKey))
                reasons[job].Add(path);
            bool shared = AllInputs.Contains(path, StringComparer.Ordinal) ||
                path is "stylecop.json" or SkippedTestSummary ||
                resourceInputs.Contains(path, StringComparer.Ordinal);
            nuget.UnionWith(shared ? NuGetUnits : NuGetPreparationUnits(path));
            githubRelease |= shared || GithubReleasePreparationInput(path);
        }
        if (full)
            foreach (SortedSet<string> why in reasons.Values) why.Add("explicit full validation");
        return new(reasons["mise"].Count != 0, reasons["azureauth"].Count != 0,
            reasons["scholarly"].Count != 0, reasons["renovate"].Count != 0,
            [.. nuget], githubRelease,
            new(reasons.ToDictionary(pair => pair.Key, pair => pair.Value.ToArray()),
                StringComparer.Ordinal));
    }

    internal static async Task<ScopeCoordinate[]> OwnersAsync(GitMaterialization checkout,
        string[] changed, string[] resourceInputs,
        Func<string, CancellationToken, Task<string>> miseTasks,
        Func<string, CancellationToken, Task<string>> hkImports, CancellationToken token)
    {
        var entries = checkout.Revision.Entries.ToDictionary(entry => entry.Path,
            StringComparer.Ordinal);
        if (!changed.Any(entries.ContainsKey))
            return changed.Order(StringComparer.Ordinal).Select(path =>
                new ScopeCoordinate(path, false, null, [])).ToArray();
        string? catalog = await checkout.ReadOptionalTextAsync(FamilyCatalog, token);
        RecordTaskOwner[] tasks = RecordTasks(await miseTasks(checkout.Root, token),
            checkout.Root);
        string[] hk = checkout.Revision.Entries.Any(entry => entry.Path == HkConfiguration)
            ? HkModules(await hkImports(checkout.Root, token), checkout.Root)
            : [];
        var tooling = new ToolingConfiguration(
            await checkout.ReadOptionalTextAsync(HkConfiguration, token),
            await checkout.ReadOptionalTextAsync(RenovateConfiguration, token));
        var scripts = new List<string>();
        foreach (string path in changed.Where(path => entries.ContainsKey(path) &&
                path.EndsWith(".py", StringComparison.Ordinal)))
            if (InlineScriptMetadata(await checkout.ReadOptionalTextAsync(path, token)))
                scripts.Add(path);
        return Owners(checkout.Revision, changed, resourceInputs,
            catalog is null ? [] : Bindings(catalog), tasks, hk, tooling, [.. scripts]);
    }

    // PEP 723 inline script metadata: line 1 opens the block and a later line closes it.
    internal static bool InlineScriptMetadata(string? text)
    {
        if (text is null) return false;
        string[] lines = text.Split('\n').Select(line => line.TrimEnd('\r')).ToArray();
        return lines[0] == "# /// script" && lines.Skip(1).Contains("# ///");
    }

    internal static ScopeCoordinate[] Owners(GitRevision revision, string[] changed,
        string[] resourceInputs, (string Id, string Pattern)[] bindings,
        RecordTaskOwner[] tasks, string[] hkModules, ToolingConfiguration? tooling = null,
        string[]? inlineScripts = null)
    {
        var entries = revision.Entries.ToDictionary(entry => entry.Path, StringComparer.Ordinal);
        string[] gems = GemRoots(revision);
        string[] manifests = revision.Entries.Select(entry => entry.Path).Where(path =>
            path.EndsWith(".gemspec", StringComparison.Ordinal) ||
            path.EndsWith("/pyproject.toml", StringComparison.Ordinal))
            .Order(StringComparer.Ordinal).ToArray();
        var rows = new List<ScopeCoordinate>();
        foreach (string path in changed.Order(StringComparer.Ordinal))
        {
            if (!entries.TryGetValue(path, out GitEntry? entry))
            {
                rows.Add(new(path, false, null, []));
                continue;
            }
            var reasons = new List<ScopeResponsibility>();
            void Add(string owner, string target, string rule, params string[] sources)
            {
                string[] committed = sources.Where(Regular).Distinct(StringComparer.Ordinal)
                    .Order(StringComparer.Ordinal).ToArray();
                if (committed.Length != 0) reasons.Add(new(owner, target, rule, committed));
            }
            if (path == ".github/CODEOWNERS")
                Add("github", path, "native-codeowners-routing", path);
            if (path == ".git-blame-ignore-revs")
                Add("github", path, "native-git-blame-ignore-revs", path);
            if (RenovateInput(path))
                Add("renovate", RenovateWorkflow, "native-renovate-configuration", path);
            if (tooling is not null)
                foreach ((string source, string? text) in new[] {
                    (HkConfiguration, tooling.Hk), (RenovateConfiguration, tooling.Renovate) })
                    if (text is not null && ReferencesPath(text, path) &&
                        Regular(".github/workflows/ci.yml"))
                        Add("conformance", ".github/workflows/ci.yml#conformance",
                            "literal-tooling-reference", ".github/workflows/ci.yml", source);
            if (hkModules.Contains(path, StringComparer.Ordinal) &&
                Regular(".github/workflows/ci.yml"))
                Add("conformance", ".github/workflows/ci.yml#conformance",
                    "native-hk-configuration", ".github/workflows/ci.yml", path);
            // Fixed copies of HK step globs and exclusions (hk-scope-copies.json); the HK
            // step hk-scope-drift keeps them aligned with the evaluated hk.pkl.
            foreach (string rule in new[] { WorkflowLint, ShellLint })
                if (HkCopy(rule, path) && Regular(HkConfiguration) &&
                    Regular(".github/workflows/ci.yml"))
                    Add("conformance", ".github/workflows/ci.yml#conformance", rule,
                        ".github/workflows/ci.yml", HkConfiguration);
            if (path == "renovate.json" && Regular("pyproject.toml") &&
                Regular("tests/eng/test_python_runtime.py"))
                Add("python", "pytest:tests/eng/test_python_runtime.py",
                    "configured-python-runtime-input", "pyproject.toml",
                    "tests/eng/test_python_runtime.py");
            string[] jobs = Jobs(path, gems);
            foreach (string manifest in manifests.Where(manifest =>
                manifest.EndsWith(".gemspec", StringComparison.Ordinal)))
                if (jobs.Contains("ruby") && (AllInputs.Contains(path, StringComparer.Ordinal) ||
                    RubyInputs.Contains(path, StringComparer.Ordinal) ||
                    Under(path, Parent(manifest))))
                    Add("ruby", manifest, "retained-gem-input", manifest, "Gemfile");
            if (jobs.Contains("mise"))
                Add("mise", ".github/workflows/ci.yml#mise-lock", "retained-special-job-input",
                    "mise.toml", path);
            if (jobs.Contains("azureauth"))
                Add("azureauth", Azure, "retained-special-job-input", "dirs.proj",
                    Azure + "/python/pyproject.toml");
            if (jobs.Contains("scholarly"))
                Add("scholarly", Scholarly, "retained-special-job-input",
                    Scholarly + "/pyproject.toml", "apm.yml");
            if (jobs.Contains("renovate"))
                Add("renovate", ".github/workflows/ci.yml#renovate-compat",
                    "retained-special-job-input", ".github/workflows/ci.yml", path);
            if (DeliveryModelInput(path) != ModelChecks.None && Regular(ModelRunner))
                Add("delivery-models", ".github/workflows/ci.yml#native-preparation-tests",
                    "bounded-model-verification", ModelRunner, ".github/workflows/ci.yml");
            // Record-task scripts, and the matcher the checker imports, run under their mise
            // tasks ('uv run --script'), not as Python group targets.
            RecordTaskOwner[] recordTasks = tasks.Where(task => task.Script == path ||
                (path == RecordMatcher && task.Rule.StartsWith("record-control:",
                    StringComparison.Ordinal))).ToArray();
            // This only tells another ecosystem that a coordinate has a Python consumer.
            // The Linux Python group ignores Python-only reasons and plans natively.
            string[] python = manifests.Where(manifest =>
                manifest.EndsWith("/pyproject.toml", StringComparison.Ordinal) &&
                Under(path, Parent(manifest))).ToArray();
            bool pythonInput = python.Length != 0 || PythonResponsibility(path);
            // A standalone PEP 723 script has no Python group consumer; HK's fixed ruff copy
            // owns it instead.
            if (Under(path, ".agents/plugins") || Under(path, ".agents/skills"))
                Add("conformance", ".github/workflows/ci.yml#conformance",
                    "apm-deployment", ".github/workflows/ci.yml", "apm.lock.yaml");
            else if (recordTasks.Length == 0 && !pythonInput &&
                path.EndsWith(".py", StringComparison.Ordinal) &&
                (inlineScripts ?? []).Contains(path, StringComparer.Ordinal) &&
                LintedStandalonePython(path) && Regular(HkConfiguration) &&
                Regular(".github/workflows/ci.yml"))
                Add("conformance", ".github/workflows/ci.yml#conformance", PythonLint,
                    ".github/workflows/ci.yml", HkConfiguration);
            else if (recordTasks.Length == 0 && (pythonInput ||
                    path.EndsWith(".py", StringComparison.Ordinal)))
                Add("python", ".github/workflows/ci.yml#python-tests",
                    "native-python-caller-responsibility", ["pyproject.toml", .. python]);
            if (resourceInputs.Contains(path, StringComparer.Ordinal))
                Add("dotnet", ControlTestInputs.Project, "native-embedded-resource",
                    ControlTestInputs.Project);
            foreach ((string id, string pattern) in bindings)
                if (Matches(path, pattern))
                    Add("record-system", path, "record-binding:" + id, FamilyCatalog);
            foreach (RecordTaskOwner task in recordTasks)
                Add("record-system", path, task.Rule, "mise.toml");
            rows.Add(new(path, true, entry.Mode, reasons.Distinct()
                .OrderBy(reason => reason.Owner, StringComparer.Ordinal)
                .ThenBy(reason => reason.Target, StringComparer.Ordinal)
                .ThenBy(reason => reason.Rule, StringComparer.Ordinal).ToArray()));
        }
        return rows.ToArray();

        bool Regular(string path) => entries.TryGetValue(path, out GitEntry? item) &&
            item.ObjectType == "blob" && item.Mode is "100644" or "100755";
    }

    // Reads only bindings[].{id,state,path}. The record checker remains the catalog authority;
    // a binding-format change must update both readers.
    internal static (string Id, string Pattern)[] Bindings(string catalog)
    {
        object? document;
        try
        {
            using var reader = new StringReader(catalog);
            document = new DeserializerBuilder().Build().Deserialize<object?>(
                new MergingParser(new Parser(reader)));
        }
        catch (YamlException exception)
        { throw new InvalidDataException("Unreadable record-family catalog.", exception); }
        if (document is not IDictionary<object, object?> root ||
            !root.TryGetValue("bindings", out object? value) || value is not IList<object?> list)
            throw new InvalidDataException("The record-family catalog has no bindings.");
        var bindings = new List<(string, string)>();
        foreach (object? item in list)
        {
            if (item is not IDictionary<object, object?> binding ||
                !binding.TryGetValue("id", out object? id) || id is not string name ||
                !binding.TryGetValue("path", out object? path) || path is not string pattern)
                throw new InvalidDataException("A record binding lacks its id or path.");
            object? state = binding.TryGetValue("state", out object? raw) ? raw : "current";
            if (state is not string text)
                throw new InvalidDataException("A record binding has a non-string state.");
            // '**' outside a whole component differs between the two matchers; fail closed.
            if (pattern.Split('/').Any(part => part.Contains("**", StringComparison.Ordinal) &&
                    part != "**"))
                throw new InvalidDataException("Unsupported record binding pattern: " + pattern);
            if (text == "current") bindings.Add((name, pattern));
        }
        return bindings.ToArray();
    }

    // Matches the record checker's component-aware star globs: '*' within one component and
    // '**/' across zero or more directories (pinned by tests over every current binding).
    internal static bool Matches(string path, string pattern)
    {
        var matcher = new Matcher(StringComparison.Ordinal);
        matcher.AddInclude(pattern);
        return matcher.Match(path).HasMatches;
    }

    // Native mise task metadata identifies the record checker and regression scripts. Only
    // root-directory tasks are supported, so the script is repository-relative.
    internal static RecordTaskOwner[] RecordTasks(string json, string root)
    {
        using JsonDocument document = JsonDocument.Parse(json);
        if (document.RootElement.ValueKind != JsonValueKind.Array)
            throw new InvalidDataException("Native mise task list is not an array.");
        var owners = new List<RecordTaskOwner>();
        foreach (JsonElement task in document.RootElement.EnumerateArray())
        {
            if (task.ValueKind != JsonValueKind.Object ||
                !task.TryGetProperty("name", out JsonElement name)) continue;
            string? rule = name.GetString() switch
            {
                "//:records:check" => "record-control:repository-record-validation",
                "//:records:test" => "record-regression:records:test",
                _ => null,
            };
            if (rule is null) continue;
            if (!task.TryGetProperty("dir", out JsonElement dir) ||
                dir.ValueKind != JsonValueKind.String ||
                Path.TrimEndingDirectorySeparator(Path.GetFullPath(dir.GetString()!)) !=
                    Path.TrimEndingDirectorySeparator(Path.GetFullPath(root)))
                throw new InvalidDataException("Unsupported native record task directory: " +
                    name.GetString());
            Match command = task.TryGetProperty("run", out JsonElement run) &&
                run.ValueKind == JsonValueKind.Array && run.GetArrayLength() == 1 &&
                run[0].ValueKind == JsonValueKind.String
                ? UvScript().Match(run[0].GetString()!)
                : System.Text.RegularExpressions.Match.Empty;
            if (!command.Success)
                throw new InvalidDataException("Unsupported native record task: " +
                    name.GetString());
            ImpactPlanner.ValidatePath(command.Groups[1].Value);
            owners.Add(new(command.Groups[1].Value, rule));
        }
        return owners.ToArray();
    }

    internal static Task<string> MiseTasksAsync(string directory, CancellationToken token) =>
        NativeProcess.RunAsync("mise", directory, ["tasks", "ls", "--hidden", "--json"], token);

    // The endpoint's locked Pkl reports the root HK configuration's complete import graph.
    // '--root-dir' makes Pkl itself reject a file module outside the checkout.
    internal static Task<string> HkImportsAsync(string directory, CancellationToken token) =>
        NativeProcess.RunAsync("mise", directory, ["exec", "--locked", "pkl", "--", "pkl",
            "analyze", "imports", "--format", "json", "--root-dir", directory,
            HkConfiguration], token);

    // Repository-local modules of the native HK import graph. Remote package and standard
    // library modules are not repository coordinates. Any other or unreadable module fails.
    internal static string[] HkModules(string json, string root)
    {
        using JsonDocument document = JsonDocument.Parse(json);
        if (document.RootElement.ValueKind != JsonValueKind.Object ||
            !document.RootElement.TryGetProperty("imports", out JsonElement imports) ||
            imports.ValueKind != JsonValueKind.Object ||
            !document.RootElement.TryGetProperty("resolvedImports", out JsonElement resolved) ||
            resolved.ValueKind != JsonValueKind.Object)
            throw new InvalidDataException("Native HK imports lack their module graph.");
        var uris = new List<string>();
        foreach (JsonProperty module in imports.EnumerateObject())
        {
            uris.Add(module.Name);
            if (module.Value.ValueKind != JsonValueKind.Array)
                throw new InvalidDataException("Native HK imports are not a module list.");
            foreach (JsonElement import in module.Value.EnumerateArray())
                uris.Add(import.ValueKind == JsonValueKind.Object &&
                    import.TryGetProperty("uri", out JsonElement uri) &&
                    uri.ValueKind == JsonValueKind.String
                    ? uri.GetString()!
                    : throw new InvalidDataException("A native HK import lacks its URI."));
        }
        foreach (JsonProperty module in resolved.EnumerateObject())
            uris.Add(module.Value.ValueKind == JsonValueKind.String
                ? module.Value.GetString()!
                : throw new InvalidDataException("A resolved HK import lacks its URI."));
        string full = Path.TrimEndingDirectorySeparator(Path.GetFullPath(root));
        var paths = new SortedSet<string>(StringComparer.Ordinal);
        foreach (string text in uris)
        {
            if (!Uri.TryCreate(text, UriKind.Absolute, out Uri? uri))
                throw new InvalidDataException("Unreadable native HK module: " + text);
            if (uri.Scheme is "package" or "pkl") continue;
            if (!uri.IsFile)
                throw new InvalidDataException("Unsupported native HK module: " + text);
            string relative = Path.GetRelativePath(full, uri.LocalPath);
            if (Path.IsPathRooted(relative) || relative == ".." ||
                relative.StartsWith(".." + Path.DirectorySeparatorChar, StringComparison.Ordinal))
                throw new InvalidDataException("Native HK module is outside the checkout: " +
                    text);
            relative = relative.Replace(Path.DirectorySeparatorChar, '/');
            ImpactPlanner.ValidatePath(relative);
            paths.Add(relative);
        }
        if (!paths.Contains(HkConfiguration))
            throw new InvalidDataException("Native HK imports omit the root configuration.");
        return paths.ToArray();
    }

    // Renovate's configuration, runtime and dedicated workflow.
    private static bool RenovateInput(string path) =>
        path == RenovateConfiguration || path == RenovateWorkflow ||
        path == "eng/scripts/locked_tool_versions.py" ||
        Under(path, ".github/renovate") || Under(path, ".github/actions/setup-renovate") ||
        Under(path, "eng/renovate");

    // The compatibility gate checks NBGV-backed Python workspace versions and the uv lock.
    private static bool RenovateMetadataInput(string path) =>
        path is "global.json" or ".config/dotnet-tools.json" or "nuget.config" or
            "uv.lock" or ".python-version" or "version.json" or Azure + "/version.json" or
            "src/sample/nbgv-hatch-demo/version.json" or
            FixtureProductsRoot + "/hcoona-release-smoke-python/version.json" ||
        Name(path) is "pyproject.toml" or "uv.toml" ||
        Under(path, "src/public/lib/nbgv-python/src");

    internal static ModelChecks DeliveryModelInput(string path)
    {
        if (path is ModelRunner or "eng/scripts/tla.py" or ".github/workflows/ci.yml" or
                "mise.toml" or "mise.lock" ||
            Under(path, "src/private/app/workflow-delivery/docs/design/models") &&
                (path.EndsWith(".cfg", StringComparison.Ordinal) ||
                path.EndsWith(".tla", StringComparison.Ordinal)))
            return ModelChecks.Full;
        return !ControlInputs.InertDocument(path) &&
            DotNetInheritedInputs.Consumes(path, ManagedControlRoots)
            ? ModelChecks.Callers : ModelChecks.None;
    }

    // A complete repository-path token in committed tooling configuration: the characters
    // around it are not path characters, so 'PklProject' does not match
    // 'PklProject.deps.json' and '.editorconfig' does not match 'Steps.editorconfig_check'.
    // This records a literal reference; it does not interpret commands or prove a read.
    internal static bool ReferencesPath(string text, string path)
    {
        for (int index = text.IndexOf(path, StringComparison.Ordinal); index >= 0;
            index = text.IndexOf(path, index + 1, StringComparison.Ordinal))
        {
            int end = index + path.Length;
            if ((index == 0 || !PathCharacter(text[index - 1])) &&
                (end == text.Length || !PathCharacter(text[end])))
                return true;
        }
        return false;
    }

    private static bool PathCharacter(char value) => char.IsAsciiLetterOrDigit(value) ||
        value is '.' or '_' or '-' or '/' or '@' or '+' or '~';

    private static string[] Jobs(string path, string[] gems)
    {
        if (AllInputs.Contains(path, StringComparer.Ordinal))
            return ["mise", "azureauth", "ruby", "scholarly", "renovate"];
        var jobs = new List<string>();
        if (Name(path) is "mise.toml" or "mise.lock") jobs.Add("mise");
        // The AzureAuth artifact job runs the skipped-test summary; its Python tests do not.
        if (AzureInput(path) || path == SkippedTestSummary) jobs.Add("azureauth");
        if (RubyInputs.Contains(path, StringComparer.Ordinal) ||
            gems.Any(root => Under(path, root))) jobs.Add("ruby");
        if (Under(path, Scholarly) ||
            path.StartsWith(".agents/skills/scholarly-", StringComparison.Ordinal) ||
            path is "apm.yml" or "apm.lock.yaml") jobs.Add("scholarly");
        if (RenovateInput(path) || RenovateMetadataInput(path)) jobs.Add("renovate");
        return jobs.ToArray();
    }

    private static bool AzureInput(string path) =>
        DotNetInheritedInputs.Consumes(path, [Azure, "tests/private/app/azureauth-credprovider"]) ||
        Under(path, "eng/scripts/azureauth-credprovider") ||
        Under(path, "src/public/lib/nbgv-python") ||
        PythonInputs.Contains(path, StringComparer.Ordinal);

    // A preparation input inside exactly one unit's roots selects that unit; Workflow Delivery
    // code and inherited or otherwise shared inputs select every unit.
    private static string[] NuGetPreparationUnits(string path)
    {
        if (ControlInputs.InertDocument(path)) return [];
        if (Under(path, FixtureProductsRoot))
        {
            var smokeUnits = NuGetUnitRoots.Where(unit => unit.Smoke).ToArray();
            string[] smokeRoots = [.. smokeUnits.SelectMany(unit => unit.Roots)];
            if (!smokeRoots.Any(root => Under(path, root)))
                return DotNetInheritedInputs.Consumes(path, smokeRoots)
                    ? [.. smokeUnits.Select(unit => unit.Id)]
                    : [];
        }
        if (!DotNetInheritedInputs.Consumes(path, NuGetPreparationRoots)) return [];
        string[] owners = [.. NuGetUnitRoots
            .Where(unit => unit.Roots.Any(root => Under(path, root)))
            .Select(unit => unit.Id)];
        return owners.Length == 1 ? owners : NuGetUnits;
    }

    // The real GitHub Release recipe consumes its product and the preparation code; the
    // test fixture products are not its inputs.
    private static bool GithubReleasePreparationInput(string path) =>
        !ControlInputs.InertDocument(path) && !Under(path, FixtureProductsRoot) &&
        DotNetInheritedInputs.Consumes(path, GithubReleasePreparationRoots);

    internal const string WorkflowLint = "native-hk-workflow-lint";
    internal const string ShellLint = "native-hk-shell-lint";
    internal const string PythonLint = "native-hk-python-lint";

    private sealed record HkScopeCopy(string? Directory, string[] Suffixes, string[] Exclusions);

    // The single committed copy of the HK steps' globs and relevant exclusions.
    private static readonly Lazy<Dictionary<string, HkScopeCopy>> HkCopies = new(() =>
    {
        using Stream stream = typeof(CiScope).Assembly.GetManifestResourceStream(
            "HkScopeCopies") ?? throw new InvalidDataException("Missing HK scope copies.");
        using JsonDocument document = JsonDocument.Parse(stream);
        var copies = new Dictionary<string, HkScopeCopy>(StringComparer.Ordinal);
        foreach (JsonProperty rule in document.RootElement.GetProperty("rules")
            .EnumerateObject())
        {
            JsonElement directory = rule.Value.GetProperty("directory");
            copies.Add(rule.Name, new(directory.ValueKind == JsonValueKind.Null ? null :
                    directory.GetString(), Strings(rule.Value, "suffixes"),
                Strings(rule.Value, "exclusions")));
        }
        return copies;

        static string[] Strings(JsonElement value, string name) => value.GetProperty(name)
            .EnumerateArray().Select(item => item.GetString() ??
                throw new InvalidDataException("Invalid HK scope copy.")).ToArray();
    });

    // A path the copied HK step selects: suffix, optional direct parent and no exclusion.
    internal static bool HkCopy(string rule, string path)
    {
        HkScopeCopy copy = HkCopies.Value[rule];
        return copy.Suffixes.Any(suffix => path.EndsWith(suffix, StringComparison.Ordinal)) &&
            (copy.Directory is null || Parent(path) == copy.Directory) &&
            !copy.Exclusions.Any(pattern => Matches(path, pattern));
    }

    // Not a pytest file and selected by the copied HK ruff steps.
    internal static bool LintedStandalonePython(string path) =>
        path.Split('/')[^1] != "conftest.py" && !Under(path, "tests") &&
        HkCopy(PythonLint, path);

    // Python responsibility other than the .py suffix itself.
    private static bool PythonResponsibility(string path) =>
        AllInputs.Contains(path, StringComparer.Ordinal) ||
        PythonInputs.Contains(path, StringComparer.Ordinal) || Under(path, "tests/eng") ||
        path is "eng/scripts/release_batch_dispatch.py" or
            "eng/scripts/release_triage.py" or
            "eng/linter/TlaSanyCheck.java" or
            ".github/workflows/workflow-delivery-v3-python-release.yml" or
            ".github/workflows/workflow-delivery-v3-ruby-release.yml" or ".typos.toml" ||
        PythonRepositoryInputs.IsSupplyChainPolicyInput(path) ||
        PythonRepositoryInputs.BuddyGuardInputs.Contains(path, StringComparer.Ordinal) ||
        PythonRepositoryInputs.IsWorkflow(path) ||
        AzureInput(path);

    private static string[] GemRoots(GitRevision revision) => revision.Entries
        .Select(entry => entry.Path).Where(path => path.EndsWith(".gemspec",
            StringComparison.Ordinal)).Select(Parent).Distinct(StringComparer.Ordinal).ToArray();

    internal static string Parent(string path)
    {
        int separator = path.LastIndexOf('/');
        return separator < 0 ? "" : path[..separator];
    }

    private static string Name(string path) => path[(path.LastIndexOf('/') + 1)..];

    // A root manifest (empty directory) does not own every repository path.
    internal static bool Under(string path, string directory) => directory.Length != 0 &&
        (path == directory || path.StartsWith(directory + "/", StringComparison.Ordinal));

    [GeneratedRegex(@"^uv run --script ([A-Za-z0-9_./-]+\.py)$")]
    private static partial Regex UvScript();
}
