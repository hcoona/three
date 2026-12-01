using System.Text.Json;
using System.Text.Json.Nodes;
using WorkflowDelivery.CI;
using WorkflowDelivery.Repository;

namespace WorkflowDelivery.Tests.Repository;

[TestClass]
public sealed class VerificationPresetReaderTests(TestContext context)
{
    private const string Preset = "dotnet/formal-v1";
    private const string Catalog =
        "src/private/app/workflow-delivery/Repository/verification-presets/" + Preset + ".json";
    private const string Selection = "product/workflow-delivery.quality.yml";
    private const string Shared = "models/Common.tla";
    private const string Capture = "drivers/Capture.cs";
    private const string BuildInput = "product/Directory.Build.props";
    private const string A = "product/A.csproj";
    private const string B = "product/B.csproj";
    private static readonly string[] ReplayCases = ["positive", "incomplete"];
    private static readonly CheckKey Replay = new(A, "replay", "linux");
    private static readonly CheckKey Alloy = new(A, "bounds", "linux");
    private static readonly CheckKey Tlc = new(B, "model", "linux");

    private const string Registration = """
        {
          "nativePreset": null,
          "checks": [
            {
              "key": { "target": "product/A.csproj", "check": "replay", "variant": "linux" },
              "runner": "ubuntu-latest", "required": false, "prerequisites": [],
              "nativeProjects": ["product/A.csproj"],
              "operation": {
                "kind": "BoundaryTraceReplay", "producer": "capture", "module": "models/Replay.tla",
                "configuration": "models/Replay.cfg", "inputs": ["models/Common.tla"],
                "expectedCases": ["positive", "incomplete"], "outputs": ["traces.json"],
                "driver": {
                  "runtime": "dotnet", "entryPoint": "drivers/Capture.cs",
                  "subset": "ReplayCases", "minimumCases": 2
                }
              }
            },
            {
              "key": { "target": "product/A.csproj", "check": "bounds", "variant": "linux" },
              "runner": "ubuntu-latest", "required": true, "prerequisites": [],
              "nativeProjects": [],
              "operation": {
                "kind": "ModelCheck", "producer": "models", "module": "models/Bounds.als",
                "configuration": null, "inputs": ["models/Shared.als"],
                "expectedCases": ["expect-zero", "expect-one"], "outputs": ["alloy.json"]
              }
            },
            {
              "key": { "target": "product/B.csproj", "check": "model", "variant": "linux" },
              "runner": "ubuntu-latest", "required": true, "prerequisites": [],
              "nativeProjects": [],
              "operation": {
                "kind": "ModelCheck", "producer": "models", "module": "models/Check.tla",
                "configuration": "models/Check.cfg", "inputs": ["models/Common.tla"],
                "expectedCases": ["positive"], "outputs": ["tlc.json"]
              }
            }
          ]
        }
        """;

    [TestMethod]
    public async Task DotNetEndpointPlansEachModelConsumerAndItsExactLockedTools()
    {
        using var fixture = await EndpointAsync();
        DotNetRevisionInputs endpoint = await BindAsync(fixture);

        CheckKey[] tlcChecks = [Tlc, Replay];
        CheckKey[] all = [Tlc, Alloy, Replay];
        foreach ((string path, CheckKey[] expected) in new (string, CheckKey[])[] {
            (Shared, tlcChecks), ("eng/scripts/tla.py", tlcChecks), ("models/Check.cfg", [Tlc]),
            ("eng/scripts/alloy.py", [Alloy]), ("models/Shared.als", [Alloy]),
            ("mise.toml", all), ("mise.lock", all), ("eng/scripts/locked_tool_versions.py", all),
            (Capture, [Replay]),
        })
        {
            CiPlan selected = Plan(endpoint, path);
            CollectionAssert.AreEquivalent(expected,
                selected.Checks.Select(item => item.Work.Key).ToArray(), path);
            foreach (PlannedCheck item in selected.Checks)
            {
                CheckSpec work = item.Work;
                Assert.AreEqual("ubuntu-latest", work.Runner);
                Assert.AreEqual(work.Key != Replay, work.Required);
                Assert.AreEqual(Preset, Assert.ContainsSingle(item.QualityPresets));
                Assert.AreEqual(new SelectionReason(path, endpoint.Revision.Commit,
                    work.Key.Target), Assert.ContainsSingle(item.Reasons), path);
                var tools = new Dictionary<string, string> { ["java"] = Java };
                if (work.Key == Alloy) tools.Add("alloy", "6.2.0");
                else tools.Add("tlaplus", "1.7.4");
                if (work.Key == Replay)
                    tools.Add("dotnet", RepositoryToolSelection.DotNetSdkVersion);
                CollectionAssert.AreEquivalent(tools.ToArray(), work.Dimensions.ToArray(), path);
            }
        }

        CiPlan driver = Plan(endpoint, Capture);
        CiPlan transferred = JsonSerializer.Deserialize(JsonSerializer.Serialize(driver,
            TransferJson.Default.CiPlan), TransferJson.Default.CiPlan)!;
        VerificationOperation replay = Assert.ContainsSingle(transferred.Checks).Work.Verification!;
        Assert.AreEqual(VerificationKind.BoundaryTraceReplay, replay.Kind);
        Assert.AreEqual("capture", replay.Producer);
        Assert.AreEqual("models/Replay.tla", replay.Module);
        Assert.AreEqual("models/Replay.cfg", replay.Configuration);
        Assert.AreEqual(Shared, Assert.ContainsSingle(replay.Inputs));
        CollectionAssert.AreEqual(ReplayCases, replay.ExpectedCases);
        Assert.AreEqual("traces.json", Assert.ContainsSingle(replay.Outputs));
        Assert.AreEqual(new VerificationDriver("dotnet", Capture, "ReplayCases", 2), replay.Driver);
    }

