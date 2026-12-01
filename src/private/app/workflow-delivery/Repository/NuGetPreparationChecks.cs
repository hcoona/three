using WorkflowDelivery.CI;
using WorkflowDelivery.CI.Callers;
using WorkflowDelivery.Ecosystems;

namespace WorkflowDelivery.Repository;

// Expand the adopted Windows subset from the release declarations at this Git endpoint.
// This includes fixture units outside the solution and product files that MSBuild does
// not compile, such as notices, package readmes, and companion generator sources.
internal static class NuGetPreparationChecks
{
    internal const string Producer = "nuget-native-preparation-windows";

    internal static async Task<RegisteredVerification[]> BindAsync(GitMaterialization checkout,
        IEnumerable<ReleaseUnitDeclaration> declarations, DotNetRevisionInputs inputs,
        CancellationToken token)
    {
        var result = new List<RegisteredVerification>();
        string[] files = [.. checkout.Revision.Entries.Where(entry => entry.ObjectType == "blob")
            .Select(entry => entry.Path)];
        foreach (ReleaseUnitDeclaration declaration in declarations.Where(unit =>
            unit.Builds is [{ Definition: DotNetPackageChecks.Definition }]))
        {
            string project = ReleaseUnitCatalog.NormalizeRelativePath(
                ReleaseUnitCatalog.ParentDirectory(declaration.SourcePath) + "/" +
                declaration.Builds[0].EntryPoint);
            string manifest = await checkout.ReadOptionalTextAsync(project, token) ??
                throw new InvalidDataException("Missing NuGet preparation project: " + project);
            NuGetReleaseUnit unit = ReleaseUnitCatalog.ToNuGet(declaration,
                new Dictionary<string, string>(StringComparer.Ordinal) { [project] = manifest });
            result.Add(Register(unit, files, inputs.Quality.ContainsKey(project)));
        }
        return [.. result];
    }

    internal static RegisteredVerification Register(NuGetReleaseUnit unit, string[] files,
        bool hasNativeProject)
    {
        string[] roots = ReleaseUnitCatalog.NuGetPreparationRoots(unit);
        var extra = new SortedSet<string>(roots, StringComparer.Ordinal);
        foreach (string path in files)
        {
            if (DotNetGroupReader.CallerSources.Contains(path, StringComparer.Ordinal) ||
                path == "stylecop.json" || (DotNetInheritedInputs.Consumes(path, roots) &&
                    !roots.Any(root => path.StartsWith(root + "/", StringComparison.Ordinal))))
                extra.Add(path);
        }
        const string driver = ControlTestInputs.Project;
        var filter = $"TestCategory={DotNetCiCaller.NuGetPreparationCategory}&" +
            $"TestCategory={DotNetCiCaller.NuGetUnitCategory}{unit.Id}";
        var subset = new NativeTestSubset(driver, filter, unit.SmokeFixture ? 2 : 1,
            unit.SmokeFixture ? unit.ProjectPath : null);
        string[] outputs = unit.SmokeFixture
            ? [NativeTestSubset.Report, NativeTestSubset.TestBinlog, NativeTestSubset.RestoreBinlog]
            : [NativeTestSubset.Report, NativeTestSubset.TestBinlog];
        return new(new(driver, "NuGetNativePreparation", unit.Id), "windows-latest", true, [],
            hasNativeProject ? [driver, unit.ProjectPath] : [driver],
            new(VerificationKind.NativeTestSubset, Producer, null, null, [.. extra], [],
                outputs, NativeTest: subset));
    }
}
