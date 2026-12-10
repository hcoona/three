using System.Text.Json;
using Microsoft.VisualStudio.TestTools.UnitTesting;
using WorkflowDelivery.CI;
using WorkflowDelivery.Repository;
using GitFixture = WorkflowDelivery.Tests.Repository.GitReaderTests.GitFixture;

namespace WorkflowDelivery.Tests.Repository;

[TestClass]
public sealed class NodeRepositoryReaderTests(TestContext context)
{
    private static readonly JsonSerializerOptions NativeJsonOptions = new()
    { DefaultIgnoreCondition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull };
    private const string Project = "src/private/app/im-acp-gateway/poc/telegram-bot-verifier";
    private const string Worker = "src/private/app/cloudflare-worker-deployer";
    private static readonly string[] SetupInputs =
        ["package.json", "pnpm-workspace.yaml", "pnpm-lock.yaml", "mise.toml", "mise.lock"];

    [TestMethod]
    public async Task ReadIgnoresUncommittedUnitAndKeepsUnversionedRoster()
    {
        using var repo = await GitFixture.CreateAsync(context.CancellationToken);
        foreach (string path in SetupInputs)
            await repo.SetAsync(path);
        await repo.SetAsync(".gitignore", "ignored/\n");
        await repo.SetAsync(Project + "/package.json", "{}");
        string commit = await repo.CommitAsync();
        await repo.GitAsync("reset", "--hard", commit);
        Directory.CreateDirectory(Path.Combine(repo.Directory, "ignored"));
        await File.WriteAllTextAsync(Path.Combine(repo.Directory,
            "ignored/workflow-delivery.release-unit.yml"), "malformed ignored declaration",
            context.CancellationToken);
        await File.WriteAllTextAsync(Path.Combine(repo.Directory,
            Project + "/workflow-delivery.release-unit.yml"), "malformed untracked declaration",
            context.CancellationToken);
        GitRevision revision = await new GitReader(repo.Directory).ReadAsync(commit,
            context.CancellationToken);
        GitMaterialization checkout = await GitMaterialization.BindAsync(repo.Directory, revision,
            context.CancellationToken);
        var reader = new NodeRepositoryReader(checkout, (arguments, token) =>
            NativeAnswer(repo.Directory, Project, arguments, token));

        NodeRevisionInputs inputs = await reader.ReadAsync(context.CancellationToken);

        Assert.AreEqual(commit, inputs.Revision.Commit);
        Assert.HasCount(2, inputs.Graph.Projects);
        Assert.AreEqual(Project, Assert.ContainsSingle(inputs.Graph.Projects.Where(project =>
            project.Directory != ".")).Directory);
        Assert.IsEmpty(inputs.Versions);
        Assert.IsNull(inputs.Quality[Project]);
        Assert.IsEmpty(inputs.Units);
        foreach (string path in SetupInputs)
            Assert.AreEqual(Project, Assert.ContainsSingle(inputs.OperationInputs.Single(input =>
                input.Path == path).Consumers));
        foreach (string path in new[] { "biome.jsonc", ".gitignore", ".ignore" })
            Assert.AreEqual(Project, Assert.ContainsSingle(inputs.OperationInputs.Single(input =>
                input.Path == path).Consumers));
        Assert.DoesNotContain(".editorconfig", inputs.OperationInputs.Select(input => input.Path));
        Assert.DoesNotContain("LICENSE", inputs.OperationInputs.Select(input => input.Path));
    }

    [TestMethod]
    public async Task ReadSurfacesControlledNativeQueryFailure()
    {
        using var repo = await GitFixture.CreateAsync(context.CancellationToken);
        string commit = await repo.CommitAsync();
        await repo.GitAsync("reset", "--hard", commit);
        GitRevision revision = await new GitReader(repo.Directory).ReadAsync(commit,
            context.CancellationToken);
        GitMaterialization checkout = await GitMaterialization.BindAsync(repo.Directory, revision,
            context.CancellationToken);
        var reader = new NodeRepositoryReader(checkout,
            (_, _) => Task.FromException<string>(
                new TimeoutException("controlled native deadline")));

        TimeoutException error = await Assert.ThrowsExactlyAsync<TimeoutException>(() =>
            reader.ReadAsync(context.CancellationToken));

        Assert.AreEqual("controlled native deadline", error.Message);
    }