    [TestMethod]
    public async Task DeclaredModelDirectorySelectsExactFilesAtEachRevision()
    {
        const string directory = "models/dependencies";
        const string nested = directory + "/nested/Common.tla";
        const string deleted = directory + "/Deleted.tla";
        const string previous = directory + "/old/Module.tla";
        const string renamed = directory + "/new/Module.tla";
        const string sibling = "models/dependencies-old/Unrelated.tla";
        using var fixture = await EndpointAsync();
        await fixture.Repo.SetAsync(Catalog, Registration.Replace(Shared, directory,
            StringComparison.Ordinal));
        await fixture.Repo.SetAsync(nested, "original common module");
        await fixture.Repo.SetAsync(deleted, "retired module");
        await fixture.Repo.SetAsync(previous, "moved module");
        await fixture.Repo.SetAsync(sibling, "unrelated module");
        await fixture.CommitAsync();
        DotNetRevisionInputs basis = await BindAsync(fixture);

        await fixture.Repo.SetAsync(nested, "updated common module");
        await fixture.Repo.RemoveAsync(previous);
        await fixture.Repo.SetAsync(renamed, "moved module");
        await fixture.Repo.RemoveAsync(deleted);
        await fixture.Repo.SetAsync(sibling, "changed unrelated module");
        await fixture.CommitAsync();
        DotNetRevisionInputs candidate = await BindAsync(fixture);
        GitComparison comparison = await new GitReader(fixture.Root).CompareAsync(
            basis.Revision.Commit, candidate.Revision.Commit, context.CancellationToken);
        CiPlan plan = PlanChanges(comparison.ChangedPaths);

        string[] changes = [nested, deleted, previous, renamed, sibling];
        CollectionAssert.AreEquivalent(changes, comparison.ChangedPaths);
        CollectionAssert.AreEquivalent(new[] { Replay, Tlc }, plan.Checks
            .Select(check => check.Work.Key).ToArray());
        foreach (PlannedCheck check in plan.Checks)
        {
            string owner = check.Work.Key.Target;
            SelectionReason[] expected = [new(nested, basis.Revision.Commit, owner),
                new(nested, candidate.Revision.Commit, owner),
                new(previous, basis.Revision.Commit, owner),
                new(renamed, candidate.Revision.Commit, owner),
                new(deleted, basis.Revision.Commit, owner)];
            CollectionAssert.AreEquivalent(expected, check.Reasons);
        }
        Assert.IsEmpty(PlanChanges([sibling]).Checks);

        CiPlan PlanChanges(string[] paths) => DotNetFactsAssembler.Complete(
            DotNetFactsAssembler.Select(basis, candidate, paths, false, [sibling], [sibling]),
            context.CancellationToken);
    }

    [TestMethod]
    [DataRow("models/Replay.tla")]
    [DataRow("models/Replay.cfg")]
    [DataRow(Capture)]
    [DataRow("eng/scripts/tla.py")]
    [DataRow("mise.lock")]
    public async Task VerificationEntryPointsAndToolsMustRemainRegularFiles(string path)
    {
        using var fixture = await EndpointAsync();
        await fixture.Repo.RemoveAsync(path);
        await fixture.Repo.SetAsync(path + "/child");
        await fixture.CommitAsync();

        InvalidDataException failure = await Assert.ThrowsExactlyAsync<InvalidDataException>(
            () => BindAsync(fixture));
        Assert.Contains(path, failure.Message);
    }

