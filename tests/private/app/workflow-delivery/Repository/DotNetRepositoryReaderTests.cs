using System.Text.Json;
using System.Text.Json.Nodes;
using WorkflowDelivery.CI;
using WorkflowDelivery.Platform;
using WorkflowDelivery.Repository;

namespace WorkflowDelivery.Tests.Repository;

[TestClass]
public sealed class DotNetRepositoryReaderTests(TestContext context)
{
    private static readonly string[] Frameworks = ["net10.0", "net9.0"];
    private static readonly string[] Projects = ["product/A.csproj", "product/B.csproj"];
    [TestMethod]
    public async Task ReadPreservesNativeVariantsAndOriginalGitCoordinates()
    {
        var fixture = await DotNetEndpointFixture.SharedAsync(context.CancellationToken);
        NativeCommand? observed = null;
        var files = new DotNetReadFiles(typeof(DotNetGraphTask).Assembly.Location,
            Path.Combine(fixture.Scratch, "read.proj"),
            Path.Combine(fixture.Scratch, "request.json"),
            Path.Combine(fixture.Scratch, "response.json"), 30);
        var reader = new DotNetRepositoryReader(fixture.Checkout, files, async (command, token) =>
        {
            observed = command;
            await File.WriteAllTextAsync(files.Response, JsonSerializer.Serialize(
                fixture.Response(), DotNetNativeJson.Default.DotNetGraphResponse), token);
            return new(NativeTermination.Exited, 0, "", "", 0, null);
        });
        DotNetRevisionInputs result = await reader.ReadAsync(context.CancellationToken);

        Assert.HasCount(3, result.Nodes.Where(node => node.Project == "product/A.csproj"));
        CollectionAssert.AreEquivalent(Frameworks, result.Nodes.Where(node =>
            node.Project == "product/A.csproj" && !node.Native.OuterBuild)
            .Select(node => node.Native.Identity.Globals["TargetFramework"]).ToArray());
        Assert.Contains("product/code.cs", result.Nodes.SelectMany(node => node.OwnedPaths));
        Assert.Contains("linked/data.txt", result.Inputs.Select(input => input.Path));
        Assert.IsNotNull(observed);
        Assert.AreEqual(fixture.Root, observed.Directory);
        CollectionAssert.AreEqual(new[] { "msbuild", "--disable-build-servers", files.Wrapper,
            "-nologo", "-noAutoResponse",
            "-target:Read" }, observed.Arguments);
        DotNetGraphRequest request = JsonSerializer.Deserialize(await File.ReadAllTextAsync(
            files.Request, context.CancellationToken),
            DotNetNativeJson.Default.DotNetGraphRequest)!;
        Assert.AreEqual(fixture.Revision.Commit, request.Revision);
        Assert.HasCount(3, request.Globals);
        Assert.Contains(Path.GetFullPath(fixture.PathOf("product/A.csproj")),
            request.CommittedPaths);
        Assert.IsFalse(request.Globals.Values.Contains(files.Wrapper, StringComparer.Ordinal));
        Assert.IsTrue(result.Inputs.All(input =>
            input.Path is null || !Path.IsPathRooted(input.Path)));
    }

    [TestMethod]
    public async Task ReadRejectsAGraphForAnotherCheckout()
    {
        var fixture = await DotNetEndpointFixture.SharedAsync(context.CancellationToken);
        DotNetGraphResponse graph = fixture.Response() with { Root = fixture.Scratch };

        await Assert.ThrowsExactlyAsync<InvalidDataException>(() =>
            fixture.Reader().BindAsync(graph, context.CancellationToken));
    }

    [TestMethod]
    public async Task BindRejectsDuplicateEffectiveNativeIdentities()
    {
        var fixture = await DotNetEndpointFixture.SharedAsync(context.CancellationToken);
        DotNetGraphResponse graph = fixture.Response();
        DotNetGraphNode node = graph.Nodes[1];
        DotNetNodeIdentity identity = node.Identity with
        {
            Globals = node.Identity.Globals.ToDictionary(pair => pair.Key.ToUpperInvariant(),
                pair => pair.Value, StringComparer.Ordinal),
        };

        await RejectBindingAsync(fixture, graph with
        { Nodes = [.. graph.Nodes, node with { Identity = identity }] },
            "Duplicate complete native identity.");
    }

