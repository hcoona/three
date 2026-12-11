using System.Text.Json;
using System.Text.Json.Nodes;
using WorkflowDelivery.CI;
using WorkflowDelivery.CI.Callers;
using WorkflowDelivery.Platform;
using WorkflowDelivery.Repository;
using GitFixture = WorkflowDelivery.Tests.Repository.GitReaderTests.GitFixture;

namespace WorkflowDelivery.Tests.CI;

[TestClass]
public sealed class DotNetGroupExecutionTests(TestContext context)
{
    // Transferred-projection rows read one committed repository and one detached receiver
    // worktree created here; each row still owns fresh scratch for every native effect.
    private const string RetainedProject = "retained/retained.csproj";
    private static GitFixture? shared;
    private static string sharedCandidate = "";
    private static string sharedReceiver = "";

    [ClassInitialize]
    public static async Task InitializeAsync(TestContext classContext)
    {
        GitFixture repo = await GitFixture.CreateAsync(classContext.CancellationToken);
        try
        {
            await repo.SetAsync(RetainedProject, "<Project />");
            sharedCandidate = await DotNetPackageFixture.CommitAsync(repo);
            // A sibling of the repository is removed with the fixture's temporary root.
            sharedReceiver = Path.Combine(Path.GetDirectoryName(repo.Directory)!, "receiver");
            await repo.GitAsync("worktree", "add", "--detach", sharedReceiver, sharedCandidate);
            shared = repo;
        }
        catch { repo.Dispose(); throw; }
    }

    [ClassCleanup]
    public static void Cleanup() => shared?.Dispose();

    private static DotNetPackageFixture PackageFixture() =>
        DotNetPackageFixture.Shared(shared!, sharedCandidate);

    private static DotNetExecutionFixture RetainedFixture() =>
        new(shared!, DotNetExecutionFixture.CreatePlan(shared!.Directory, sharedCandidate, "MTP",
            project: RetainedProject), ownsRepository: false);

    [TestMethod]
    public async Task TransferredPackageControlQualifies()
    {
        DotNetGroupRunResult result = await RunTransferredAsync(null);
        Assert.IsTrue(result.Outcome.Satisfied, string.Join("; ",
            result.Packages.Failures.Select(failure => failure.Error)));
        Assert.HasCount(3, result.Results);
        Assert.HasCount(1, result.Packages.Packages);
        Assert.HasCount(1, result.Packages.ConsumerOutputs);
    }

    [TestMethod]
    public async Task TransferredPackageCannotUseDifferentVersionProjection()
    {
        DotNetGroupRunResult result = await RunTransferredAsync(properties =>
        {
            properties["NuGetPackageVersion"] = "2.0.0";
            properties["PackageVersion"] = "2.0.0";
        });
        Assert.IsFalse(result.Outcome.Satisfied);
        Assert.AreEqual(CheckStatus.Failed, result.Results.Single(item =>
            item.Key.Check == DotNetPackageChecks.Pack).Status);
        Assert.IsTrue(result.Results.Where(item => item.Key.Check != DotNetPackageChecks.Pack)
            .All(item => item.Status == CheckStatus.Skipped));
        Assert.HasCount(3, result.Results);
        Assert.IsEmpty(result.Packages.Packages);
        Assert.IsEmpty(result.Packages.ConsumerOutputs);
        Assert.IsNull(result.Retained.TestBatch);
        string failure = Assert.ContainsSingle(result.Packages.Failures).Error;
        Assert.Contains("NBGV expectations", failure);
    }

