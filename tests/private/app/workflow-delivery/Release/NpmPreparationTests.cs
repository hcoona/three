using System.Security.Cryptography;
using System.Text.Json;
using Microsoft.VisualStudio.TestTools.UnitTesting;
using WorkflowDelivery.Platform;
using WorkflowDelivery.Release;
using WorkflowDelivery.Tests.CI;
using GitFixture = WorkflowDelivery.Tests.Repository.GitReaderTests.GitFixture;

namespace WorkflowDelivery.Tests.Release;

[TestClass]
public sealed class NpmPreparationTests(TestContext context)
{
    private static readonly string[] ProductChecks = ["native-input", "test", "build", "pack",
        "contents", "consumer", "original-bytes"];
    private static readonly string[] SmokeChecks = ["native-input", "build", "test", "pack",
        "contents", "consumer", "original-bytes"];
    // Every row varies only the request or controlled native answers and reads one
    // class-owned commit; preparation writes only to the row's own scratch.
    private static GitFixture? shared;
    private static string sharedCommit = "";

    [ClassInitialize]
    public static async Task InitializeAsync(TestContext classContext)
    {
        GitFixture repo = await GitFixture.CreateAsync(classContext.CancellationToken);
        try
        {
            sharedCommit = await Fixture.CommitAsync(repo);
            shared = repo;
        }
        catch { repo.Dispose(); throw; }
    }

    [ClassCleanup]
    public static void Cleanup() => shared?.Dispose();

    [TestMethod]
    [DataRow("node/hcoona-release-smoke-npm-v1")]
    [DataRow(null)]
    public async Task RegisteredVerificationPreservesTheNpmPackageRecipe(string? nativePreset)
    {
        using var repo = await GitFixture.CreateAsync(context.CancellationToken);
        string basis = await Fixture.CommitAsync(repo);
        string revision = await PreparationCheckout.CommitVerificationAsync(repo, "product",
            "node", "npm:@hcoona/hcoona-release-smoke-npm", nativePreset, basis);
        using var fixture = Fixture.Shared(repo, revision);
        if (nativePreset is null)
        {
            InvalidDataException error = await Assert.ThrowsExactlyAsync<InvalidDataException>(
                () => fixture.RunAsync(context.CancellationToken));
            Assert.AreEqual("Unsupported selected npm quality recipe.", error.Message);
            return;
        }

        ReleasePreparationResult result = await fixture.RunAsync(context.CancellationToken);

        Assert.IsEmpty(result.Errors);
        ReleaseCompletion.Validate(result.Prepared);
        CollectionAssert.AreEqual(SmokeChecks, result.Prepared.RequiredChecks);
        ReleaseFile original = Assert.ContainsSingle(result.Prepared.Files);
        Assert.AreEqual(("npm-tarball", "1.2.3", "original/package.tgz"),
            (original.Output, original.Version, original.Path));
    }

    [TestMethod]
    public async Task SelectedPreparationQualifiesOriginalWithoutCiPlan()
    {
        using var fixture = Fixture.Shared(shared!, sharedCommit);

        ReleasePreparationResult result = await fixture.RunAsync(context.CancellationToken);

        Assert.IsEmpty(result.Errors);
        Assert.HasCount(7, result.Prepared.Checks);
        Assert.IsTrue(result.Prepared.Checks.All(check =>
            check.Status == ReleaseCheckStatus.Passed));
        ReleaseFile output = Assert.ContainsSingle(result.Prepared.Files);
        Assert.AreEqual("npm-tarball", output.Output);
        Assert.AreEqual("1.2.3", output.Version);
        Assert.AreEqual("original/package.tgz", output.Path);
        byte[] original = await File.ReadAllBytesAsync(Path.Combine(fixture.Scratch, output.Path),
            context.CancellationToken);
        Assert.AreEqual(original.LongLength, output.Size);
        Assert.AreEqual(Convert.ToHexStringLower(SHA256.HashData(original)), output.Sha256);
        Assert.AreEqual(fixture.Request.Subject, result.Prepared.Subject);
        Assert.IsTrue(result.Prepared.Subject.DryRun);
        Assert.HasCount(1, result.Commands.Where(command =>
            command.Command.Arguments.Contains("pack")));
        NativeCommand installed = result.Commands.Single(command =>
            command.Command.Arguments.Contains("install")).Command;
        Assert.Contains("--offline", installed.Arguments);
        Assert.Contains("--ignore-scripts", installed.Arguments);
        Assert.DoesNotContain("publish", result.Commands.SelectMany(command =>
            command.Command.Arguments));
        foreach (ReleaseCommand command in result.Commands)
        {
            Assert.IsFalse(command.Command.InheritEnvironment);
            Assert.AreEqual(Path.Combine(fixture.Scratch, "home"),
                command.Command.Environment!["HOME"]);
            Assert.IsFalse(command.Command.Environment.ContainsKey("GITHUB_TOKEN"));
            Assert.IsFalse(command.Command.Environment.ContainsKey("NODE_OPTIONS"));
            Assert.IsFalse(command.Command.Environment.ContainsKey("NPM_TOKEN"));
        }
    }