    [TestMethod]
    [DataRow(null)]
    [DataRow("configuration")]
    public async Task BindRejectsMissingOrAmbiguousNativeGlobals(string? extraKey)
    {
        var fixture = await DotNetEndpointFixture.SharedAsync(context.CancellationToken);
        DotNetGraphResponse graph = fixture.Response();
        DotNetGraphNode node = graph.Nodes[0];
        DotNetNodeIdentity identity = node.Identity with
        {
            Globals = extraKey is null ? null! : new(node.Identity.Globals)
            { [extraKey] = "Debug" },
        };

        await RejectBindingAsync(fixture, graph with
        { Nodes = [node with { Identity = identity }, .. graph.Nodes[1..]] },
            "Malformed complete native identity.");
    }

    [TestMethod]
    [DataRow("net8.0", "Evaluation", "Dangling/substituted complete native identity.")]
    [DataRow(null, "Build", "Unsupported native role/stage: Build")]
    public async Task BindRequiresAnExactInputConsumerAndSupportedStage(
        string? framework, string stage, string diagnostic)
    {
        var fixture = await DotNetEndpointFixture.SharedAsync(context.CancellationToken);
        DotNetGraphResponse graph = fixture.Response();
        DotNetGraphInput input = new(fixture.PathOf("linked/data.txt"), "Content", stage,
            framework is null ? graph.Nodes[1].Identity :
                fixture.Identity("product/A.csproj", framework));

        await RejectBindingAsync(fixture, graph with { Inputs = [.. graph.Inputs, input] },
            diagnostic);
    }

    [TestMethod]
    public async Task BindRejectsOwnershipAssignedToTheTraversal()
    {
        var fixture = await DotNetEndpointFixture.SharedAsync(context.CancellationToken);
        DotNetGraphResponse graph = fixture.Response();
        DotNetGraphNode traversal = graph.Nodes[0] with
        { OwnedPaths = [fixture.PathOf("product/code.cs")] };

        await RejectBindingAsync(fixture, graph with
        { Nodes = [traversal, .. graph.Nodes[1..]] }, "Traversal cannot own a root region.");
    }

    [TestMethod]
    public async Task BindRequiresTheProjectInputForEveryNativeIdentity()
    {
        var fixture = await DotNetEndpointFixture.SharedAsync(context.CancellationToken);
        DotNetGraphResponse graph = fixture.Response();
        DotNetNodeIdentity consumer = graph.Nodes[1].Identity;
        DotNetGraphInput project = Assert.ContainsSingle(graph.Inputs.Where(input =>
            input.Role == "Project" && input.Consumer == consumer));

        await RejectBindingAsync(fixture, graph with
        { Inputs = graph.Inputs.Where(input => input != project).ToArray() },
            "Native project input is absent.");
    }

    private async Task RejectBindingAsync(DotNetEndpointFixture.ReadOnlyEndpoint fixture,
        DotNetGraphResponse graph, string diagnostic)
    {
        InvalidDataException failure = await Assert.ThrowsExactlyAsync<InvalidDataException>(() =>
            fixture.BindAsync(graph, context.CancellationToken));
        Assert.Contains(diagnostic, failure.Message);
    }

    [TestMethod]
    [DataRow("missing.csproj", null)]
    [DataRow("product/A.csproj", "net8.0")]
    public async Task ReadRejectsEdgesWithoutAnExactNativeProjectVariant(
        string dependency, string? framework)
    {
        var fixture = await DotNetEndpointFixture.SharedAsync(context.CancellationToken);
        DotNetGraphResponse graph = fixture.Response();
        DotNetNodeIdentity consumer = graph.Nodes[1].Identity;
        graph = graph with
        {
            Edges = [.. graph.Edges, new(consumer, fixture.Identity(dependency, framework))],
        };

        await RejectBindingAsync(fixture, graph, "Dangling/substituted complete native identity");
    }