    [TestMethod]
    public async Task ReadRejectsUnknownNativeScriptInputScope()
    {
        using var repo = await GitFixture.CreateAsync(context.CancellationToken);
        string commit = await repo.CommitAsync();
        await repo.GitAsync("reset", "--hard", commit);
        GitRevision revision = await new GitReader(repo.Directory).ReadAsync(commit,
            context.CancellationToken);
        GitMaterialization checkout = await GitMaterialization.BindAsync(repo.Directory, revision,
            context.CancellationToken);
        var reader = new NodeRepositoryReader(checkout, (arguments, token) =>
            NativeAnswer(repo.Directory, "src/unknown", arguments, token));

        InvalidDataException error = await Assert.ThrowsExactlyAsync<InvalidDataException>(() =>
            reader.ReadAsync(context.CancellationToken));

        Assert.Contains("Unresolved Node script input scope: src/unknown", error.Message);
    }

    [TestMethod]
    public async Task ReadBindsWorkerInputsToTheDeployerAndSelectsTheirConsumer()
    {
        string[] workerInputs =
        [
            Worker + "/src/index.js",
            "src/private/app/r2-oidc-broker/package.json",
            "src/private/app/r2-oidc-broker/src/index.js",
            "src/private/app/r2-oidc-broker/src/nested/module.js",
            "tests/private/app/cloudflare-worker-deployer/deployment.test.mjs",
            "tests/private/app/cloudflare-worker-deployer/nested/candidate.json",
        ];
        string[] unrelatedInputs =
        [
            "src/private/app/r2-oidc-broker/README.md",
            "src/private/app/r2-oidc-broker/src-other/index.js",
            "tests/private/app/cloudflare-worker-deployer-other/example.test.mjs",
        ];
        using var repo = await GitFixture.CreateAsync(context.CancellationToken);
        foreach (string path in SetupInputs)
            await repo.SetAsync(path);
        foreach (string path in new[] { Worker + "/package.json", Project + "/package.json" })
            await repo.SetAsync(path, "{}");
        foreach (string path in workerInputs.Concat(unrelatedInputs))
            await repo.SetAsync(path, "example");
        string commit = await repo.CommitAsync();
        await repo.GitAsync("reset", "--hard", commit);
        GitRevision revision = await new GitReader(repo.Directory).ReadAsync(commit,
            context.CancellationToken);
        GitMaterialization checkout = await GitMaterialization.BindAsync(repo.Directory, revision,
            context.CancellationToken);
        var reader = new NodeRepositoryReader(checkout, (arguments, token) =>
            NativeAnswer(repo.Directory, [Worker, Project], arguments, token));

        NodeRevisionInputs inputs = await reader.ReadAsync(context.CancellationToken);
        RepositoryFacts facts = NodeFactsAssembler.Assemble(inputs);

        foreach (string path in workerInputs)
        {
            Dictionary<string, HashSet<SelectionReason>> selected = ImpactPlanner.SelectProjects(
                new(facts, facts, [path], false));
            Assert.AreEqual(Worker, Assert.ContainsSingle(selected.Keys), path);
            Assert.Contains(new SelectionReason(path, commit, Worker), selected[Worker], path);
            if (!path.StartsWith(Worker + "/", StringComparison.Ordinal))
            {
                AssertConsumers(inputs, path, Worker);
                RepositoryFacts absent = facts with
                {
                    Revision = new string('f', 40),
                    SharedInputs = [.. facts.SharedInputs.Where(input => input.Path != path)],
                };
                Dictionary<string, HashSet<SelectionReason>> added = ImpactPlanner.SelectProjects(
                    new(absent, facts, [path], false));
                Dictionary<string, HashSet<SelectionReason>> deleted = ImpactPlanner.SelectProjects(
                    new(facts, absent, [path], false));
                Assert.AreEqual(Worker, Assert.ContainsSingle(added.Keys), path);
                Assert.AreEqual(Worker, Assert.ContainsSingle(deleted.Keys), path);
                Assert.Contains(new SelectionReason(path, commit, Worker), added[Worker], path);
                Assert.Contains(new SelectionReason(path, commit, Worker), deleted[Worker], path);
            }
        }
        foreach (string path in unrelatedInputs)
        {
            Assert.DoesNotContain(path, inputs.OperationInputs.Select(input => input.Path));
            InvalidDataException error = Assert.ThrowsExactly<InvalidDataException>(() =>
                ImpactPlanner.SelectProjects(new(facts, facts, [path], false)));
            Assert.Contains("Unresolved changed path: " + path, error.Message);
        }
    }