    [TestMethod]
    [DataRow("buddy", "github-packages-npm", "refs/heads/development",
        "@hcoona/hexo-renderer-asciidoc")]
    [DataRow("official", "npmjs", "refs/heads/main", "hexo-renderer-asciidoc")]
    public async Task ProductPreparationQualifiesTheChannelPackageAfterItsOwnTests(
        string channel, string destination, string selectedRef, string package)
    {
        using var fixture = Fixture.Product(shared!, sharedCommit, channel, destination,
            dryRun: false, selectedRef);

        ReleasePreparationResult result = await fixture.RunAsync(context.CancellationToken);

        Assert.IsEmpty(result.Errors);
        CollectionAssert.AreEqual(ProductChecks, result.Prepared.RequiredChecks);
        CollectionAssert.AreEqual(result.Prepared.RequiredChecks,
            result.Prepared.Checks.Select(check => check.Id).ToArray());
        Assert.IsTrue(result.Prepared.Checks.All(check =>
            check.Status == ReleaseCheckStatus.Passed));
        ReleaseFile output = Assert.ContainsSingle(result.Prepared.Files);
        Assert.AreEqual(package, output.Name);
        Assert.AreEqual(fixture.Request.Subject, result.Prepared.Subject);
        if (channel == "official")
        {
            Assert.IsNotNull(result.Prepared.Anchor);
            Assert.Contains("Fixture hexo stable notes.", result.Prepared.Anchor.ReleaseNotes);
            ReleaseFile asset = Assert.ContainsSingle(result.Prepared.Anchor.Assets);
            Assert.AreEqual("hexo-renderer-asciidoc-1.2.3.tgz", asset.Name);
            Assert.AreEqual("1.2.3", asset.Version);
        }
        else Assert.IsNull(result.Prepared.Anchor);
        // The channel name is set in the disposable checkout only when it differs.
        string[] renamed = result.Commands.Where(command => command.Command.Arguments
            .Contains("set")).Select(command => command.Command.Arguments[^1]).ToArray();
        CollectionAssert.AreEqual(channel == "buddy" ? new[] { "name=" + package } : [],
            renamed);
        List<ReleaseCommand> commands = [.. result.Commands];
        int packed = commands.FindIndex(command =>
            command.Command.Arguments.Contains("pack"));
        Assert.IsLessThan(packed, commands.FindLastIndex(command =>
            command.Command.Arguments.Contains("set")));
        Assert.IsLessThan(commands.FindIndex(command => command.Check == "build"),
            commands.FindIndex(command => command.Check == "test"));
        // Registry dependencies resolve from the public registry without credentials.
        NativeCommand installed = result.Commands.Single(command =>
            command.Command.Arguments.Contains("install")).Command;
        Assert.DoesNotContain("--offline", installed.Arguments);
        Assert.Contains("--ignore-scripts", installed.Arguments);
        Assert.Contains("'" + package + "'", result.Commands.Last().Command.Arguments[^1]);
        Assert.DoesNotContain("publish", result.Commands.SelectMany(command =>
            command.Command.Arguments));
    }

    [TestMethod]
    [DataRow("hexo-renderer-asciidoc", "refs/heads/development")]
    [DataRow("hcoona-release-smoke-npm", "refs/heads/main")]
    public async Task OfficialLivePreparationRequiresALiveUnitFromMain(string unit,
        string selectedRef)
    {
        using var fixture = Fixture.Product(shared!, sharedCommit, "official", "npmjs", false,
            selectedRef);
        fixture.Request = fixture.Request with
        {
            Subject = fixture.Request.Subject with
            { Unit = unit }
        };

        await Assert.ThrowsExactlyAsync<InvalidDataException>(() =>
            fixture.RunAsync(context.CancellationToken));
        Assert.IsFalse(Directory.EnumerateFileSystemEntries(fixture.Scratch).Any());
    }