    [TestMethod]
    [DataRow("GlobalAnalyzerConfigFiles", "Evaluation", true, null)]
    [DataRow("Content", "Evaluation", false, null)]
    [DataRow("Content", "Evaluation", true, "Custom")]
    [DataRow("RestoreLock", "LockedRestore", true, null)]
    public async Task ReadRejectsNativeInputsWithoutCommittedOrSupportedProvenance(
        string role, string stage, bool exists, string? providerKind)
    {
        using var fixture = await DotNetEndpointFixture.CreateAsync(context.CancellationToken);
        string path = fixture.PathOf("linked/.globalconfig");
        if (exists)
            await File.WriteAllTextAsync(path, "uncommitted", context.CancellationToken);
        DotNetInputProvider? provider = providerKind is null ? null :
            new(providerKind, fixture.Root, "custom", "");
        DotNetGraphInput input = new(path, role, stage, fixture.Graph.Nodes[1].Identity, provider);
        fixture.Graph = fixture.Graph with { Inputs = [.. fixture.Graph.Inputs, input] };

        InvalidDataException failure = await Assert.ThrowsExactlyAsync<InvalidDataException>(
            fixture.BindAsync);
        Assert.Contains(role, failure.Message);
        Assert.Contains(fixture.Revision.Commit, failure.Message);
        Assert.Contains(fixture.Root, failure.Message);
    }

    [TestMethod]
    public async Task ReadUsesNativeVersionAndCommittedQualitySelection()
    {
        using var fixture = await DotNetEndpointFixture.CreateAsync(context.CancellationToken);
        await fixture.Repo.SetAsync("product/workflow-delivery.quality.yml", """
            schema: workflow-delivery/v3/quality-selection
            ecosystems:
              dotnet:
                preset: dotnet/hcoona-release-smoke-github-packages-v1
            """);
        await fixture.CommitAsync();
        fixture.Graph = fixture.Response();
        DotNetRevisionInputs inputs = await fixture.BindAsync();
        Assert.HasCount(1, inputs.Versions);
        Assert.AreEqual(fixture.Revision.Commit, inputs.Versions[0].Commit);
        RepositoryFacts facts = DotNetFactsAssembler.Assemble(inputs, []);
        Assert.HasCount(2, facts.Projects);
        Assert.IsTrue(facts.Projects.All(project => project.Origin == CheckOrigin.Preset &&
            project.QualityPreset == "dotnet/hcoona-release-smoke-github-packages-v1" &&
            project.Checks.Length == 0));
        SharedInput version = Assert.ContainsSingle(facts.SharedInputs.Where(input =>
            input.Path == "version.json"));
        CollectionAssert.AreEquivalent(Projects,
            version.Consumers);
        Assert.Contains("product/workflow-delivery.quality.yml", facts.SharedInputs
            .Select(input => input.Path));
        Assert.IsFalse(facts.SharedInputs.Any(input =>
            input.Path == "workflow-delivery.quality.yml"));
    }

    [TestMethod]
    public async Task ReadRejectsInvalidAdoptedQualityWithoutNativeFallback()
    {
        using var fixture = await DotNetEndpointFixture.CreateAsync(context.CancellationToken);
        await fixture.Repo.SetAsync("product/workflow-delivery.quality.yml", "presets: []");
        await fixture.CommitAsync();
        fixture.Graph = fixture.Response();
        await Assert.ThrowsExactlyAsync<InvalidDataException>(fixture.BindAsync);
    }

    [TestMethod]
    [DataRow("project")]
    [DataRow("input")]
    public async Task ReadRejectsRelevantNonregularGitSource(string role)
    {
        using var fixture = await DotNetEndpointFixture.CreateAsync(context.CancellationToken);
        string path = role == "project" ? "product/A.csproj" : "linked/data.txt";
        await fixture.Repo.SetAsync(path, "code.cs", "120000");
        await fixture.CommitAsync();
        fixture.Graph = fixture.Response();
        InvalidDataException failure = await Assert.ThrowsExactlyAsync<InvalidDataException>(
            fixture.BindAsync);
        Assert.Contains("regular committed source", failure.Message);
        Assert.Contains(path.Replace('\\', '/'), failure.Message.Replace('\\', '/'));
    }