    private async Task<DotNetGroupRunResult> RunTransferredAsync(
        Action<JsonObject>? alterProjection)
    {
        using var fixture = PackageFixture();
        string original = JsonSerializer.Serialize(fixture.Plan, TransferJson.Default.CiPlan);
        CiPlan transferred = JsonSerializer.Deserialize(original, TransferJson.Default.CiPlan)!;
        string receiver = sharedReceiver;
        fixture.ModifyPack = document =>
        {
            var values = document["Properties"]!.AsObject();
            values["MSBuildProjectFullPath"] =
                Path.GetFullPath(Path.Combine(receiver, DotNetPackageFixture.Project));
            alterProjection?.Invoke(values);
        };
        string execution = Directory.CreateDirectory(
            Path.Combine(fixture.Scratch, "received-run")).FullName;
        DotNetGroupRunResult result = await DotNetGroupExecution.RunAsync(transferred,
            new(receiver, execution, 60), null, null, context.CancellationToken,
            (command, token) => IsProducerRestore(command, receiver) ||
                IsRestoreVerification(command) ? SuccessfulRestore() :
                fixture.ExecuteAsync(command, token));
        if (alterProjection is not null)
            Assert.AreEqual(receiver, Assert.ContainsSingle(fixture.Commands).Directory);
        Assert.AreEqual(original, JsonSerializer.Serialize(transferred,
            TransferJson.Default.CiPlan));
        return result;
    }

    [TestMethod]
    [DataRow(0, true, (int)CheckStatus.Passed)]
    [DataRow(1, false, (int)CheckStatus.Failed)]
    public async Task MixedPlanQualifiesOnlyWhenBothPartitionsPass(int restoreExit,
        bool satisfied, int consumerStatus)
    {
        using var packages = PackageFixture();
        using var retained = RetainedFixture();
        CiPlan original = Combine(retained.Plan, packages.Plan);
        if (restoreExit != 0)
            packages.Override = command => command.Arguments[0] == "restore"
                ? new(NativeTermination.Exited, restoreExit, "", "restore failed", 0.1, null)
                : null;

        DotNetGroupRunResult result = await RunMixedAsync(original, retained, packages,
            context.CancellationToken);

        Assert.AreEqual(satisfied, result.Outcome.Satisfied);
        CollectionAssert.AreEquivalent(original.Checks.Select(item => item.Work.Key).ToArray(),
            result.Results.Select(item => item.Key).ToArray());
        Assert.IsTrue(result.Retained.Results.All(item => item.Status == CheckStatus.Passed));
        Assert.ContainsSingle(result.Packages.Packages);
        Assert.AreEqual((CheckStatus)consumerStatus, result.Results.Single(item =>
            item.Key.Check == DotNetPackageChecks.Consumer).Status);
    }

