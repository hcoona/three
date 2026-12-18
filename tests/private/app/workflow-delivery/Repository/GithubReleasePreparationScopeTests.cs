using WorkflowDelivery.Ecosystems;
using WorkflowDelivery.Release;
using WorkflowDelivery.Repository;

namespace WorkflowDelivery.Tests.Repository;

[TestClass]
public sealed class GithubReleasePreparationScopeTests
{
    private const string Basis = "1111111111111111111111111111111111111111";
    private const string Candidate = "2222222222222222222222222222222222222222";
    private const string Product = "src/public/app/unofficial-microsoft-entra-authentication-cli/";
    private const string Readme = Product + "packaging/windows/README.md";
    private const string SuiteRoot = "tests/private/app/workflow-delivery/";
    private const string Suite = SuiteRoot + "WorkflowDelivery.Tests.csproj";
    private const string SuiteTest = SuiteRoot + "Release/GithubReleasePreparationNativeTests.cs";
    private const string Fixture = SuiteRoot + "Repository/fixtures/base.json";
    private const string Workflow = ".github/workflows/ci.yml";
    private const string Job = "github-release-native-preparation";
    private const string StrategyInteraction =
        Product + "docs/product/requirements/strategy-interaction-and-host.md";
    private const string NativeRule = "retained-release-preparation-native-input";
    private const string RecipeRule = "retained-release-preparation-input";

    [TestMethod]
    [DataRow(Product + "docs/validation/strategy.md", null)]
    [DataRow(StrategyInteraction, null)]
    [DataRow(Readme, RecipeRule)]
    [DataRow(Product + "packaging/windows/THIRD-PARTY-NOTICES.header.txt", RecipeRule)]
    [DataRow(Product + "packaging/windows/profiles/visual-studio-legacy-wam.json", RecipeRule)]
    [DataRow("COPYING", RecipeRule)]
    [DataRow("COPYING.LESSER", RecipeRule)]
    [DataRow("LICENSES/LGPL-3.0-linking-exception.txt", RecipeRule)]
    [DataRow("LICENSES/LGPL-3.0-or-later.txt", null)]
    [DataRow("companion/Producer.cs", NativeRule)]
    [DataRow("eng/only-release/linked.txt", NativeRule)]
    [DataRow("eng/only-release/resolved.txt", NativeRule)]
    [DataRow("eng/only-release/excluded.txt", null)]
    [DataRow("eng/only-release/build.props", NativeRule)]
    [DataRow("eng/native-version-input.txt", "retained-release-preparation-version-input")]
    public void ReleaseSelectionUsesCommittedRecipeAndNativeInputs(string path, string? rule)
    {
        var unit = ReleaseUnitCatalog.GithubRelease("entra-auth-unofficial");
        DotNetRevisionInputs first = Endpoint(Basis, [path], unit);
        DotNetRevisionInputs second = Endpoint(Candidate, [path], unit);
        (ScopeCoordinate[] before, ScopeCoordinate[] after, CiScopeApplicability result) =
            Select(first, second, [path]);
        Assert.AreEqual(rule is not null, result.GithubReleaseNativePreparation);
        if (rule is null)
        {
            Assert.IsEmpty(before[0].Reasons);
            Assert.IsEmpty(after[0].Reasons);
            return;
        }
        foreach (ScopeCoordinate row in before.Concat(after))
        {
            ScopeResponsibility reason = Assert.ContainsSingle(row.Reasons);
            Assert.AreEqual(unit.Declaration, reason.Target);
            Assert.AreEqual(rule, reason.Rule);
            CollectionAssert.AreEquivalent(new[] { path, unit.Declaration }, reason.Sources);
        }
        CollectionAssert.AreEquivalent(new[]
        {
            $"{path} -> {unit.Declaration} ({Basis})",
            $"{path} -> {unit.Declaration} ({Candidate})",
        }, result.Reasons[Job]);
    }