    [TestMethod]
    [DataRow("error : Invalid framework in project A")]
    [DataRow("error NU1004: Lock file is inconsistent")]
    public async Task ReleaseDiscoveryKeepsFirstRestoreErrorBeforeLongStackTrace(string cause)
    {
        using var fixture = await DotNetEndpointFixture.CreateAsync(context.CancellationToken);
        var files = new DotNetReadFiles(typeof(DotNetGraphTask).Assembly.Location,
            Path.Combine(fixture.Scratch, "release.proj"),
            Path.Combine(fixture.Scratch, "release.request.json"),
            Path.Combine(fixture.Scratch, "release.response.json"), 30);
        string progress = new('p', NativeDiagnostic.TailLength);
        string trace = new('t', NativeDiagnostic.TailLength);
        string stdout = $"{progress}\r\nNuGet.RestoreEx.targets(19,5): {cause}\r\n" +
            $"NuGet.RestoreEx.targets(19,5): error :    at ValidateFrameworks {trace}\r\n" +
            "last frame";
        var reader = new DotNetRepositoryReader(fixture.Checkout, files, (_, _) =>
            Task.FromResult(new NativeCommandResult(NativeTermination.Exited, 1,
                stdout, "restore stderr", 0, null)), "product/A.csproj", new("win-x64", null));

        InvalidDataException failure = await Assert.ThrowsExactlyAsync<InvalidDataException>(() =>
            reader.ReadEndpointAsync(context.CancellationToken));

        Assert.Contains("role ReleaseRestore", failure.Message);
        Assert.Contains("GenerateRestoreGraphFile", failure.Message);
        Assert.Contains("product/A.csproj", failure.Message);
        Assert.Contains("Exited, exit 1.", failure.Message);
        Assert.Contains(cause, failure.Message);
        Assert.Contains("[truncated]", failure.Message);
        Assert.EndsWith("last frame stderr: restore stderr", failure.Message);
        Assert.IsLessThan(NativeDiagnostic.TailLength + fixture.Root.Length + 512,
            failure.Message.Length);
    }

    [TestMethod]
    public async Task ReadCancellationAndNativeFailureReturnNoFacts()
    {
        var fixture = await DotNetEndpointFixture.SharedAsync(context.CancellationToken);
        using var cancellation = CancellationTokenSource.CreateLinkedTokenSource(
            context.CancellationToken);
        await cancellation.CancelAsync();
        await Assert.ThrowsAsync<OperationCanceledException>(() => fixture.BindAsync(
            fixture.Response(), cancellation.Token));
        var files = new DotNetReadFiles(typeof(DotNetGraphTask).Assembly.Location,
            Path.Combine(fixture.Scratch, "failed.proj"),
            Path.Combine(fixture.Scratch, "failed.request.json"),
            Path.Combine(fixture.Scratch, "failed.response.json"), 30);
        string stderr = "task load head " + new string('x', NativeDiagnostic.TailLength) +
            " task load failed";
        // MSBuild reports its errors on stdout, so the graph query keeps a bounded stdout tail.
        string stdout = "partial graph head " + new string('y', NativeDiagnostic.TailLength) +
            " error MSB4057: controlled target";
        var reader = new DotNetRepositoryReader(fixture.Checkout, files, (_, _) =>
            Task.FromResult(new NativeCommandResult(NativeTermination.Exited, 1,
                stdout, stderr, 0, "native failure detail")));
        InvalidDataException failure = await Assert.ThrowsExactlyAsync<InvalidDataException>(() =>
            reader.ReadAsync(context.CancellationToken));
        // Stage, termination, native error, then bounded stdout and stderr tails.
        Assert.Contains("Native graph query failed: Exited, exit 1. native failure detail " +
            "stdout: [truncated] ", failure.Message);
        Assert.Contains(" error MSB4057: controlled target stderr: [truncated] ",
            failure.Message);
        Assert.EndsWith(" task load failed", failure.Message);
        Assert.DoesNotContain("task load head", failure.Message);
        Assert.DoesNotContain("partial graph head", failure.Message);
        Assert.IsLessThan(2 * NativeDiagnostic.TailLength + 1000, failure.Message.Length);
        Assert.Contains("role Invocation", failure.Message);
        Assert.Contains(fixture.Revision.Commit, failure.Message);
        Assert.Contains(fixture.Root, failure.Message);
        Assert.IsFalse(File.Exists(files.Response));
    }