    [TestMethod]
    public async Task ReadStillRejectsUnknownNodeScopeAlongsideTheWorker()
    {
        using var repo = await GitFixture.CreateAsync(context.CancellationToken);
        await repo.SetAsync(Worker + "/package.json", "{}");
        string commit = await repo.CommitAsync();
        await repo.GitAsync("reset", "--hard", commit);
        GitRevision revision = await new GitReader(repo.Directory).ReadAsync(commit,
            context.CancellationToken);
        GitMaterialization checkout = await GitMaterialization.BindAsync(repo.Directory, revision,
            context.CancellationToken);
        var reader = new NodeRepositoryReader(checkout, (arguments, token) =>
            NativeAnswer(repo.Directory, [Worker, "src/unknown"], arguments, token));

        InvalidDataException error = await Assert.ThrowsExactlyAsync<InvalidDataException>(() =>
            reader.ReadAsync(context.CancellationToken));

        Assert.Contains("Unresolved Node script input scope: src/unknown", error.Message);
    }


    [TestMethod]
    [DataRow(null)]
    [DataRow(".npmrc")]
    [DataRow(".pnpmfile.mjs")]
    [DataRow(".pnpmfile.cjs")]
    [DataRow("pnpmfile.cjs")]
    public async Task ReadRejectsMissingSetupOrAdditionalConfiguration(string? configuration)
    {
        bool additionalConfiguration = configuration is not null;
        using var repo = await GitFixture.CreateAsync(context.CancellationToken);
        foreach (string path in SetupInputs)
            if (additionalConfiguration || path != "mise.lock")
                await repo.SetAsync(path);
        await repo.SetAsync(Project + "/package.json", "{}");
        if (additionalConfiguration)
            await repo.SetAsync(configuration!, "opaque unsupported configuration");
        string commit = await repo.CommitAsync();
        await repo.GitAsync("reset", "--hard", commit);
        GitRevision revision = await new GitReader(repo.Directory).ReadAsync(commit,
            context.CancellationToken);
        GitMaterialization checkout = await GitMaterialization.BindAsync(repo.Directory, revision,
            context.CancellationToken);
        var reader = new NodeRepositoryReader(checkout, (arguments, token) =>
            NativeAnswer(repo.Directory, Project, arguments, token));

        InvalidDataException error = await Assert.ThrowsExactlyAsync<InvalidDataException>(() =>
            reader.ReadAsync(context.CancellationToken));

        Assert.AreEqual(additionalConfiguration
            ? "Unsupported additional Node configuration: " + configuration
            : "Missing committed Node setup input: mise.lock", error.Message);
    }

    // A root hook can narrow PNPM membership to the root alone; the root hook files are still
    // checked when no other member is reported.
    [TestMethod]
    public async Task ReadRejectsRootHookWhenMembershipIsRootOnly()
    {
        using var repo = await GitFixture.CreateAsync(context.CancellationToken);
        foreach (string path in SetupInputs)
            await repo.SetAsync(path);
        await repo.SetAsync(Project + "/package.json", "{}");
        await repo.SetAsync(".pnpmfile.mjs", "export const hooks = {}");
        string commit = await repo.CommitAsync();
        await repo.GitAsync("reset", "--hard", commit);
        GitRevision revision = await new GitReader(repo.Directory).ReadAsync(commit,
            context.CancellationToken);
        GitMaterialization checkout = await GitMaterialization.BindAsync(repo.Directory, revision,
            context.CancellationToken);
        var reader = new NodeRepositoryReader(checkout, (arguments, token) =>
            NativeAnswer(repo.Directory, Array.Empty<string>(), arguments, token));

        InvalidDataException error = await Assert.ThrowsExactlyAsync<InvalidDataException>(() =>
            reader.ReadAsync(context.CancellationToken));

        Assert.AreEqual("Unsupported additional Node configuration: .pnpmfile.mjs",
            error.Message);
    }

