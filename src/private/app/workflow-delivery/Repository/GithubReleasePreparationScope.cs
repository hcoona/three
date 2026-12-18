using WorkflowDelivery.Ecosystems;
using WorkflowDelivery.Release;

namespace WorkflowDelivery.Repository;

internal static class GithubReleasePreparationScope
{
    internal const string Owner = "github-release";
    private const string Workflow = ".github/workflows/ci.yml";
    private const string Job = Workflow + "#github-release-native-preparation";
    private const string SuiteRoot = "tests/private/app/workflow-delivery/";
    private const string SuiteProject = SuiteRoot + "WorkflowDelivery.Tests.csproj";
    private const string SuiteTest = SuiteRoot + "Release/GithubReleasePreparationNativeTests.cs";

    internal static async Task<ILookup<string, ScopeResponsibility>> ReadAsync(
        GitMaterialization checkout, DotNetRevisionInputs inputs, DotNetReadFiles files,
        string[] resourceInputs, CancellationToken token)
    {
        if (checkout.Revision.Commit != inputs.Revision.Commit)
            throw new InvalidDataException("GitHub Release inputs have a different endpoint.");
        GithubReleaseUnit[] units = Units(inputs);
        var recipes = new List<(GithubReleaseUnit Unit, NbgvInputs Version,
            DotNetEndpointFacts[] Builds)>();
        int index = 0;
        foreach (GithubReleaseUnit unit in units)
        {
            string[] rids = unit.IsPortable ? unit.DeclaredPortableRids : ["win-x64"];
            var variants = (from entry in DotNetReleaseUnits.Entries(unit.Source, unit.Build)
                            from rid in rids
                            select (entry, rid)).ToArray();
            var builds = new DotNetEndpointFacts[variants.Length];
            int first = index;
            index += variants.Length;
            await Parallel.ForEachAsync(Enumerable.Range(0, variants.Length), new ParallelOptions
            {
                CancellationToken = token,
                MaxDegreeOfParallelism = 2,
            }, async (variant, cancellation) =>
            {
                (string entry, string rid) = variants[variant];
                string suffix = ".release-" + (first + variant);
                var reader = new DotNetRepositoryReader(checkout, files with
                {
                    Wrapper = files.Wrapper + suffix + ".proj",
                    Request = files.Request + suffix,
                    Response = files.Response + suffix,
                }, entryProject: entry, release: Variant(unit, rid));
                builds[variant] = await reader.ReadEndpointAsync(cancellation);
            });
            NbgvInputs version = new NbgvInputReader(checkout.Root).Read(inputs.Revision,
                unit.ProductDirectory.Length == 0 ? "." : unit.ProductDirectory, token);
            recipes.Add((unit, version, builds));
        }
        return Project(inputs, resourceInputs, recipes);
    }

    internal static DotNetReleaseVariant Variant(GithubReleaseUnit unit, string rid)
    {
        // The basis may predate Native AOT and have no linux-x64 lock target.
        if (unit.Bundle?.Consumer == "dev-credential-bridge-v1" && rid == "linux-x64")
            return new("", null, RestoreConfigFile: "nuget.config");

        bool bundle = unit.Bundle is not null;
        return new(rid, unit.Portable is null ? null : unit.ProductDirectory,
            UseExplicitRuntime: bundle ||
                unit.Build.Definition == GithubReleaseUnit.BuildDefinition,
            RestoreConfigFile: unit.WindowsZip is null && unit.Bundle is null
                ? null : "nuget.config", SelfContained: bundle);
    }

    internal static GithubReleaseUnit[] Units(DotNetRevisionInputs inputs)
    {
        var units = new List<GithubReleaseUnit>();
        foreach (ReleaseUnitDeclaration unit in inputs.Units)
        {
            if (unit.Builds.Any(build =>
                build.Definition.StartsWith("dotnet/github-release-", StringComparison.Ordinal) &&
                !GithubReleaseUnit.IsDefinition(build.Definition) ||
                build.Qualification is (null or InventoryQualification) &&
                build.Outputs.Any(output =>
                    output.Kind is "inno-installer" or "portable-zip" or "portable-tar-gz")))
                throw new InvalidDataException("Unresolved GitHub Release recipe: " +
                    unit.SourcePath);
            if (unit.Builds.Any(build => GithubReleaseUnit.IsDefinition(build.Definition)))
                units.Add(ReleaseUnitCatalog.ToGithubRelease(unit));
        }
        return [.. units.OrderBy(unit => unit.Declaration, StringComparer.Ordinal)];
    }