    [TestMethod]
    [Timeout(60000, CooperativeCancellation = true)]
    public async Task NativeReaderContractsRunWithReflectionDisabled()
    {
        const string childMarker = "WORKFLOW_NATIVE_JSON_TEST_CHILD";
        if (Environment.GetEnvironmentVariable(childMarker) == "1")
        {
            Assert.IsFalse(JsonSerializer.IsReflectionEnabledByDefault);
            await ReadCancellationAndNativeFailureReturnNoFacts();
            await ReadPreservesNativeVariantsAndOriginalGitCoordinates();
            await ReadRejectsNativeInputsWithoutCommittedOrSupportedProvenance(
                "UnknownRole", "Evaluation", false, null);
            var native = await DotNetEndpointFixture.SharedAsync(context.CancellationToken);
            DotNetNodeIdentity original = native.Identity("product/A.csproj", "net10.0");
            DotNetNodeIdentity reordered = original with
            {
                Globals = original.Globals.Reverse().ToDictionary(
                    pair => pair.Key.ToUpperInvariant(), pair => pair.Value,
                    StringComparer.Ordinal)
            };
            Assert.AreEqual(DotNetRepositoryReader.Key(original),
                DotNetRepositoryReader.Key(reordered));
            Assert.AreNotEqual(DotNetRepositoryReader.Key(original),
                DotNetRepositoryReader.Key(native.Identity("product/A.csproj", "net9.0")));
            return;
        }

        var fixture = await DotNetEndpointFixture.SharedAsync(context.CancellationToken);
        string assembly = typeof(DotNetRepositoryReaderTests).Assembly.Location;
        JsonNode configuration = JsonNode.Parse(await File.ReadAllTextAsync(
            Path.ChangeExtension(assembly, ".runtimeconfig.json"), context.CancellationToken))!;
        configuration["runtimeOptions"]!["configProperties"]![
            "System.Text.Json.JsonSerializer.IsReflectionEnabledByDefault"] = false;
        string runtime = Path.Combine(fixture.Scratch, "reflection-disabled.runtimeconfig.json");
        await File.WriteAllTextAsync(runtime, configuration.ToJsonString(),
            context.CancellationToken);
        NativeCommandResult child = await NativeProcess.ExecuteAsync(new("dotnet", fixture.Root,
            ["exec", "--runtimeconfig", runtime, assembly, "--filter",
                "FullyQualifiedName=WorkflowDelivery.Tests.Repository." +
                "DotNetRepositoryReaderTests." +
                nameof(NativeReaderContractsRunWithReflectionDisabled),
                "--minimum-expected-tests", "1"], 45,
            new Dictionary<string, string?> { [childMarker] = "1" }),
            context.CancellationToken);
        Assert.IsTrue(child.Succeeded, child.Stdout + child.Stderr + child.Error);
    }