    [TestMethod]
    [Timeout(360000, CooperativeCancellation = true)]
    public async Task NativeRestoreIsolatesUnavailablePackagesAndKeepsFrameworkAndRidAssets()
    {
        CancellationToken token = context.CancellationToken;
        using var repo = await GitFixture.CreateAsync(token);
        const string healthy = "ok/Selected.csproj";
        const string broken = "bad/Selected.csproj";
        const string dependency = "dep/Dependency.csproj";
        const string unavailable = "missing/Unavailable.csproj";
        const string rid = "win-x64";
        string primary = DotNetNativeFixture.PrimaryFramework;
        string secondary = DotNetNativeFixture.SecondaryFramework;
        await repo.SetAsync("global.json", DotNetNativeFixture.SdkSelection);
        await AddUnrelatedToolAsync(repo);
        await repo.SetAsync("nuget.config", """
            <configuration>
              <packageSources><clear /><add key="fixture" value="feed" /></packageSources>
            </configuration>
            """);
        await repo.SetAsync("Directory.Build.props", """
            <Project><PropertyGroup>
              <RestorePackagesWithLockFile>true</RestorePackagesWithLockFile>
              <NuGetAudit>true</NuGetAudit>
              <WarningsAsErrors>NU1903</WarningsAsErrors>
            </PropertyGroup></Project>
            """);
        await repo.SetAsync("Directory.Packages.props", """
            <Project>
              <PropertyGroup><ManagePackageVersionsCentrally>true</ManagePackageVersionsCentrally>
              </PropertyGroup>
              <ItemGroup><PackageVersion Include="WorkflowFixture.Unavailable" Version="1.0.0" />
              </ItemGroup>
            </Project>
            """);
        const string advisory = "https://example.invalid/advisories/workflow-fixture";
        const string warningPackage = "WorkflowFixture.Warning";
        string progress = new('x', NativeDiagnostic.TailLength + 256);
        await repo.SetAsync(healthy, Project(dependency, rid).Replace("</Project>", $$"""
            <Target Name="EmitFixtureWarning" AfterTargets="Restore">
              <Warning Code="NU1901"
                Text="Package '{{warningPackage}}' has a vulnerability, {{advisory}} ##[fixture]" />
              <Message Importance="high" Text="{{progress}}" />
            </Target>
            </Project>
            """, StringComparison.Ordinal));
        await repo.SetAsync(broken, Project(unavailable));
        await repo.SetAsync(dependency, Project());
        await repo.SetAsync(unavailable, Project().Replace("</Project>", """
            <ItemGroup><PackageReference Include="WorkflowFixture.Unavailable" /></ItemGroup>
            </Project>
            """, StringComparison.Ordinal));
        await repo.SetAsync("dep/Answer.cs",
            "public static class Answer { public const int N = 42; }");
        await repo.SetAsync("ok/UsesAnswer.cs",
            "public class UsesAnswer { public int N => Answer.N; }");

        string initial = await repo.CommitAsync();
        await repo.GitAsync("reset", "--hard", initial);
        Directory.CreateDirectory(Path.Combine(repo.Directory, "feed"));
        // Seed and commit the healthy lock files, then remove every preparation artifact.
        var setup = await NativeProcess.ExecuteAsync(new("dotnet", repo.Directory,
            ["restore", healthy, "--use-lock-file", "-property:Configuration=Debug",
                "-property:ContinuousIntegrationBuild=true"], 90), token);
        DotNetNativeFixture.RequireSuccess(setup, "Fixture lock preparation");
        Assert.Contains(advisory, setup.Stdout);
        Assert.DoesNotContain(advisory, NativeDiagnostic.Tail(setup.Stdout));
        foreach (string directory in new[] { "ok", "dep" })
        {
            string path = Path.Combine(repo.Directory, directory);
            await repo.SetAsync(directory + "/packages.lock.json",
                await File.ReadAllTextAsync(Path.Combine(path, "packages.lock.json"), token));
            Directory.Delete(Path.Combine(path, "obj"), recursive: true);
        }
        string candidate = await repo.CommitAsync(initial);
        await repo.GitAsync("reset", "--hard", candidate);
        using var files = new CiCallerState();
        string transfer = files.Transfer();
        string receiptFile = DotNetCiCaller.GroupReceiptFile(DotNetTools.None);
        CiPlan selected = Plan(healthy, rid);
        using var diagnostics = new StringWriter();
        CiOutcome outcome = await ExecuteAsync(selected, "selected", diagnostics);
        Assert.IsTrue(outcome.Satisfied);
        string runner = diagnostics.ToString();
        Assert.Contains(warningPackage, runner);
        Assert.Contains(advisory, runner);
        Assert.Contains(@"#\#[fixture]", runner);
        Assert.DoesNotContain("##[fixture]", runner);
        Assert.DoesNotContain(progress, runner);
        string restoreEvidence = await File.ReadAllTextAsync(
            files.At("selected/execution/restore-0.log"), token);
        Assert.Contains("Diagnostic codes: NU1901", restoreEvidence);
        Assert.DoesNotContain(warningPackage, restoreEvidence);
        Assert.DoesNotContain(advisory, restoreEvidence);
        using var unavailableDiagnostics = new FailingDiagnostics();
        CiOutcome repeat = await ExecuteAsync(selected, "warning-log-unavailable",
            unavailableDiagnostics);
        Assert.IsTrue(repeat.Satisfied);
        Assert.IsGreaterThan(0, unavailableDiagnostics.Attempts);
        DotNetGroupRunResult result = files.Read("selected/result.json",
            TransferJson.Default.DotNetGroupRunResult);
        Assert.HasCount(2, result.Retained.Outputs);
        CiGroupReceipt receipt = files.Read("selected/" + receiptFile,
            TransferJson.Default.CiGroupReceipt);
        Assert.AreEqual(candidate, receipt.Candidate);
        Assert.AreEqual(JsonSerializer.Serialize(selected, TransferJson.Default.CiPlan),
            JsonSerializer.Serialize(receipt.OriginalPlan, TransferJson.Default.CiPlan));
        CollectionAssert.AreEqual(selected.Checks.Select(check => check.Work.Key).ToArray(),
            receipt.Results.Select(check => check.Key).ToArray());
        Assert.IsFalse(Directory.Exists(Path.Combine(repo.Directory, "missing", "obj")));
        using JsonDocument assets = JsonDocument.Parse(await File.ReadAllTextAsync(
            Path.Combine(repo.Directory, "ok", "obj", "project.assets.json"), token));
        JsonElement targets = assets.RootElement.GetProperty("targets");
        Assert.IsTrue(targets.TryGetProperty(primary + "/" + rid, out _));
        Assert.IsTrue(targets.TryGetProperty(secondary + "/" + rid, out _));
        JsonElement restore = assets.RootElement.GetProperty("project").GetProperty("restore");
        Assert.AreEqual("true", restore.GetProperty("restoreAuditProperties")
            .GetProperty("enableAudit").GetString());
        string expectedConfig = Path.GetFullPath("nuget.config", repo.Directory);
        JsonElement configs = restore.GetProperty("configFilePaths");
        Assert.IsTrue(configs.EnumerateArray().Any(config =>
            config.GetString() is string path && Path.IsPathFullyQualified(path) &&
            string.Equals(Path.GetFullPath(path), expectedConfig, OwnedPath.Comparison)),
            "Expected repository NuGet configuration in " + configs.GetRawText());

        Assert.IsTrue(restore.GetProperty("restoreLockProperties")
            .GetProperty("restoreLockedMode").GetBoolean());
        Assert.Contains("NU1903", restore.GetProperty("warningProperties")
            .GetProperty("warnAsError").EnumerateArray().Select(value => value.GetString()));
        InvalidDataException failure = await Assert.ThrowsExactlyAsync<InvalidDataException>(
            () => ExecuteAsync(Plan(broken, ""), "rejected"));
        Assert.Contains("NU1101", failure.Message);
        Assert.Contains("WorkflowFixture.Unavailable", failure.Message);
        Assert.IsFalse(Directory.Exists(files.At("rejected/execution/retained")));
        Assert.IsFalse(File.Exists(files.At("rejected/" + receiptFile)));
        string failedEvidence = await File.ReadAllTextAsync(
            files.At("rejected/execution/restore-0.log"), token);
        Assert.Contains("Diagnostic codes: NU1101", failedEvidence);
        Assert.DoesNotContain("WorkflowFixture.Unavailable", failedEvidence);
        const string foreign = "net8.0";
        CiPlan missingFramework = DotNetExecutionFixture.CreatePlan(repo.Directory, candidate,
            "None", DotNetNativeFixture.Globals(foreign, appHost: false), healthy, rid);
        CiPlan uncovered = selected with
        { Checks = [.. selected.Checks, .. missingFramework.Checks] };
        var coverageFailure = await Assert.ThrowsExactlyAsync<InvalidDataException>(
            () => ExecuteAsync(uncovered, "uncovered"));
        Assert.Contains("selected framework '" + foreign + "'", coverageFailure.Message);
        string coverageEvidence = await File.ReadAllTextAsync(
            files.At("uncovered/execution/restore-1.log"), token);
        Assert.Contains("Selected .NET locked assets verification", coverageEvidence);
        Assert.Contains("Diagnostic codes: MSB4018", coverageEvidence);
        Assert.DoesNotContain("selected framework '" + foreign + "'", coverageEvidence);
        Assert.IsFalse(Directory.Exists(files.At("uncovered/execution/retained")));
        using JsonDocument remaining = JsonDocument.Parse(await File.ReadAllTextAsync(
            Path.Combine(repo.Directory, "ok", "obj", "project.assets.json"), token));
        JsonElement remainingTargets = remaining.RootElement.GetProperty("targets");
        Assert.IsTrue(remainingTargets.TryGetProperty(primary + "/" + rid, out _));
        Assert.IsTrue(remainingTargets.TryGetProperty(secondary + "/" + rid, out _));
        CiOutcome empty = await ExecuteAsync(selected with { Checks = [] }, "empty");
        Assert.IsTrue(empty.Satisfied);
        Assert.IsEmpty(files.Read("empty/" + receiptFile,
            TransferJson.Default.CiGroupReceipt).Results);

        Task<CiOutcome> ExecuteAsync(CiPlan plan, string output,
            TextWriter? restoreDiagnostics = null)
        {
            files.WriteDotNetPlan(plan);
            return DotNetCiCaller.ExecuteAsync(repo.Directory, transfer, files.At(output),
                candidate, candidate, DotNetTools.None, token, diagnostics: restoreDiagnostics);
        }

        // Set the value after SDK evaluation and only on outer nodes.
        string Project(string? reference = null, string runtime = "") => $$"""
            <Project>
              <Import Project="Sdk.props" Sdk="Microsoft.NET.Sdk" />
              <PropertyGroup>
                <TargetFrameworks>{{primary}};{{secondary}}</TargetFrameworks>
                <RuntimeIdentifier>{{runtime}}</RuntimeIdentifier>
                <UseAppHost>false</UseAppHost>
                <SelfContained>false</SelfContained>
              </PropertyGroup>
              <ItemGroup Condition="'{{reference ?? ""}}' != ''">
                <ProjectReference Include="../{{reference}}" />
              </ItemGroup>
              <Import Project="Sdk.targets" Sdk="Microsoft.NET.Sdk" />
              <PropertyGroup Condition="'$(TargetFramework)' == ''">
                <IsCrossTargetingBuild>True</IsCrossTargetingBuild>
              </PropertyGroup>
            </Project>
            """;

        CiPlan Plan(string entry, string runtime)
        {
            CiPlan first = DotNetExecutionFixture.CreatePlan(repo.Directory, candidate, "None",
                DotNetNativeFixture.Globals(primary, appHost: false), entry, runtime);
            CiPlan second = DotNetExecutionFixture.CreatePlan(repo.Directory, candidate, "None",
                DotNetNativeFixture.Globals(secondary, appHost: false), entry, runtime);
            return first with { Checks = [.. first.Checks, .. second.Checks] };
        }
    }