    [TestMethod]
    [DataRow("test")]
    [DataRow("consumer")]
    public async Task FailedQualificationRetainsFailureAndStopsDependentWork(string failed)
    {
        using var fixture = Fixture.Shared(shared!, sharedCommit);
        fixture.Fail = failed;

        ReleasePreparationResult result = await fixture.RunAsync(context.CancellationToken);

        Assert.IsEmpty(result.Prepared.Files);
        Assert.AreEqual(ReleaseCheckStatus.Failed,
            result.Prepared.Checks.Single(check => check.Id == failed).Status);
        Assert.IsNotEmpty(result.Errors);
        Assert.IsFalse(result.Prepared.Checks.Any(check => check.Id == "original-bytes" &&
            check.Status == ReleaseCheckStatus.Passed));
        Assert.IsFalse(result.Commands.Any(command =>
            Array.IndexOf(result.Prepared.RequiredChecks, command.Check) >
                Array.IndexOf(result.Prepared.RequiredChecks, failed)));
    }

    [TestMethod]
    public async Task NativeVersionDisagreementCannotQualifyOrInstallPackage()
    {
        using var fixture = Fixture.Shared(shared!, sharedCommit);
        fixture.ExpectedVersion = "9.9.9";

        ReleasePreparationResult result = await fixture.RunAsync(context.CancellationToken);

        Assert.IsEmpty(result.Prepared.Files);
        Assert.AreEqual(ReleaseCheckStatus.Failed,
            result.Prepared.Checks.Single(check => check.Id == "contents").Status);
        Assert.IsFalse(result.Commands.Any(command =>
            command.Command.Arguments.Contains("install")));
        Assert.Contains("version", Assert.ContainsSingle(result.Errors));
    }

    [TestMethod]
    public async Task ConsumerCannotModifyQualifiedOriginal()
    {
        using var fixture = Fixture.Shared(shared!, sharedCommit);
        fixture.MutateOriginal = true;

        ReleasePreparationResult result = await fixture.RunAsync(context.CancellationToken);

        Assert.IsEmpty(result.Prepared.Files);
        Assert.AreEqual(ReleaseCheckStatus.Failed,
            result.Prepared.Checks.Single(check => check.Id == "original-bytes").Status);
        Assert.Contains("changed", Assert.ContainsSingle(result.Errors));
    }

    [TestMethod]
    public async Task MissingNativeArchiveCannotBecomeQualifiedOutput()
    {
        using var fixture = Fixture.Shared(shared!, sharedCommit);
        fixture.OmitArchive = true;
        ReleasePreparationResult result = await fixture.RunAsync(context.CancellationToken);
        Assert.IsEmpty(result.Prepared.Files);
        Assert.AreEqual(ReleaseCheckStatus.Failed,
            result.Prepared.Checks.Single(check => check.Id == "pack").Status);
        Assert.IsNotEmpty(result.Errors);
        Assert.IsFalse(result.Commands.Any(command =>
            command.Command.Arguments.Contains("install")));
    }

    [TestMethod]
    public async Task CancelledQualificationStopsRemainingWorkAndCannotSucceed()
    {
        using var fixture = Fixture.Shared(shared!, sharedCommit);
        fixture.CancelCheck = "build";
        ReleasePreparationResult result = await fixture.RunAsync(context.CancellationToken);
        Assert.IsEmpty(result.Prepared.Files);
        Assert.AreEqual(ReleaseCheckStatus.Cancelled,
            result.Prepared.Checks.Single(check => check.Id == "build").Status);
        Assert.IsTrue(result.Prepared.Checks.Skip(2).All(check =>
            check.Status == ReleaseCheckStatus.Skipped));
        Assert.IsFalse(result.Commands.Any(command => command.Command.Arguments.Contains("pack")));
    }

    // Each row breaks one distinct invariant between the native answer and the fixture's own
    // committed root selection; the message names the tool and the failed condition.
    [TestMethod]
    [DataRow("node", "0.0.0", "differs from the committed locked selection")]
    [DataRow("pnpm", null, "is not active")]
    public async Task ToolOutsideCommittedSelectionBlocksPreparationBeforeProductCode(
        string tool, string? readback, string condition)
    {
        using var fixture = Fixture.Shared(shared!, sharedCommit);
        fixture.IsActive = candidate => candidate != tool || readback is not null;
        fixture.ReadVersion = candidate => candidate == tool ? readback : null;
        ReleasePreparationResult result = await fixture.RunAsync(context.CancellationToken);
        Assert.IsEmpty(result.Prepared.Files);
        Assert.AreEqual(ReleaseCheckStatus.Failed, result.Prepared.Checks[0].Status);
        Assert.IsTrue(result.Prepared.Checks.Skip(1).All(check =>
            check.Status == ReleaseCheckStatus.Skipped));
        Assert.IsFalse(result.Commands.Any(command => command.Check == "build"));
        string error = Assert.ContainsSingle(result.Errors);
        Assert.Contains(" " + tool + " ", error);
        Assert.Contains(condition, error);
    }