    [TestMethod]
    [Timeout(60000, CooperativeCancellation = true)]
    public async Task ReadNativePreparedExactGitEndpoint()
    {
        using var fixture = await DotNetEndpointFixture.CreateAsync(context.CancellationToken);
        await fixture.Repo.SetAsync("dirs.proj", """
            <Project><ItemGroup><ProjectReference Include="product/A.csproj" />
              <ProjectReference Include="product/B.csproj" /></ItemGroup></Project>
            """);
        await fixture.Repo.SetAsync("global.json", RepositoryToolSelection.GlobalJson());
        await fixture.Repo.SetAsync("nuget.config", """
            <configuration><packageSources><clear />
              <add key="nuget.org" value="https://api.nuget.org/v3/index.json" />
            </packageSources></configuration>
            """);
        await fixture.Repo.SetAsync("Directory.Build.props", """
            <Project><PropertyGroup>
              <MSBuildEnableWorkloadResolver>false</MSBuildEnableWorkloadResolver>
              <BaseIntermediateOutputPath>obj/$(MSBuildProjectName)/</BaseIntermediateOutputPath>
              <RestorePackagesWithLockFile>true</RestorePackagesWithLockFile>
              <NuGetLockFilePath>packages.$(MSBuildProjectName).lock.json</NuGetLockFilePath>
              <NuGetAudit>false</NuGetAudit>
            </PropertyGroup></Project>
            """);
        await fixture.Repo.SetAsync("product/A.csproj", """
            <Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>
              <TargetFrameworks>net10.0;net9.0</TargetFrameworks>
              <DefaultItemExcludes>$(DefaultItemExcludes);fixtures/**</DefaultItemExcludes>
            </PropertyGroup><ItemGroup><ProjectReference Include="B.csproj" />
              <Compile Include="../linked/source.cs" />
              <EmbeddedResource Include="../linked/data.txt" />
            </ItemGroup></Project>
            """);
        await fixture.Repo.SetAsync("product/B.csproj", """
            <Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>
              <TargetFramework>net9.0</TargetFramework>
              <DefaultItemExcludes>$(DefaultItemExcludes);fixtures/**</DefaultItemExcludes>
            </PropertyGroup></Project>
            """);
        await fixture.Repo.SetAsync("linked/source.cs", "");
        // Committed locks are fixture data; NuGet owns their format and locked restore.
        await fixture.Repo.SetAsync("product/packages.A.lock.json", """
            {"version":1,"dependencies":{"net10.0":{"b":{"type":"Project"}},
              "net9.0":{"b":{"type":"Project"}}}}
            """);
        await fixture.Repo.SetAsync("product/packages.B.lock.json", """
            {"version":1,"dependencies":{"net9.0":{}}}
            """);
        await fixture.CommitAsync();
        // Restoring A also restores its referenced B under the same locked operation.
        NativeCommandResult restored = await NativeProcess.ExecuteAsync(new("dotnet",
            fixture.Root, ["restore", fixture.PathOf("product/A.csproj"), "--locked-mode",
                "-property:Configuration=Debug", "-property:ContinuousIntegrationBuild=true"], 30),
            context.CancellationToken);
        Assert.IsTrue(restored.Succeeded, restored.Stdout + restored.Stderr + restored.Error);

        // Separate obj subdirectories are not blanket native-provider authority:
        // the sibling's SDK default None glob still sees another project's outputs.
        InvalidDataException untracked = await Assert.ThrowsExactlyAsync<InvalidDataException>(() =>
            fixture.Reader().ReadAsync(context.CancellationToken));
        Assert.Contains("role None", untracked.Message);
        Assert.Contains("/obj/", untracked.Message.Replace('\\', '/'));
        string props = await File.ReadAllTextAsync(fixture.PathOf("Directory.Build.props"),
            context.CancellationToken);
        await fixture.Repo.SetAsync("Directory.Build.props", props.Replace("</PropertyGroup>",
            "<DefaultItemExcludes>$(DefaultItemExcludes);obj/**</DefaultItemExcludes>" +
            "</PropertyGroup>", StringComparison.Ordinal));
        await fixture.CommitAsync();

        DotNetRevisionInputs inputs = await fixture.Reader().ReadAsync(context.CancellationToken);
        DotNetSelection selection = DotNetFactsAssembler.Select(inputs, inputs,
            ["linked/data.txt"], false, [], []);

        Assert.AreEqual(fixture.Revision.Commit, inputs.Graph.Revision);
        Assert.HasCount(3, selection.CandidateNodes["product/A.csproj"]);
        Assert.AreEqual("product/A.csproj", Assert.ContainsSingle(selection.Reasons.Keys));
        foreach (string role in new[] { "PotentialEditorConfigFiles", "GlobalAnalyzerConfigFiles" })
            Assert.IsTrue(inputs.Inputs.Any(input => input.Native.Role == role &&
                input.Path == "linked/" + (role == "PotentialEditorConfigFiles"
                    ? ".editorconfig" : ".globalconfig")));
        Assert.IsTrue(inputs.Inputs.Any(input => input.Native.Provider?.Kind == "RestoreGenerated"
            && input.Path is null));
        Assert.IsTrue(selection.Request.Candidate.SharedInputs.All(input =>
            !input.Path.Contains("/obj/", StringComparison.Ordinal)));
        Assert.IsFalse(selection.Request.Candidate.Projects.Any(project =>
            project.Id == "dirs.proj"));
    }