    [TestMethod]
    [Timeout(360000, CooperativeCancellation = true)]
    public Task NativeRestoreFeedsSelectedBuildAndTest() =>
        RunSelectedBuildAndTestAsync(linux: false);

    [TestMethod]
    [OSCondition(OperatingSystems.Linux)]
    [Timeout(360000, CooperativeCancellation = true)]
    public Task DirectLinuxRestoreFeedsSelectedBuildAndTestWithoutUnrelatedTools() =>
        RunSelectedBuildAndTestAsync(linux: true);

    private async Task RunSelectedBuildAndTestAsync(bool linux)
    {
        CancellationToken token = context.CancellationToken;
        using var fixture = await DotNetNativeFixture.CreateAsync("MTP", token);
        await AddUnrelatedToolAsync(fixture.Repo);
        string candidate = await fixture.Repo.CommitAsync(fixture.Candidate);
        await fixture.Repo.GitAsync("reset", "--hard", candidate);
        foreach (string directory in new[] { "tests", "library", "analyzer" })
            Directory.Delete(Path.Combine(fixture.Root, directory, "obj"), recursive: true);
        CiPlan plan = DotNetExecutionFixture.CreatePlan(fixture.Root, candidate, "MTP",
            DotNetNativeFixture.Globals(), DotNetNativeFixture.Project);
        if (linux)
        {
            DotNetGraphNode node = DotNetChecks.Read(plan.Checks[0].Work, fixture.Root) with
            { TestOnLinux = true };
            var checks = DotNetChecks.Expand(DotNetNativeFixture.Project, node)
                .Where(check => check.Runner == DotNetChecks.LinuxRunner);
            plan = plan with
            {
                Checks = checks.Select(check => plan.Checks.Single(item =>
                    item.Work.Key.Check == check.Key.Check) with
                { Work = check }).ToArray(),
            };
        }
        DotNetGroupRunResult result = await DotNetGroupExecution.RunAsync(plan,
            new(fixture.Root, fixture.RunScratch, 150), token);
        Assert.IsTrue(result.Outcome.Satisfied, string.Join(Environment.NewLine,
            result.Retained.Failures.Select(failure => failure.Error)));
        Assert.HasCount(2, result.Retained.Outputs);
        Assert.AreEqual("Success", Assert.ContainsSingle(result.Retained.Tests).Test);
    }