    [TestMethod]
    public async Task BuildDeadlineRemainsVisibleInRequiredQualification()
    {
        using var fixture = Fixture.Shared(shared!, sharedCommit);
        fixture.Termination = NativeTermination.TimedOut;
        fixture.TerminationCheck = "build";
        ReleasePreparationResult result = await fixture.RunAsync(context.CancellationToken);
        Assert.AreEqual(ReleaseCheckStatus.TimedOut,
            result.Prepared.Checks.Single(check => check.Id == "build").Status);
        Assert.AreEqual(NativeTermination.TimedOut,
            result.Commands.Last(command => command.Check == "build").Result.Termination);
        Assert.IsEmpty(result.Prepared.Files);
        Assert.IsTrue(result.Prepared.Checks.Skip(2).All(check =>
            check.Status == ReleaseCheckStatus.Skipped));
    }

    private sealed class Fixture(GitFixture repository, ReleasePreparationRequest request)
        : IDisposable
    {
        internal ReleasePreparationRequest Request { get; set; } = request;
        internal string Scratch => Request.Scratch;
        internal string? Fail { get; set; }
        internal string ExpectedVersion { get; set; } = "1.2.3";
        internal bool MutateOriginal { get; set; }
        internal bool OmitArchive { get; set; }
        internal string? CancelCheck { get; set; }
        internal Func<string, bool>? IsActive { get; set; }
        internal Func<string, string?>? ReadVersion { get; set; }
        internal NativeTermination? Termination { get; set; }
        internal string TerminationCheck { get; set; } = "build";
        private string? archive;
        private const string Hexo = "hexo-renderer-asciidoc";
        private string? packageName;
        private bool IsProduct => Request.Subject.Unit == Hexo;

        // Reads a class-owned committed repository; the row owns only its scratch.
        internal static Fixture Shared(GitFixture repository, string commit) => new(repository,
            new(new(commit, "refs/heads/development", "hcoona-release-smoke-npm",
                "product/workflow-delivery.release-unit.yml", "official", "npmjs", true),
                repository.Directory,
                Directory.CreateTempSubdirectory("workflow-release-").FullName));

        internal static Fixture Product(GitFixture repository, string commit, string channel,
            string destination, bool dryRun, string selectedRef) => new(repository,
            new(new(commit, selectedRef, "hexo-renderer-asciidoc",
                "hexo/workflow-delivery.release-unit.yml", channel, destination, dryRun),
                repository.Directory,
                Directory.CreateTempSubdirectory("workflow-release-").FullName));

        internal static async Task<string> CommitAsync(GitFixture repository)
        {
            await repository.SetAsync("product/package.json", NodeExecutionFixture.Metadata);
            await repository.SetAsync("product/CHANGELOG.md", """
                # Changelog

                ## [9.9.9] - 2026-04-20

                - Fixture disagreement version notes.

                ## [1.2.3] - 2026-04-20

                - Fixture smoke npm release notes.
                """);
            await repository.SetAsync("product/workflow-delivery.release-unit.yml", """
                schema: workflow-delivery/v3/release-unit
                release-unit: hcoona-release-smoke-npm
                builds:
                  - id: npm-package
                    definition: node/npm-package-v1
                    entry-point: package.json
                    outputs:
                      - id: npm-tarball
                        role: primary-package
                        kind: npm-tarball
                """);
            await repository.SetAsync("product/workflow-delivery.quality.yml", """
                schema: workflow-delivery/v3/quality-selection
                ecosystems:
                  node:
                    preset: node/hcoona-release-smoke-npm-v1
                """);
            await repository.SetAsync("hexo/package.json", "{\"name\":\"hexo-renderer-asciidoc\"}");
            await repository.SetAsync("hexo/CHANGELOG.md", """
                # Changelog

                ## [Unreleased]

                - Fixture hexo prerelease notes.

                ## [1.2.3] - 2026-04-20

                - Fixture hexo stable notes.
                """);
            await repository.SetAsync("hexo/workflow-delivery.release-unit.yml", """
                schema: workflow-delivery/v3/release-unit
                release-unit: hexo-renderer-asciidoc
                builds:
                  - id: npm-package
                    definition: node/npm-package-v1
                    entry-point: package.json
                    outputs:
                      - id: npm-tarball
                        role: primary-package
                        kind: npm-tarball
                """);
            await repository.SetAsync("hexo/workflow-delivery.quality.yml", """
                schema: workflow-delivery/v3/quality-selection
                ecosystems:
                  node:
                    preset: node/hcoona-release-smoke-npm-v1
                """);
            // The fake answers from the actual committed root tool configuration.
            await repository.SetAsync("mise.toml", RepositoryToolSelection.MiseToml);
            await repository.SetAsync("mise.lock", RepositoryToolSelection.MiseLock);
            foreach (string path in new[] { "pnpm-lock.yaml", "pnpm-workspace.yaml" })
                await repository.SetAsync(path, "committed native fixture");
            string commit = await repository.CommitAsync();
            await repository.GitAsync("reset", "--hard", commit);
            return commit;
        }

        internal Task<ReleasePreparationResult> RunAsync(CancellationToken token) =>
            NpmPreparation.PrepareAsync(Request, ExecuteAsync,
                (_, _, _, _) => ExpectedVersion, token);

        private Task<NativeCommandResult> ExecuteAsync(NativeCommand command,
            CancellationToken token)
        {
            token.ThrowIfCancellationRequested();
            string[] args = command.Arguments;
            if (packageName is null && !IsProduct) packageName = "@hcoona/hcoona-release-smoke-npm";
            string operation = args.Contains("pack") ? "pack" : args.Contains("install")
                ? "consumer" : args.Contains("pkg") && !args.Contains("publishConfig.directory")
                    ? "contents" : args[^1];
            if (operation == Fail)
                return Task.FromResult(NodeExecutionFixture.Failure());
            if (operation == CancelCheck) throw new OperationCanceledException(token);
            if ((TerminationCheck == "build" && operation == "build" ||
                TerminationCheck == "native-input" && command.Executable == "mise") &&
                Termination is { } termination)
                return Task.FromResult(new NativeCommandResult(termination, null, "", "", 1,
                    "Native operation stopped."));
            string output = "";
            if (command.Executable == "mise")
            {
                string tool = args[^1];
                output = JsonSerializer.Serialize(new[] { new
                {
                    version = Selected(tool),
                    requested_version = RepositoryToolSelection.Requested(File.ReadAllText(
                        Path.Combine(repository.Directory, "mise.toml")), tool),
                    active = IsActive?.Invoke(tool) ?? true,
                    source = new
                    {
                        type = "mise.toml",
                        path = Path.Combine(repository.Directory, "mise.toml"),
                    },
                } });
            }
            else if (args.Contains("--version"))
            {
                string tool = command.Executable;
                output = ReadVersion?.Invoke(tool)
                    ?? (tool == "node" ? "v" : "") + Selected(tool);
            }
            else if (args.Contains("pkg") && args.Contains("set"))
                packageName = args[^1]["name=".Length..];
            else if (args.Contains("pkg"))
                output = args.Contains("publishConfig.directory")
                    ? JsonSerializer.Serialize(new
                    {
                        name = IsProduct ? Hexo : packageName,
                        scripts = new { build = "native build", test = "native test" }
                    })
                    : IsProduct ? JsonSerializer.Serialize(new
                    {
                        name = packageName ?? Hexo,
                        version = ExpectedVersion,
                        type = "module",
                        main = "./dist/index.cjs",
                        dependencies = new Dictionary<string, string>
                        { ["@asciidoctor/core"] = "4.1.1" },
                        peerDependencies = new Dictionary<string, string>
                        { ["hexo"] = ">=8.0.0" },
                    }) : NodeExecutionFixture.Metadata;
            else if (args.Contains("pack"))
            {
                archive = args[^1];
                if (!OmitArchive)
                    PackageArchiveFixture.Write(archive, PackageArchiveFixture.Required());
            }
            else if (command.Executable == "node" && args.Contains("--eval") && MutateOriginal)
                File.AppendAllText(archive!, "changed original bytes");
            return Task.FromResult(NodeExecutionFixture.Success(output));
        }

        // The fixture's own committed root lock selects each tool.
        private string Selected(string tool) => RepositoryToolSelection.Locked(
            File.ReadAllText(Path.Combine(repository.Directory, "mise.lock")), tool);

        public void Dispose() => PreparationCheckout.Delete(Scratch);
    }
}