    [TestMethod]
    public void RemovedDeclarationRetainsBasisReason()
    {
        var unit = ReleaseUnitCatalog.GithubRelease("entra-auth-unofficial");
        (ScopeCoordinate[] before, ScopeCoordinate[] after, CiScopeApplicability result) =
            Select(Endpoint(Basis, [], unit), Endpoint(Candidate, []), [unit.Declaration]);

        Assert.IsTrue(result.GithubReleaseNativePreparation);
        Assert.AreEqual(unit.Declaration, Assert.ContainsSingle(before[0].Reasons).Target);
        Assert.IsFalse(after[0].Present);
        Assert.IsEmpty(after[0].Reasons);
        Assert.Contains($"({Basis})", Assert.ContainsSingle(
            result.Reasons[Job]));
    }

    [TestMethod]
    public void RenameAcrossPackagingBoundaryUsesConsumingEndpoint()
    {
        const string moved = Product + "packaging/windows/old-README.md";
        var unit = ReleaseUnitCatalog.GithubRelease("entra-auth-unofficial");
        var zip = (WindowsZipQualification)unit.Build.Qualification!;
        ReleaseUnitDeclaration oldDeclaration = unit.Source with
        {
            Builds = [unit.Build with { Qualification = zip with
            {
                RepositoryInputs = [.. zip.RepositoryInputs.Select(path =>
                    path == Readme ? moved : path)],
            } }],
        };
        GithubReleaseUnit oldUnit = ReleaseUnitCatalog.ToGithubRelease(oldDeclaration);
        (ScopeCoordinate[] before, ScopeCoordinate[] after, CiScopeApplicability result) =
            Select(Endpoint(Basis, [], oldUnit), Endpoint(Candidate, [], unit), [moved, Readme]);

        Assert.IsTrue(result.GithubReleaseNativePreparation);
        Assert.AreEqual(RecipeRule, Assert.ContainsSingle(before[0].Reasons).Rule);
        Assert.IsEmpty(before[1].Reasons);
        Assert.IsEmpty(after[0].Reasons);
        Assert.AreEqual(RecipeRule, Assert.ContainsSingle(after[1].Reasons).Rule);
        CollectionAssert.AreEquivalent(new[] { $"{moved} -> {unit.Declaration} ({Basis})",
            $"{Readme} -> {unit.Declaration} ({Candidate})" },
            result.Reasons[Job]);
    }

    [TestMethod]
    [DataRow(SuiteTest, "retained-release-preparation-job-input")]
    [DataRow(Fixture, "retained-release-preparation-suite-input")]
    [DataRow(Workflow, "retained-release-preparation-job-input")]
    [DataRow("eng/native-resource.json", "retained-release-preparation-job-input")]
    [DataRow(SuiteRoot + "fixtures/products/unconsumed/Program.cs", null)]
    public void PreparationUsesItsSuiteAndConsumedFixture(string path, string? rule)
    {
        DotNetRevisionInputs first = Endpoint(Basis, [path, Suite, Workflow]);
        DotNetRevisionInputs second = Endpoint(Candidate, [path, Suite, Workflow]);
        (_, ScopeCoordinate[] after, CiScopeApplicability result) = Select(first, second, [path]);
        Assert.AreEqual(rule is not null, result.GithubReleaseNativePreparation);
        if (rule is null) Assert.IsEmpty(after[0].Reasons);
        else Assert.AreEqual(rule, Assert.ContainsSingle(after[0].Reasons).Rule);
    }

    [TestMethod]
    public void PortableArchiveSelectsBothKindsOfCommittedPayload()
    {
        GithubReleaseUnit portable = ReleaseUnitCatalog.GithubRelease("cf-ddns-updater");
        string payload = portable.ProductDirectory + "/" + portable.Portable!.Payload[0];
        string linuxPayload = portable.ProductDirectory + "/" + portable.Portable.LinuxPayload[0];
        (_, ScopeCoordinate[] after, CiScopeApplicability result) = Select(
            Endpoint(Basis, [], portable), Endpoint(Candidate, [], portable),
            [payload, linuxPayload]);

        Assert.IsTrue(result.GithubReleaseNativePreparation);
        foreach (ScopeCoordinate row in after)
            Assert.AreEqual(RecipeRule, Assert.ContainsSingle(row.Reasons).Rule);
    }