    private static Task AddUnrelatedToolAsync(GitFixture repo) =>
        repo.SetAsync(".config/dotnet-tools.json", """
            {"version":1,"isRoot":true,"tools":{
              "csharp-ls":{"version":"99999.0.0","commands":["csharp-ls"]}
            }}
            """);

    [TestMethod]
    public async Task InvalidSelectedContractFailsBeforeEffects()
    {
        using var fixture = PackageFixture();
        CiPlan retained = DotNetExecutionFixture.CreatePlan(fixture.Repo.Directory,
            fixture.Candidate, "None", project: RetainedProject);
        PlannedCheck broken = fixture.Plan.Checks[0] with
        { Work = fixture.Plan.Checks[0].Work with { Dimensions = [] } };
        CiPlan original = fixture.Plan with
        { Checks = [.. retained.Checks, broken, .. fixture.Plan.Checks.Skip(1)] };
        await Assert.ThrowsExactlyAsync<InvalidDataException>(() => DotNetGroupExecution.RunAsync(
            original, fixture.Request, null, null, context.CancellationToken,
            (_, _) => throw new AssertFailedException("Incomplete plan reached native work.")));
    }

    [TestMethod]
    public async Task MixedToolGroupsFailBeforeEffects()
    {
        using var fixture = PackageFixture();
        CiPlan retained = DotNetExecutionFixture.CreatePlan(fixture.Repo.Directory,
            fixture.Candidate, "MTP", project: RetainedProject);
        PlannedCheck[] node = [.. retained.Checks.Select(check => check with
        {
            Work = check.Work with
            {
                Dimensions = new(check.Work.Dimensions)
                { [DotNetTools.Dimension] = "{\"node\":\"24.1.0\"}" },
            },
        })];
        CiPlan original = fixture.Plan with { Checks = [.. node, .. fixture.Plan.Checks] };
        InvalidDataException error = await Assert.ThrowsExactlyAsync<InvalidDataException>(
            () => DotNetGroupExecution.RunAsync(original, fixture.Request, null, null,
                context.CancellationToken,
                (_, _) => throw new AssertFailedException("Mixed tools reached native work.")));
        Assert.Contains("one external tool group", error.Message);
    }