    [TestMethod]
    [DataRow(false)]
    [DataRow(true)]
    public async Task MissingOrUnusableModelDirectoryBlocksEvenAnUnrelatedChange(bool hasLink)
    {
        const string directory = "models/imports";
        using var fixture = await EndpointAsync();
        await fixture.Repo.SetAsync(Catalog, Registration.Replace(Shared, directory,
            StringComparison.Ordinal));
        await fixture.Repo.SetAsync(directory + "-sibling/Regular.tla");
        if (hasLink)
        {
            await fixture.Repo.SetAsync(directory + "/Regular.tla");
            await fixture.Repo.SetAsync(directory + "/nested/Linked.tla", "../../Check.tla",
                "120000");
        }
        await fixture.CommitAsync();

        InvalidDataException failure = await Assert.ThrowsExactlyAsync<InvalidDataException>(
            async () => { _ = Plan(await BindAsync(fixture), "docs/guide.md"); });
        Assert.Contains(directory, failure.Message);
    }

    [TestMethod]
    public async Task NativeDependencyImportSelectsReplayAndPreservesOrdinaryDotNetBuilds()
    {
        using var fixture = await EndpointAsync();
        DotNetRevisionInputs endpoint = await BindAsync(fixture);
        CiPlan plan = Plan(endpoint, BuildInput);

        PlannedCheck replay = Assert.ContainsSingle(plan.Checks.Where(item =>
            item.Work.Verification is not null));
        Assert.AreEqual(Replay, replay.Work.Key);
        Assert.AreEqual(new SelectionReason(BuildInput, endpoint.Revision.Commit, B),
            Assert.ContainsSingle(replay.Reasons));
        CollectionAssert.AreEquivalent(new[] { A, A, B }, plan.Checks.Where(item =>
            item.Work.Key.Check == DotNetChecks.Build && item.Work.Required)
            .Select(item => item.Work.Key.Target).ToArray());
    }

    [TestMethod]
    public async Task DriverOnlyEditHydratesExactlyItsNativeBuildPrerequisite()
    {
        using var fixture = await EndpointAsync();
        var native = new CheckKey(A, DotNetChecks.Build,
            DotNetRepositoryReader.Key(fixture.Identity(A, "net10.0")).Globals);
        JsonNode registration = JsonNode.Parse(Registration)!;
        JsonNode replayEntry = registration["checks"]![0]!;
        replayEntry["runner"] = "windows-latest";
        replayEntry["operation"]!["producer"] = "verification-windows";
        replayEntry["prerequisites"]!.AsArray().Add(new JsonObject
        {
            ["target"] = native.Target,
            ["check"] = native.Check,
            ["variant"] = native.Variant,
        });
        await fixture.Repo.SetAsync(Catalog, registration.ToJsonString());
        await fixture.CommitAsync();
        DotNetRevisionInputs endpoint = await BindAsync(fixture);

        CiPlan plan = Plan(endpoint, Capture);

        CollectionAssert.AreEquivalent(new[] { Replay, native },
            plan.Checks.Select(item => item.Work.Key).ToArray());
        Assert.AreEqual(native, Assert.ContainsSingle(plan.Checks.Single(item =>
            item.Work.Key == Replay).Work.Prerequisites));
        foreach (PlannedCheck item in plan.Checks)
        {
            Assert.IsFalse(item.Work.Required);
            Assert.AreEqual("verification-windows", plan.VerificationPartitions()[item.Work.Key]);
            Assert.AreEqual("windows-latest", item.Work.Runner);
        }
    }