    // The reader identifies the fixture by package name, so only its current location runs.
    [TestMethod]
    [DataRow("tests/private/app/workflow-delivery/fixtures/products/hcoona-release-smoke-npm")]
    public async Task ReadRejectsUncommittedNativeVersionConfiguration(string product)
    {
        using var repo = await GitFixture.CreateAsync(context.CancellationToken);
        foreach (string path in SetupInputs)
            await repo.SetAsync(path);
        await repo.SetAsync(product + "/package.json", "{}");
        await repo.SetAsync(product + "/version.json",
            "{\"version\":\"1.2\",\"pathFilters\":[\".\"]}");
        string commit = await repo.CommitAsync();
        await repo.GitAsync("reset", "--hard", commit);
        await File.WriteAllTextAsync(Path.Combine(repo.Directory, product + "/version.txt"), "9.9",
            context.CancellationToken);
        GitRevision revision = await new GitReader(repo.Directory).ReadAsync(commit,
            context.CancellationToken);
        GitMaterialization checkout = await GitMaterialization.BindAsync(repo.Directory, revision,
            context.CancellationToken);
        var reader = new NodeRepositoryReader(checkout, (arguments, token) =>
            NativeAnswer(repo.Directory, product, arguments, token));

        InvalidDataException error = await Assert.ThrowsExactlyAsync<InvalidDataException>(() =>
            reader.ReadAsync(context.CancellationToken));

        Assert.Contains("Uncommitted native version configuration", error.Message);
        Assert.Contains(product + "/version.txt", error.Message);
    }


    // The reader identifies the fixture by package name, so only its current location runs.
    [TestMethod]
    [DataRow("tests/private/app/workflow-delivery/fixtures/products/hcoona-release-smoke-npm")]
    public async Task ReadKeepsCurrentProductLegalInputConsumers(string fixture)
    {
        string[] products =
        [
            fixture,
            "src/public/lib/hexo-renderer-asciidoc",
            "src/public/lib/steam-account-history-to-csv",
        ];
        string[] pocs =
        [
            Project,
            "src/private/app/im-acp-gateway/poc/telegram-topic-session-bridge",
            "src/private/app/im-acp-gateway/poc/wechat-ilink-verifier",
        ];
        string[] projects = [.. products, .. pocs];
        using var repo = await GitFixture.CreateAsync(context.CancellationToken);
        foreach (string path in SetupInputs)
            await repo.SetAsync(path);
        foreach (string product in products)
        {
            await repo.SetAsync(product + "/package.json", "{}");
            await repo.SetAsync(product + "/version.json",
                "{\"version\":\"1.2\",\"pathFilters\":[\".\"]}");
        }
        foreach (string poc in pocs)
            await repo.SetAsync(poc + "/package.json", "{}");
        await repo.SetAsync(".gitignore", "ignored/\n");
        foreach (string path in new[] { "LICENSE", "COPYING", "COPYING.LESSER",
            "LICENSES/LGPL-3.0-linking-exception.txt", "LICENSES/notice.txt" })
            await repo.SetAsync(path);
        string commit = await repo.CommitAsync();
        await repo.GitAsync("reset", "--hard", commit);
        GitRevision revision = await new GitReader(repo.Directory).ReadAsync(commit,
            context.CancellationToken);
        GitMaterialization checkout = await GitMaterialization.BindAsync(repo.Directory, revision,
            context.CancellationToken);
        var reader = new NodeRepositoryReader(checkout, (arguments, token) =>
            NativeAnswer(repo.Directory, projects, arguments, token));

        NodeRevisionInputs inputs = await reader.ReadAsync(context.CancellationToken);

        Assert.HasCount(3, inputs.Versions);
        AssertConsumers(inputs, "LICENSE", products[0], products[1]);
        AssertConsumers(inputs, "COPYING", products[1], products[2]);
        AssertConsumers(inputs, "COPYING.LESSER", products[1], products[2]);
        AssertConsumers(inputs, "LICENSES/LGPL-3.0-linking-exception.txt",
            products[1], products[2]);
        AssertConsumers(inputs, "LICENSES/notice.txt", products[2]);
        AssertConsumers(inputs, "biome.jsonc", products[1], pocs[0], pocs[1], pocs[2]);
        AssertConsumers(inputs, ".gitignore", products[1], pocs[0], pocs[1], pocs[2]);
        AssertConsumers(inputs, ".ignore", products[1], pocs[0], pocs[1], pocs[2]);
        AssertConsumers(inputs, ".editorconfig", products[1]);
        Assert.DoesNotContain(".ignore", inputs.Revision.Entries.Select(entry => entry.Path));
    }