    [TestMethod]
    public async Task EmptyPlanHasNoSelectedCommands()
    {
        using var fixture = RetainedFixture();
        CiPlan original = fixture.Plan with { Checks = [] };
        DotNetGroupRunResult result = await DotNetGroupExecution.RunAsync(original,
            fixture.Request, null, null, context.CancellationToken,
            (_, _) => throw new AssertFailedException("Empty plan reached native work."));
        Assert.IsTrue(result.Outcome.Satisfied);
        Assert.AreEqual(original.Comparison, result.Outcome.Comparison);
        Assert.AreEqual(original.Candidate, result.Outcome.Candidate);
        Assert.AreEqual(original.Scope, result.Outcome.Scope);
        Assert.IsEmpty(result.Results);
        Assert.IsNull(result.Retained.TestBatch);
        Assert.IsEmpty(result.Packages.Commands);
    }

    [TestMethod]
    [DataRow(false)]
    [DataRow(true)]
    public async Task UnsuccessfulRestoreKeepsNativeTextOutOfArtifacts(bool cancel)
    {
        using var fixture = RetainedFixture();
        using var diagnostics = new StringWriter();
        using var cancellation = CancellationTokenSource.CreateLinkedTokenSource(
            context.CancellationToken);
        const string stdoutMarker = "fixture-native-stdout-marker";
        const string stderrMarker = "fixture-native-stderr-marker";
        string earlyCodes = string.Concat(Enumerable.Range(1200, 30).Select(index =>
            $"warning NU{index}: fixture{Environment.NewLine}"));
        string stdout = "warning NU1901: fixture" + Environment.NewLine + earlyCodes +
            new string('x', NativeDiagnostic.TailLength + 256) + stdoutMarker;
        Task<DotNetGroupRunResult> execution = DotNetGroupExecution.RunAsync(fixture.Plan,
            fixture.Request, null, null, cancellation.Token, (command, _) =>
            {
                Assert.IsTrue(IsProducerRestore(command, fixture.Repo.Directory));
                if (cancel) cancellation.Cancel();
                return Task.FromResult(new NativeCommandResult(
                    cancel ? NativeTermination.Cancelled : NativeTermination.Exited,
                    cancel ? null : 1, stdout,
                    $"error NU1101: {stderrMarker}\nerror NU9999: overflow", 0, null));
            }, diagnostics);

        string stepText;
        if (cancel)
        {
            await Assert.ThrowsExactlyAsync<OperationCanceledException>(() => execution);
            stepText = diagnostics.ToString();
        }
        else
        {
            var failure = await Assert.ThrowsExactlyAsync<InvalidDataException>(() => execution);
            stepText = failure.Message;
        }
        Assert.Contains(stdoutMarker, stepText);
        Assert.Contains(stderrMarker, stepText);

        string log = await File.ReadAllTextAsync(Path.Combine(fixture.Scratch, "restore-0.log"),
            context.CancellationToken);
        Assert.Contains(fixture.Plan.Candidate, log);
        Assert.Contains(Path.GetFileName(RetainedProject), log);
        Assert.Contains(cancel ? "Cancelled, exit unknown." : "Exited, exit 1.", log);
        Assert.Contains("Diagnostic codes: NU1901, NU1200", log);
        Assert.Contains("NU1229, NU1101", log);
        Assert.DoesNotContain("NU9999", log);
        Assert.DoesNotContain(stdoutMarker, log);
        Assert.DoesNotContain(stderrMarker, log);
        Assert.IsFalse(Directory.Exists(Path.Combine(fixture.Scratch, "retained")));
    }