    [TestMethod]
    public async Task ShadowedQualityEditIsInertAndCatalogEditReplansNativeAndRegisteredChecks()
    {
        const string ancestor = "workflow-delivery.quality.yml";
        const string parentSelection = """
            schema: workflow-delivery/v3/quality-selection
            ecosystems:
              dotnet:
                preset: dotnet/ancestor-v1
            """;
        using var fixture = await EndpointAsync();
        await fixture.Repo.SetAsync(ancestor, parentSelection);
        await fixture.CommitAsync();
        DotNetRevisionInputs before = await BindAsync(fixture);

        await fixture.Repo.SetAsync(ancestor, parentSelection.Replace("ancestor-v1", "ancestor-v2",
            StringComparison.Ordinal));
        await fixture.CommitAsync();
        DotNetRevisionInputs shadowed = await BindAsync(fixture);
        CiPlan shadowedEdit = await PlanChangeAsync(before, shadowed, ancestor, [ancestor]);
        Assert.IsEmpty(shadowedEdit.Checks);

        await fixture.Repo.SetAsync(Catalog, Registration.Replace("expect-zero",
            "expect-no-instance", StringComparison.Ordinal));
        await fixture.CommitAsync();
        DotNetRevisionInputs updated = await BindAsync(fixture);
        CiPlan catalogEdit = await PlanChangeAsync(shadowed, updated, Catalog, []);

        CollectionAssert.AreEquivalent(new[] { A, A, B }, catalogEdit.Checks
            .Where(item => item.Work.Key.Check == DotNetChecks.Build)
            .Select(item => item.Work.Key.Target).ToArray());
        CollectionAssert.AreEquivalent(new[] { Tlc, Alloy, Replay }, catalogEdit.Checks
            .Where(item => item.Work.Verification is not null)
            .Select(item => item.Work.Key).ToArray());
        Assert.Contains("expect-no-instance", catalogEdit.Checks.Single(item =>
            item.Work.Key == Alloy).Work.Verification!.ExpectedCases);

        async Task<CiPlan> PlanChangeAsync(DotNetRevisionInputs basis,
            DotNetRevisionInputs candidate, string expectedPath, string[] accounted)
        {
            GitComparison changed = await new GitReader(fixture.Root).CompareAsync(
                basis.Revision.Commit, candidate.Revision.Commit, context.CancellationToken);
            Assert.AreEqual(expectedPath, Assert.ContainsSingle(changed.ChangedPaths));
            return DotNetFactsAssembler.Complete(DotNetFactsAssembler.Select(basis, candidate,
                changed.ChangedPaths, false, accounted, accounted), context.CancellationToken);
        }
    }

    [TestMethod]
    public async Task OneOwnerCanRetireFromASharedPresetWhileTheOtherKeepsBothRevisionReasons()
    {
        const string left = "left/A.csproj";
        const string right = "right/B.csproj";
        string[] owners = [left, right];
        const string selection = """
            schema: workflow-delivery/v3/quality-selection
            ecosystems:
              dotnet:
                preset: dotnet/formal-v1
            """;
        using var fixture = await EndpointAsync();
        await fixture.Repo.SetAsync(left);
        await fixture.Repo.SetAsync(right);
        await fixture.Repo.SetAsync("left/workflow-delivery.quality.yml", selection);
        await fixture.Repo.SetAsync("right/workflow-delivery.quality.yml", selection);
        await fixture.Repo.SetAsync(Catalog, Registration.Replace(A, left, StringComparison.Ordinal)
            .Replace(B, right, StringComparison.Ordinal));
        await fixture.CommitAsync();
        RepositoryFacts before = await ReadFactsAsync();

        await fixture.Repo.RemoveAsync("right/workflow-delivery.quality.yml");
        await fixture.CommitAsync();
        RepositoryFacts after = await ReadFactsAsync();

        CiPlan plan = CiPlanner.Plan(new(before, after, [Shared], false));

        CollectionAssert.AreEquivalent(owners, before.Verification!
            .Select(unit => unit.Work.Key.Target).Distinct(StringComparer.Ordinal).ToArray());
        PlannedCheck surviving = Assert.ContainsSingle(plan.Checks);
        Assert.AreEqual(new CheckKey(left, "replay", "linux"), surviving.Work.Key);
        CollectionAssert.AreEquivalent(new[] { new SelectionReason(Shared, before.Revision, left),
            new SelectionReason(Shared, after.Revision, left) }, surviving.Reasons);

        async Task<RepositoryFacts> ReadFactsAsync()
        {
            var reader = new VerificationPresetReader(fixture.Checkout);
            ProjectFacts[] projects = owners.Select(id => new ProjectFacts(id,
                id[..id.IndexOf('/', StringComparison.Ordinal)], [], [], null, null,
                [CI.Scenario.Check(id)], [id], CheckOrigin.NativeRetained)).ToArray();
            foreach (ProjectFacts project in projects)
                await reader.ReadAsync(project.Directory, "dotnet", context.CancellationToken);
            VerificationInputs? bindings = await reader.BindAsync(projects.Select(project =>
                (project.Id, project.Directory)), context.CancellationToken);
            return bindings!.Attach(new(fixture.Revision.Commit, "projects", projects, [], [], []));
        }
    }