    private static void AssertConsumers(NodeRevisionInputs inputs, string path,
        params string[] consumers) => CollectionAssert.AreEquivalent(consumers,
            inputs.OperationInputs.Single(input => input.Path == path).Consumers);

    private static Task<string> NativeAnswer(string root, string project, string[] arguments,
        CancellationToken token) => NativeAnswer(root, [project], arguments, token);

    private static Task<string> NativeAnswer(string root, string[] projects, string[] arguments,
        CancellationToken token)
    {
        token.ThrowIfCancellationRequested();
        if (arguments[0] == "config")
            return Task.FromResult(arguments[2] == "shared-workspace-lockfile" ? "true" : "null");
        if (arguments[0] == "--dir")
            return Task.FromResult("");
        string[] directories = [".", .. projects];
        int filter = Array.IndexOf(arguments, "--filter");
        if (filter >= 0)
        {
            string selector = arguments[filter + 1];
            directories = [selector.EndsWith("...", StringComparison.Ordinal)
                ? selector[3..^4] : selector[3..^1]];
        }
        return Task.FromResult(JsonSerializer.Serialize(directories.Select(directory => new
        {
            path = Path.GetFullPath(directory, root),
            name = directory.EndsWith("/hcoona-release-smoke-npm", StringComparison.Ordinal)
                ? NodeRepositoryReader.FixtureName : null,
            dependencies = new Dictionary<string, object>(),
        }), NativeJsonOptions));
    }

    private static GitFixture? scriptsRepo;
    private static GitMaterialization? scriptsCheckout;

    [ClassInitialize]
    public static async Task InitializeAsync(TestContext classContext)
    {
        GitFixture repo = await GitFixture.CreateAsync(classContext.CancellationToken);
        try
        {
            string revision = await repo.CommitAsync();
            await repo.GitAsync("reset", "--hard", revision);
            scriptsCheckout = await GitMaterialization.BindAsync(repo.Directory, revision,
                classContext.CancellationToken);
            scriptsRepo = repo;
        }
        catch { repo.Dispose(); throw; }
    }

    [ClassCleanup]
    public static void Cleanup() => scriptsRepo?.Dispose();

    [TestMethod]
    [DataRow(".")]
    [DataRow("packages/space project")]
    public async Task ScriptsPreserveOpaqueCommandsAndDiscoveredIdentity(string directory)
    {
        const string command = "opaque $VALUE; pnpm run other && echo \"雪\"\nsecond line";
        string root = scriptsCheckout!.Root;
        string[]? actualArguments = null;
        var reader = new NodeRepositoryReader(scriptsCheckout!, (arguments, token) =>
        {
            token.ThrowIfCancellationRequested();
            actualArguments = arguments;
            return Task.FromResult(JsonSerializer.Serialize(new Dictionary<string, string>
            { ["build"] = command, ["test"] = "" }));
        });

        PnpmScripts value = await reader.ScriptsAsync(new(directory, null, []),
            context.CancellationToken);

        Assert.AreEqual(directory, value.Directory);
        Assert.HasCount(2, value.Scripts);
        Assert.AreEqual(command, value.Scripts["build"]);
        Assert.AreEqual("", value.Scripts["test"]);
        CollectionAssert.AreEqual(new[] { "--dir", Path.GetFullPath(directory, root),
            "pkg", "get", "scripts", "--json" }, actualArguments);
    }