    [TestMethod]
    [DataRow("passed")]
    [DataRow("failed")]
    [DataRow("cancelled")]
    public async Task EvidenceWriteFailurePreservesNativeOutcome(string outcome)
    {
        using var fixture = RetainedFixture();
        using var diagnostics = new StringWriter();
        using var cancellation = CancellationTokenSource.CreateLinkedTokenSource(
            context.CancellationToken);
        Task<DotNetGroupRunResult> execution = DotNetGroupExecution.RunAsync(fixture.Plan,
            fixture.Request, null, null, cancellation.Token, (command, _) =>
            {
                Assert.IsTrue(IsProducerRestore(command, fixture.Repo.Directory));
                Directory.CreateDirectory(Path.Combine(fixture.Scratch, "restore-0.log"));
                if (outcome == "cancelled") cancellation.Cancel();
                return Task.FromResult(new NativeCommandResult(
                    outcome == "cancelled" ? NativeTermination.Cancelled : NativeTermination.Exited,
                    outcome == "passed" ? 0 : 1, "native restore marker", "", 0, null));
            }, diagnostics);

        if (outcome == "passed")
        {
            var error = await Assert.ThrowsExactlyAsync<IOException>(() => execution);
            Assert.Contains("Could not retain restore evidence", error.Message);
        }
        else
        {
            if (outcome == "cancelled")
            {
                await Assert.ThrowsExactlyAsync<OperationCanceledException>(() => execution);
                Assert.Contains("native restore marker", diagnostics.ToString());
            }
            else
            {
                var error = await Assert.ThrowsExactlyAsync<InvalidDataException>(() => execution);
                Assert.Contains("native restore marker", error.Message);
                Assert.DoesNotContain("Could not retain restore evidence", error.Message);
            }
            Assert.Contains("Could not retain restore evidence", diagnostics.ToString());
        }
        Assert.IsFalse(Directory.Exists(Path.Combine(fixture.Scratch, "retained")));
    }