    // The root SDK and central package pins reach the control test project only through native
    // MSBuild evaluation, so a change to either pin selects that project's default test work.
    [TestMethod]
    [Timeout(60000, CooperativeCancellation = true)]
    [DataRow("global.json", "SdkConfigurationCandidate")]
    [DataRow("Directory.Packages.props", "CentralPackageConfiguration")]
    public async Task RootDotNetPinsSelectTheControlTestWork(string pin, string role)
    {
        const string test = ControlTestInputs.Project;
        using var fixture = await DotNetEndpointFixture.CreateAsync(context.CancellationToken);
        await fixture.Repo.SetAsync("dirs.proj", $"""
            <Project><ItemGroup><ProjectReference Include="{test}" /></ItemGroup></Project>
            """);
        // NBGV path filters keep the pins out of the version inputs, so only MSBuild selects.
        await fixture.Repo.SetAsync("version.json", """
            {"version":"1.0","pathFilters":["./tests"]}
            """);
        await fixture.Repo.SetAsync("global.json", RepositoryToolSelection.GlobalJson());
        await fixture.Repo.SetAsync("nuget.config", """
            <configuration><packageSources><clear />
              <add key="nuget.org" value="https://api.nuget.org/v3/index.json" />
            </packageSources></configuration>
            """);
        await fixture.Repo.SetAsync("Directory.Build.props", """
            <Project><PropertyGroup>
              <MSBuildEnableWorkloadResolver>false</MSBuildEnableWorkloadResolver>
              <RestorePackagesWithLockFile>true</RestorePackagesWithLockFile>
              <ManagePackageVersionsCentrally>true</ManagePackageVersionsCentrally>
              <NuGetAudit>false</NuGetAudit>
              <DefaultItemExcludes>$(DefaultItemExcludes);obj/**</DefaultItemExcludes>
            </PropertyGroup></Project>
            """);
        await fixture.Repo.SetAsync("Directory.Packages.props", "<Project />");
        await fixture.Repo.SetAsync(test, """
            <Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>
              <TargetFramework>net10.0</TargetFramework>
              <IsTestingPlatformApplication>true</IsTestingPlatformApplication>
            </PropertyGroup></Project>
            """);
        await fixture.CommitAsync();
        // NuGet writes the lock it owns; the fixture commits it, then restores in locked mode.
        await RestoreAsync(false);
        string lockPath = test[..test.LastIndexOf('/')] + "/packages.lock.json";
        await fixture.Repo.SetAsync(lockPath, await File.ReadAllTextAsync(
            fixture.PathOf(lockPath), context.CancellationToken));
        await fixture.CommitAsync();
        await RestoreAsync(true);

        DotNetRevisionInputs inputs = await fixture.Reader().ReadAsync(context.CancellationToken);
        CiPlan plan = DotNetFactsAssembler.Complete(DotNetFactsAssembler.Select(inputs, inputs,
            [pin], false, [], []), context.CancellationToken);
        PlannedCheck check = Assert.ContainsSingle(plan.Checks.Where(item =>
            item.Work.Key.Target == test && item.Work.Key.Check == DotNetChecks.Test));
        Assert.Contains(new SelectionReason(pin, inputs.Revision.Commit, test), check.Reasons);
        // The native identity, not the fixture spelling, binds the consumer (Windows temp
        // paths can differ in case or short-name form).
        var identities = new DotNetRepositoryReader.NativeIdentityComparer();
        Assert.IsTrue(inputs.Inputs.Any(input => input.Path == pin &&
            input.Native.Role == role && inputs.Nodes.Any(node => node.Project == test &&
                identities.Equals(DotNetRepositoryReader.Key(node.Native.Identity),
                    DotNetRepositoryReader.Key(input.Native.Consumer)))));

        async Task RestoreAsync(bool locked)
        {
            NativeCommandResult restored = await NativeProcess.ExecuteAsync(new("dotnet",
                fixture.Root, ["restore", fixture.PathOf(test),
                    "-property:Configuration=Debug", "-property:ContinuousIntegrationBuild=true",
                    "-property:RestoreLockedMode=" + (locked ? "true" : "false")], 30),
                context.CancellationToken);
            Assert.IsTrue(restored.Succeeded, restored.Stdout + restored.Stderr + restored.Error);
        }
    }
}