    [TestMethod]
    public void BridgeWslVariantUsesEachEndpointsDeclaredConsumer()
    {
        GithubReleaseUnit current = ReleaseUnitCatalog.GithubRelease("dev-credential-bridge");
        var legacy = current.Bundle! with { Consumer = "dev-credential-bridge-v1" };
        GithubReleaseUnit basis = ReleaseUnitCatalog.ToGithubRelease(current.Source with
        {
            Builds = [current.Build with { Qualification = legacy }],
        });

        Assert.AreEqual(new DotNetReleaseVariant("", null, RestoreConfigFile: "nuget.config"),
            GithubReleasePreparationScope.Variant(basis, "linux-x64"));
        Assert.AreEqual(new DotNetReleaseVariant("linux-x64", null, true, "nuget.config", true),
            GithubReleasePreparationScope.Variant(current, "linux-x64"));
        Assert.AreEqual(GithubReleasePreparationScope.Variant(basis, "win-x64"),
            GithubReleasePreparationScope.Variant(current, "win-x64"));
    }

    [TestMethod]
    public void BridgeSelectionIncludesAllProjectsAndPackageInputs()
    {
        GithubReleaseUnit unit = ReleaseUnitCatalog.GithubRelease("dev-credential-bridge");
        string[] paths =
        [
            "DevCredentialBridge/DevCredentialBridge.csproj",
            "CredentialProvider.DevCredentialBridge/CredentialProvider.DevCredentialBridge.csproj",
            "DevCredentialBridge.Keyring/DevCredentialBridge.Keyring.csproj",
            "DevCredentialBridge.Run/DevCredentialBridge.Run.csproj",
            "packaging/windows/package.ps1", "python/verify_windows_bundle.py",
            "packaging/wsl/stage.ps1", "packaging/stage-native.ps1", "docs/wsl-bundle.md",
            "docs/windows-bundle.md", "python/dev_credential_bridge_keyring.py",
        ];
        string[] changes = [.. paths.Select(path => unit.ProductDirectory + "/" + path),
            "COPYING", unit.Declaration];
        (_, ScopeCoordinate[] after, CiScopeApplicability result) = Select(
            Endpoint(Basis, []), Endpoint(Candidate, [], unit), changes);
        Assert.IsTrue(result.GithubReleaseNativePreparation);
        foreach (ScopeCoordinate row in after)
        {
            ScopeResponsibility reason = Assert.ContainsSingle(row.Reasons, row.Path);
            Assert.AreEqual(unit.Declaration, reason.Target, row.Path);
            Assert.AreEqual(RecipeRule, reason.Rule, row.Path);
        }
    }

    [TestMethod]
    public void UnknownApplicableReleaseRecipeFailsScope()
    {
        GithubReleaseUnit unit = ReleaseUnitCatalog.GithubRelease("entra-auth-unofficial");
        DotNetRevisionInputs endpoint = Endpoint(Basis, [], unit) with
        {
            Units = [unit.Source with { Builds = [unit.Build with
                { Definition = "dotnet/github-release-windows-zip-v99" }] }],
        };
        InvalidDataException error = Assert.ThrowsExactly<InvalidDataException>(() =>
            GithubReleasePreparationScope.Units(endpoint));
        Assert.Contains(unit.Declaration, error.Message);
    }

    [TestMethod]
    public void UnknownArchiveRecipeWithoutQualificationFailsScope()
    {
        const string declaration = Product + "workflow-delivery.release-unit.yml";
        ReleaseUnitDeclaration unit = ReleaseUnitDeclarationReader.Read("""
            schema: workflow-delivery/v3/release-unit
            release-unit: archive
            builds:
              - id: portable
                definition: dotnet/unknown-archive-v1
                entry-point: Cli/Hcoona.EntraAuthUnofficial.Cli.csproj
                outputs:
                  - { id: win-x64, role: portable-package, kind: portable-zip }
            """, declaration);
        DotNetRevisionInputs endpoint = Endpoint(Basis, [declaration]) with { Units = [unit] };

        InvalidDataException error = Assert.ThrowsExactly<InvalidDataException>(() =>
            GithubReleasePreparationScope.Units(endpoint));
        Assert.Contains(declaration, error.Message);
    }