    [TestMethod]
    [DataRow(false, true, 1)]
    [DataRow(true, false, 1)]
    [DataRow(true, true, 2)]
    public async Task DiagnosticWriterFailurePreservesNativeOutcome(bool cancelled,
        bool evidenceFails, int expectedWrites)
    {
        using var fixture = RetainedFixture();
        using var diagnostics = new FailingDiagnostics();
        using var cancellation = CancellationTokenSource.CreateLinkedTokenSource(
            context.CancellationToken);
        string sidecar = Path.Combine(fixture.Scratch, "restore-0.log");
        Task<DotNetGroupRunResult> execution = DotNetGroupExecution.RunAsync(fixture.Plan,
            fixture.Request, null, null, cancellation.Token, (command, _) =>
            {
                Assert.IsTrue(IsProducerRestore(command, fixture.Repo.Directory));
                if (evidenceFails) Directory.CreateDirectory(sidecar);
                if (cancelled) cancellation.Cancel();
                return Task.FromResult(new NativeCommandResult(
                    cancelled ? NativeTermination.Cancelled : NativeTermination.Exited,
                    cancelled ? null : 1, "native restore marker", "", 0, null));
            }, diagnostics);

        if (cancelled)
        {
            var error = await Assert.ThrowsExactlyAsync<OperationCanceledException>(
                () => execution);
            Assert.AreEqual(cancellation.Token, error.CancellationToken);
        }
        else
        {
            var error = await Assert.ThrowsExactlyAsync<InvalidDataException>(() => execution);
            Assert.Contains("native restore marker", error.Message);
        }
        Assert.AreEqual(expectedWrites, diagnostics.Attempts);
        Assert.AreEqual(!evidenceFails, File.Exists(sidecar));
        Assert.IsFalse(Directory.Exists(Path.Combine(fixture.Scratch, "retained")));
    }

    private sealed class FailingDiagnostics : StringWriter
    {
        internal int Attempts { get; private set; }

        public override void WriteLine(string? value)
        {
            Attempts++;
            throw new IOException("Diagnostic sink unavailable.");
        }
    }

    [TestMethod]
    public async Task CancelledTestRetainsCompletedBuildAndSkipsNativePackageWork()
    {
        using var retained = RetainedFixture();
        using var packages = PackageFixture();
        using var cancellation = CancellationTokenSource.CreateLinkedTokenSource(
            context.CancellationToken);
        CiPlan original = Combine(retained.Plan, packages.Plan);
        retained.Override = command =>
        {
            if (!command.Arguments.Contains("-target:TestSelected")) return null;
            cancellation.Cancel();
            return new(NativeTermination.Cancelled, null, "", "", 0, "Command cancelled.");
        };

        DotNetGroupRunResult result = await RunMixedAsync(original, retained, packages,
            cancellation.Token);

        Assert.IsFalse(result.Outcome.Satisfied);
        CollectionAssert.AreEquivalent(original.Checks.Select(item => item.Work.Key).ToArray(),
            result.Results.Select(item => item.Key).ToArray());
        Assert.AreEqual(NativeTermination.Cancelled,
            result.Retained.TestBatch!.Result.Termination);
        Assert.AreEqual(CheckStatus.Passed, result.Results.Single(item =>
            item.Key.Check == DotNetChecks.Build).Status);
        Assert.AreEqual(CheckStatus.Cancelled, result.Results.Single(item =>
            item.Key.Check == DotNetChecks.Test).Status);
        Assert.IsTrue(result.Packages.Results.All(item => item.Status == CheckStatus.Cancelled));
        Assert.IsEmpty(result.Packages.Commands);
        Assert.IsEmpty(result.Packages.Packages);
    }

    private static CiPlan Combine(CiPlan retained, CiPlan packages) =>
        packages with { Checks = [.. retained.Checks, .. packages.Checks] };

    private static Task<DotNetGroupRunResult> RunMixedAsync(CiPlan plan,
        DotNetExecutionFixture retained, DotNetPackageFixture packages, CancellationToken token) =>
        DotNetGroupExecution.RunAsync(plan, packages.Request, null, null, token,
            (command, cancellation) =>
                IsProducerRestore(command, packages.Repo.Directory) ||
                IsRestoreVerification(command) ? SuccessfulRestore() :
                command.Arguments[^1] is "-target:BuildSelected" or "-target:TestSelected"
                    ? retained.ExecuteAsync(command, cancellation)
                    : packages.ExecuteAsync(command, cancellation));

    private static bool IsProducerRestore(NativeCommand command, string root) =>
        command.Arguments[0] == "restore" && command.Directory == root;

    private static bool IsRestoreVerification(NativeCommand command) =>
        command.Arguments.Contains("-target:VerifySelectedRestore");

    private static Task<NativeCommandResult> SuccessfulRestore() =>
        Task.FromResult(new NativeCommandResult(NativeTermination.Exited, 0, "", "", 0, null));
}