    [TestMethod]
    [DataRow("")]
    [DataRow(" \n")]
    [DataRow("{}")]
    public async Task ScriptsAcceptAbsentOrEmptyNativeOutput(string output)
    {
        var reader = new NodeRepositoryReader(scriptsCheckout!, (_, _) => Task.FromResult(output));

        PnpmScripts value = await reader.ScriptsAsync(new(".", null, []),
            context.CancellationToken);

        Assert.AreEqual(".", value.Directory);
        Assert.IsEmpty(value.Scripts);
    }

    [TestMethod]
    [DataRow("null")]
    [DataRow("[]")]
    [DataRow("{\"build\":null}")]
    [DataRow("{\"build\":42}")]
    [DataRow("{\"build\":{},\"test\":\"opaque\"}")]
    [DataRow("{\"build\":\"one\",\"build\":\"two\"}")]
    public async Task ScriptsRejectMalformedOrAmbiguousNativeOutput(string output)
    {
        var reader = new NodeRepositoryReader(scriptsCheckout!, (_, _) => Task.FromResult(output));

        await Assert.ThrowsExactlyAsync<InvalidDataException>(() => reader.ScriptsAsync(
            new("packages/project", null, []), context.CancellationToken));
    }

    [TestMethod]
    public async Task ScriptsRejectInvalidNativeJson()
    {
        var reader = new NodeRepositoryReader(scriptsCheckout!, (_, _) => Task.FromResult("{"));

        await Assert.ThrowsAsync<JsonException>(() => reader.ScriptsAsync(
            new("packages/project", null, []), context.CancellationToken));
    }

    [TestMethod]
    [DataRow("../outside")]
    [DataRow("/outside")]
    [DataRow("packages/../outside")]
    [DataRow("packages\\outside")]
    public async Task ScriptsRejectInvalidDiscoveredDirectory(string directory)
    {
        var reader = new NodeRepositoryReader(scriptsCheckout!, (_, _) =>
            throw new AssertFailedException("Invalid scope must not reach the native query."));

        await Assert.ThrowsExactlyAsync<InvalidDataException>(() => reader.ScriptsAsync(
            new(directory, null, []), context.CancellationToken));
    }

    [TestMethod]
    public async Task ScriptsPropagateNativeFailureAndCancellation()
    {
        var failure = new InvalidDataException("native failure");
        var reader = new NodeRepositoryReader(scriptsCheckout!,
            (_, _) => Task.FromException<string>(failure));

        InvalidDataException actual = await Assert.ThrowsExactlyAsync<InvalidDataException>(
            () => reader.ScriptsAsync(new(".", null, []), context.CancellationToken));

        Assert.AreSame(failure, actual);
        using var cancellation = CancellationTokenSource.CreateLinkedTokenSource(
            context.CancellationToken);
        cancellation.Cancel();
        await Assert.ThrowsExactlyAsync<OperationCanceledException>(
            () => reader.ScriptsAsync(new(".", null, []), cancellation.Token));
    }

    [TestMethod]
    public async Task ScriptsRejectCancellationAfterNativeQuery()
    {
        using var cancellation = CancellationTokenSource.CreateLinkedTokenSource(
            context.CancellationToken);
        var reader = new NodeRepositoryReader(scriptsCheckout!, (_, _) =>
        {
            cancellation.Cancel();
            return Task.FromResult("{}");
        });

        await Assert.ThrowsExactlyAsync<OperationCanceledException>(
            () => reader.ScriptsAsync(new(".", null, []), cancellation.Token));
    }
}