    internal static ILookup<string, ScopeResponsibility> Project(
        DotNetRevisionInputs inputs, string[] resourceInputs,
        IReadOnlyList<(GithubReleaseUnit Unit, NbgvInputs Version, DotNetEndpointFacts[] Builds)>
            recipes)
    {
        var entries = inputs.Revision.Entries.ToDictionary(entry => entry.Path,
            StringComparer.Ordinal);
        bool Regular(string path) => entries.TryGetValue(path, out GitEntry? entry) &&
            entry.ObjectType == "blob" && entry.Mode is "100644" or "100755";
        var reasons = new List<(string Path, ScopeResponsibility Reason)>();
        void Add(string path, string target, string rule, string source)
        {
            if (!Regular(path) || !Regular(source)) return;
            reasons.Add((path, new(Owner, target, rule, path == source ? [path] :
                [.. new[] { path, source }.Order(StringComparer.Ordinal)])));
        }
        void Require(string path, GithubReleaseUnit unit)
        {
            if (!Regular(path))
                throw new InvalidDataException($"Unresolved GitHub Release input: " +
                    $"{unit.Declaration}: {path}");
            Add(path, unit.Declaration, "retained-release-preparation-input", unit.Declaration);
        }

        foreach (string path in CiScope.AllInputs.Concat(resourceInputs).Concat(
                     ["stylecop.json", CiScope.SkippedTestSummary, SuiteProject, SuiteTest])
                 .Distinct(StringComparer.Ordinal))
            Add(path, Job, "retained-release-preparation-job-input",
                Regular(Workflow) ? Workflow : path);
        if (Regular(SuiteProject))
        {
            // The workflow builds the entire test project. Its explicit build items (including
            // embedded fixtures) are inputs even when they are outside the test directory.
            var suite = inputs.Nodes.Where(node => node.Project == SuiteProject)
                .Select(node => DotNetRepositoryReader.Key(node.Native.Identity))
                .ToHashSet(new DotNetRepositoryReader.NativeIdentityComparer());
            foreach (string path in Consumed(inputs.Inputs.Where(input => suite.Contains(
                         DotNetRepositoryReader.Key(input.Native.Consumer)))))
                Add(path, Job, "retained-release-preparation-suite-input", SuiteProject);
        }
        foreach (ControlSourceInput control in ControlInputs.Read(inputs, false)?.Sources ?? [])
            if (!ControlInputs.InertDocument(control.Path))
                Add(control.Path, Job, "retained-release-preparation-control-input",
                    NodeGroupReader.ControlProject);

        foreach ((GithubReleaseUnit unit, NbgvInputs version, DotNetEndpointFacts[] builds)
                 in recipes)
        {
            Require(unit.Declaration, unit);
            foreach (string path in (unit.IsPortable
                         ? PortableArchivePreparation.InputsFor(unit)
                         : GithubReleasePreparation.InputsFor(unit))
                     .Distinct(StringComparer.Ordinal))
                Require(path, unit);

            if (unit.WindowsZip is not null || unit.Bundle is not null)
                Add(unit.ProductDirectory + "/CHANGELOG.md", unit.Declaration,
                    "retained-release-preparation-input", unit.Declaration);
            if (unit.Build.Definition == GithubReleaseUnit.BuildDefinition)
                foreach (string path in GithubReleasePreparation.OptionalInstallerInputs)
                    Add(unit.ProductDirectory + "/" + path, unit.Declaration,
                        "retained-release-preparation-input", unit.Declaration);
            foreach (string path in builds.SelectMany(build => Consumed(build.Inputs))
                         .Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal))
                Add(path, unit.Declaration, "retained-release-preparation-native-input",
                    unit.Declaration);
            foreach (string path in builds.SelectMany(build =>
                         build.Versions.SelectMany(scope => scope.Paths)).Concat(version.Paths)
                         .Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal))
                Add(path, unit.Declaration, "retained-release-preparation-version-input",
                    unit.Declaration);
        }
        return reasons.GroupBy(reason => (reason.Path, reason.Reason.Target, reason.Reason.Rule))
            .Select(group => group.First()).ToLookup(item => item.Path, item => item.Reason,
                StringComparer.Ordinal);
    }

    private static IEnumerable<string> Consumed(IEnumerable<DotNetBoundInput> inputs) =>
        inputs.Where(input => input.Path is not null &&
            (input.Native.Role is not ("None" or "ResolvedFileToPublish") || input.Native.Copied))
            .Select(input => input.Path!);

    internal static ScopeCoordinate[] Attach(ScopeCoordinate[] rows,
        ILookup<string, ScopeResponsibility> inputs) => rows.Select(row => row.Present ? row with
        {
            Reasons = [.. row.Reasons, .. inputs[row.Path]],
        } : row).ToArray();
}