    [TestMethod]
    [DataRow("missing-model", Shared)]
    [DataRow("unknown-preset", "dotnet/missing-v1")]
    [DataRow("unknown-subject", "dependency")]
    [DataRow("unknown-owner", "missing.csproj")]
    [DataRow("unsupported-runner", "runner")]
    [DataRow("missing-replay-outputs", "outputs")]
    [DataRow("missing-required", Preset)]
    [DataRow("ambiguous-required", Preset)]
    [DataRow("conflicting-key", "duplicate")]
    public async Task InvalidRegistrationBlocksPlanningAnUnrelatedPath(string fault,
        string diagnostic)
    {
        using var fixture = await EndpointAsync(fault);
        if (fault == "missing-model")
            await File.WriteAllTextAsync(fixture.PathOf(Shared), "untracked local copy",
                context.CancellationToken);

        InvalidDataException unresolved = await Assert.ThrowsExactlyAsync<InvalidDataException>(
            async () =>
            {
                DotNetRevisionInputs native = await BindAsync(fixture);
                _ = Plan(native, "docs/guide.md");
            });
        Assert.Contains(diagnostic, unresolved.Message);
    }

    private CiPlan Plan(DotNetRevisionInputs endpoint, string path) =>
        DotNetFactsAssembler.Complete(DotNetFactsAssembler.Select(endpoint, endpoint, [path],
            false, ["docs/guide.md"], ["docs/guide.md"]), context.CancellationToken);

    private Task<DotNetRevisionInputs> BindAsync(DotNetEndpointFixture fixture)
    {
        DotNetGraphResponse graph = fixture.Response();
        DotNetGraphInput import = new(fixture.PathOf(BuildInput), "Import", "Evaluation",
            fixture.Identity(B, "net10.0"));
        return fixture.BindAsync(graph with { Inputs = [.. graph.Inputs, import] },
            context.CancellationToken);
    }

    private static string Java => RepositoryToolSelection.Locked("java");

    private async Task<DotNetEndpointFixture> EndpointAsync(string? fault = null)
    {
        DotNetEndpointFixture fixture = await DotNetEndpointFixture.CreateAsync(
            context.CancellationToken);
        try
        {
            foreach (string path in new[] { "models/Check.tla", "models/Check.cfg",
                "models/Replay.tla", "models/Replay.cfg", "models/Bounds.als",
                "models/Shared.als", Capture, BuildInput, "eng/scripts/tla.py",
                "eng/scripts/alloy.py", "docs/guide.md" })
                await fixture.Repo.SetAsync(path);
            if (fault != "missing-model") await fixture.Repo.SetAsync(Shared);
            await fixture.Repo.SetAsync(Selection, $$"""
                schema: workflow-delivery/v3/quality-selection
                ecosystems:
                  dotnet:
                    preset: {{(fault == "unknown-preset" ? "dotnet/missing-v1" : Preset)}}
                """);
            string registration = fault switch
            {
                "unknown-owner" => Registration.Replace("\"target\": \"product/B.csproj\"",
                    "\"target\": \"missing.csproj\"", StringComparison.Ordinal),
                "unknown-subject" => Registration.Replace(
                    "\"nativeProjects\": [\"product/A.csproj\"]",
                    "\"nativeProjects\": [\"product/A.csproj\", \"missing.csproj\"]",
                    StringComparison.Ordinal),
                "ambiguous-required" => Registration.Replace("\"required\": false",
                    "\"required\": true, \"required\": false", StringComparison.Ordinal),
                "missing-required" => Registration.Replace("\"required\": false, ", "",
                    StringComparison.Ordinal),
                "conflicting-key" => Registration.Replace(
                    "\"check\": \"bounds\"", "\"check\": \"replay\"", StringComparison.Ordinal),
                "missing-replay-outputs" => Registration.Replace("[\"traces.json\"]", "[]",
                    StringComparison.Ordinal),
                "unsupported-runner" => Registration.Replace("ubuntu-latest", "unknown-runner",
                    StringComparison.Ordinal),
                _ => Registration,
            };
            await fixture.Repo.SetAsync(Catalog, registration);
            await fixture.Repo.SetAsync("global.json", RepositoryToolSelection.GlobalJson());
            await fixture.Repo.SetAsync("mise.toml", RepositoryToolSelection.MiseToml);
            await fixture.Repo.SetAsync("mise.lock", $$"""
                [[tools.java]]
                version = "{{Java}}"
                [[tools."github:tlaplus/tlaplus"]]
                version = "1.7.4"
                [[tools."github:AlloyTools/org.alloytools.alloy"]]
                version = "6.2.0"
                """);
            const string helper = "eng/scripts/locked_tool_versions.py";
            string toolReader = Path.Combine(RepositoryToolSelection.SourceRoot, helper);
            await fixture.Repo.SetAsync(helper, await File.ReadAllTextAsync(toolReader,
                context.CancellationToken));
            await fixture.CommitAsync();
            return fixture;
        }
        catch { fixture.Dispose(); throw; }
    }
}