    [TestMethod]
    public void FullScopeEnablesPreparationWithoutChangedInputs()
    {
        GitRevision revision = Endpoint(Basis, []).Revision;
        CiScopeApplicability result = CiScope.Select([], new(revision, revision, []), true);
        Assert.IsTrue(result.GithubReleaseNativePreparation);
        Assert.Contains("explicit full validation", result.Reasons[Job]);
    }

    private static DotNetRevisionInputs Endpoint(string commit, string[] paths,
        GithubReleaseUnit? unit = null)
    {
        paths = unit is null ? paths :
            [.. paths, unit.Declaration, .. (unit.IsPortable
                ? PortableArchivePreparation.InputsFor(unit)
                : GithubReleasePreparation.InputsFor(unit))];
        var revision = new GitRevision(commit, paths.Distinct(StringComparer.Ordinal)
            .Select(path => new GitEntry(path, "100644", "blob")).ToArray());
        string root = Path.GetFullPath(Path.GetTempPath());
        var suite = new DotNetNodeIdentity(Path.Combine(root, Suite), new(StringComparer.Ordinal)
        {
            ["Configuration"] = "Debug",
            ["ContinuousIntegrationBuild"] = "true",
            ["RestoreLockedMode"] = "true",
        });
        var graph = new DotNetGraphResponse(commit, root, Path.Combine(root, "dirs.proj"),
            [], [], []);
        var node = new DotNetGraphNode(suite, false, new("Debug", "net11.0", ""), "", "",
            [], "MTP");
        return new(revision, graph, [new(Suite, node, [])],
            [Input(Fixture, "EmbeddedResource"), Input(SuiteRoot + "other.md", "None")],
            [], new Dictionary<string, QualitySelection?>(), [], unit is null ? [] : [unit.Source]);

        DotNetBoundInput Input(string path, string role) => new(path, new(Path.Combine(root, path),
            role, "Evaluation", suite));
    }

    private static ILookup<string, ScopeResponsibility> Inputs(DotNetRevisionInputs endpoint)
    {
        return GithubReleasePreparationScope.Project(endpoint, ["eng/native-resource.json"],
            GithubReleasePreparationScope.Units(endpoint).Select(unit =>
            {
                var version = new NbgvInputs(endpoint.Revision.Commit, unit.ProductDirectory,
                    [], ["eng/native-version-input.txt"]);
                var identity = new DotNetNodeIdentity("entry", []);
                DotNetBoundInput[] inputs =
                [
                    Input("companion/Producer.cs", "Compile"),
                    Input("eng/only-release/linked.txt", "None", true),
                    Input("eng/only-release/resolved.txt", "ResolvedFileToPublish", true),
                    Input("eng/only-release/excluded.txt", "ResolvedFileToPublish"),
                    Input("eng/only-release/build.props", "Import"),
                    Input(Product + "docs/validation/strategy.md", "None"),
                    Input(StrategyInteraction, "None"),
                ];
                var build = new DotNetEndpointFacts(endpoint.Revision, endpoint.Graph, [],
                    inputs, []);
                return (unit, version, new[] { build });

                DotNetBoundInput Input(string path, string role, bool copied = false) =>
                    new(path, new(path, role, "Evaluation", identity, Copied: copied));
            }).ToArray());
    }

    private static (ScopeCoordinate[] Basis, ScopeCoordinate[] Candidate,
        CiScopeApplicability Applicability) Select(DotNetRevisionInputs basis,
        DotNetRevisionInputs candidate, string[] changed)
    {
        ScopeCoordinate[] first = Rows(basis);
        ScopeCoordinate[] second = Rows(candidate);
        return (first, second, CiScope.Select(changed,
            new(basis.Revision, candidate.Revision, changed), false, first, second));

        ScopeCoordinate[] Rows(DotNetRevisionInputs endpoint) =>
            GithubReleasePreparationScope.Attach(changed.Select(path =>
            {
                bool present = endpoint.Revision.Entries.Any(entry => entry.Path == path);
                return new ScopeCoordinate(path, present, present ? "100644" : null, []);
            }).ToArray(), Inputs(endpoint));
    }
}
