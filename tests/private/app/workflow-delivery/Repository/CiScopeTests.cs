using System.Text.Json;
using System.Text.Json.Nodes;
using WorkflowDelivery.CI;
using WorkflowDelivery.CI.Callers;
using WorkflowDelivery.Ecosystems;
using WorkflowDelivery.Platform;
using WorkflowDelivery.Repository;
using GitFixture = WorkflowDelivery.Tests.Repository.GitReaderTests.GitFixture;

namespace WorkflowDelivery.Tests.Repository;

[TestClass]
public sealed class CiScopeTests
{
    private const string Codeowners = ".github/CODEOWNERS";

    [TestMethod]
    public async Task DeletionOnlyDocumentationClassificationSkipsCandidateDiscovery()
    {
        var token = CancellationToken.None;
        using var repo = await GitFixture.CreateAsync(token);
        await repo.SetAsync(Codeowners, "* @owner");
        await repo.SetAsync("docs/strategy.md", "A possible documentation proposal.");
        string basis = await repo.CommitAsync();
        await repo.GitAsync("reset", "--hard", basis);
        GitMaterialization before = await GitMaterialization.BindHeadAsync(repo.Directory, token);
        ScopeCoordinate[] basisOwners = await CiScope.OwnersAsync(before, [Codeowners], [],
            (_, _) => Task.FromResult("[]"), (_, _) => Task.FromResult("[]"), token);
        Assert.AreEqual("native-codeowners-routing",
            Assert.ContainsSingle(Assert.ContainsSingle(basisOwners).Reasons).Rule);

        await repo.GitAsync("rm", Codeowners);
        string candidate = await repo.CommitAsync(basis);
        await repo.GitAsync("reset", "--hard", candidate);
        GitMaterialization after = await GitMaterialization.BindHeadAsync(repo.Directory, token);
        (ScopeCoordinate[] required, ScopeCoordinate[] documentation) =
            await CiScope.OwnersWithDocumentationAsync(after, [Codeowners], [],
                UnexpectedQuery, UnexpectedQuery, classify: true, token);

        ScopeCoordinate removed = Assert.ContainsSingle(required);
        Assert.AreEqual(Codeowners, removed.Path);
        Assert.IsFalse(removed.Present);
        Assert.IsNull(removed.Mode);
        Assert.IsEmpty(removed.Reasons);
        Assert.IsEmpty(documentation);
    }

    [TestMethod]
    [DataRow("docs/strategy.md", true)]
    [DataRow("docs/invalid:name.md", false)]
    public async Task OptionalDocumentationProjectionUsesRequiredDiscoveryWithoutChangingOwners(
        string proposal, bool valid)
    {
        var token = CancellationToken.None;
        using var repo = await GitFixture.CreateAsync(token);
        await repo.SetAsync(Codeowners, "* @owner");
        await repo.SetAsync(CiScope.HkConfiguration, "// HK fixture");
        string candidate = await repo.CommitAsync();
        await repo.GitAsync("reset", "--hard", candidate);
        var git = new GitReader(repo.Directory);
        GitRevision revision = await git.ReadAsync(candidate, token);
        // Supply the native tree coordinate directly so the nonportable Git name can be
        // checked on Windows without requiring the filesystem to materialize that filename.
        GitMaterialization checkout = await GitMaterialization.BindAsync(repo.Directory,
            revision with { Entries = [.. revision.Entries, new(proposal, "100644", "blob")] },
            token);
        int miseCalls = 0, hkCalls = 0;

        (ScopeCoordinate[] required, ScopeCoordinate[] documentation) =
            await CiScope.OwnersWithDocumentationAsync(checkout, [Codeowners], [],
                (_, _) => { miseCalls++; return Task.FromResult("[]"); },
                (directory, _) =>
                {
                    hkCalls++;
                    string root = FileUri(directory, CiScope.HkConfiguration);
                    return Task.FromResult($$$"""
                        {"imports":{"{{{root}}}":[]},"resolvedImports":{"{{{root}}}":"{{{root}}}"}}
                        """);
                },
                classify: true, token);

        ScopeCoordinate owner = Assert.ContainsSingle(required);
        Assert.AreEqual(Codeowners, owner.Path);
        Assert.AreEqual("native-codeowners-routing", Assert.ContainsSingle(owner.Reasons).Rule);
        CollectionAssert.AreEqual(valid ? new[] { proposal } : [],
            documentation.Select(row => row.Path).ToArray());
        Assert.AreEqual(1, miseCalls);
        Assert.AreEqual(1, hkCalls);
    }

    [TestMethod]
    public async Task RequiredCoordinateDiscoveryFailureAndCancellationStillPropagate()
    {
        var token = CancellationToken.None;
        using var repo = await GitFixture.CreateAsync(token);
        await repo.SetAsync(Codeowners, "* @owner");
        await repo.SetAsync("docs/strategy.md", "A possible documentation proposal.");
        string candidate = await repo.CommitAsync();
        await repo.GitAsync("reset", "--hard", candidate);
        GitMaterialization checkout = await GitMaterialization.BindHeadAsync(repo.Directory, token);

        var failure = new InvalidDataException("Native mise query failed.");
        var observed = await Assert.ThrowsExactlyAsync<InvalidDataException>(() =>
            CiScope.OwnersWithDocumentationAsync(checkout, [Codeowners], [],
                (_, _) => Task.FromException<string>(failure), UnexpectedQuery,
                classify: true, token));
        Assert.AreSame(failure, observed);

        using var cancelled = new CancellationTokenSource();
        await cancelled.CancelAsync();
        var cancellation = await Assert.ThrowsExactlyAsync<OperationCanceledException>(() =>
            CiScope.OwnersWithDocumentationAsync(checkout, [Codeowners], [],
                UnexpectedQuery, UnexpectedQuery, classify: true, cancelled.Token));
        Assert.AreEqual(cancelled.Token, cancellation.CancellationToken);
    }

    private static Task<string> UnexpectedQuery(string _, CancellationToken __) =>
        throw new AssertFailedException("The native query must not run.");

    [TestMethod]
    public void DocumentationRequiresPositiveRecordOwnershipAndAllNativeVetoes()
    {
        const string guide = "docs/engineering/guide.md";
        const string dotnet = "docs/engineering/readme.md";
        const string node = "docs/engineering/template.md";
        const string release = "docs/engineering/bundle.md";
        const string proof = "docs/engineering/model.md";
        const string browser = "src/public/lib/steam-account-history-to-csv/docs/source.md";
        const string unknown = "docs/unclaimed.md";
        string[] names = [guide, dotnet, node, release, proof, browser, unknown];
        var revision = new GitRevision("head",
            names.Select(path => new GitEntry(path, "100644", "blob")).ToArray());
        RepositoryFacts Facts(string path) => new("head", "scope", [],
            [new(path, ["product"])], [], []);
        RepositoryFacts managed = Facts(dotnet), javascript = Facts(node);
        var facts = new GroupEndpointFacts(managed, javascript, managed, javascript);
        var record = new ScopeResponsibility("record-system", "docs", "record-binding:record",
            [CiScope.FamilyCatalog]);
        var native = new ScopeResponsibility("python", "formal", "declared-z3-proof-input",
            ["proof.py"]);
        ScopeCoordinate[] rows = names.Select(path => new ScopeCoordinate(path, true, "100644",
            path == unknown ? [] : path == proof ? [record, native] : [record])).ToArray();
        var recipes = new[] { release }.ToLookup(path => path, _ => native,
            StringComparer.Ordinal);

        CollectionAssert.AreEqual(new[] { guide }, DocumentationRecords.RootPaths(rows, facts,
            recipes));
        using JsonDocument paths = JsonDocument.Parse("[\"docs/engineering/guide.md\"]");
        CollectionAssert.AreEqual(new[] { guide },
            DocumentationRecords.ReadCandidates(paths.RootElement, revision));
        foreach (string mode in new[] { "100755", "120000", "160000" })
            Assert.IsEmpty(DocumentationRecords.ReadCandidates(paths.RootElement,
                new("head", [new(guide, mode, "blob")])));
    }

    [TestMethod]
    [DataRow(true, false)]
    [DataRow(false, true)]
    public void PlatformRoutingAtThePresentEndpointKeepsNativeWorkEmpty(
        bool basisPresent, bool candidatePresent)
    {
        GitComparison comparison = RoutingComparison(basisPresent, candidatePresent);
        JsonObject payload = RoutingTransfer(comparison);
        ScopeInputs scope = ScopeInputs.Read(payload.ToJsonString(), comparison, false);

        CiPlan plan = CiPlanner.Plan(scope.Bind(
            RoutedFacts(comparison.Basis), RoutedFacts(comparison.Candidate)));

        Assert.IsEmpty(plan.Checks);
        Assert.AreEqual(comparison.Basis.Commit, plan.Comparison);
        Assert.AreEqual(comparison.Candidate.Commit, plan.Candidate);
    }

    [TestMethod]
    [DataRow("basis")]
    [DataRow("candidate")]
    public void AcknowledgedPlatformRoutingCannotMaskAnUnresolvedEndpoint(string endpoint)
    {
        GitComparison comparison = RoutingComparison();
        JsonObject payload = RoutingTransfer(comparison);
        payload["endpoint_owners"]![endpoint]!["paths"]![0]!["reasons"] = new JsonArray();
        ScopeInputs scope = ScopeInputs.Read(payload.ToJsonString(), comparison, false);

        InvalidDataException failure = Assert.ThrowsExactly<InvalidDataException>(() =>
            scope.Bind(RoutedFacts(comparison.Basis), RoutedFacts(comparison.Candidate)));

        Assert.Contains(Codeowners, failure.Message);
    }

    [TestMethod]
    public void RoutingTransferCannotSuppressRemovedNativeConsumption()
    {
        GitComparison comparison = RoutingComparison(candidatePresent: false);
        ScopeInputs scope = ScopeInputs.Read(RoutingTransfer(comparison).ToJsonString(),
            comparison, false);
        RepositoryFacts basis = RoutedFacts(comparison.Basis);
        basis = basis with { SharedInputs = [.. basis.SharedInputs, new(Codeowners, ["src/a"])] };

        CiPlan plan = CiPlanner.Plan(scope.Bind(basis, RoutedFacts(comparison.Candidate)));

        Assert.IsNotEmpty(plan.Checks);
        foreach (PlannedCheck check in plan.Checks)
            Assert.AreEqual(new SelectionReason(Codeowners, comparison.Basis.Commit, "src/a"),
                Assert.ContainsSingle(check.Reasons));
    }

    [TestMethod]
    [DataRow("basis", "100755")]
    [DataRow("candidate", "120000")]
    public void TransferCannotRewriteTheModeOfAnExactGitCoordinate(string endpoint, string mode)
    {
        GitComparison comparison = RoutingComparison();
        JsonObject payload = RoutingTransfer(comparison);
        payload["endpoint_owners"]![endpoint]!["paths"]![0]!["mode"] = mode;

        Assert.ThrowsExactly<InvalidDataException>(() =>
            ScopeInputs.Read(payload.ToJsonString(), comparison, false));
    }

    [TestMethod]
    [DataRow("base", "another-commit")]
    [DataRow("candidate", "another-commit")]
    public void TransferCannotSubstituteEitherComparisonCommit(string field, string revision)
    {
        GitComparison comparison = RoutingComparison();
        JsonObject payload = RoutingTransfer(comparison);
        payload[field] = revision;

        Assert.ThrowsExactly<InvalidDataException>(() =>
            ScopeInputs.Read(payload.ToJsonString(), comparison, false));
    }

    [TestMethod]
    [DataRow(null)]
    [DataRow(Codeowners)]
    [DataRow(".github/extra.yml")]
    public void TransferRequiresTheExactSetOfChangedPaths(string? extraPath)
    {
        GitComparison comparison = RoutingComparison();
        JsonObject payload = RoutingTransfer(comparison);
        payload["changed_paths"] = extraPath is null ? new JsonArray() :
            new JsonArray(Codeowners, extraPath);

        Assert.ThrowsExactly<InvalidDataException>(() =>
            ScopeInputs.Read(payload.ToJsonString(), comparison, false));
    }

    [TestMethod]
    [DataRow(null, "Scope endpoint omitted or added changed coordinates.")]
    [DataRow("src/a/index.js", "Scope endpoint omitted or added changed coordinates.")]
    [DataRow(Codeowners, "Scope repeated a changed coordinate.")]
    public void TransferRequiresOneEndpointRowPerChangedPath(string? additionalPath,
        string diagnostic)
    {
        GitComparison comparison = RoutingComparison();
        JsonObject payload = RoutingTransfer(comparison);
        var rows = payload["endpoint_owners"]!["basis"]!["paths"]!.AsArray();
        if (additionalPath is null)
            rows.Clear();
        else
            rows.Add(Coordinate(comparison.Basis, additionalPath));

        RejectTransfer(payload.ToJsonString(), comparison, diagnostic);
    }

    [TestMethod]
    [DataRow("basis", NodeScenario.Candidate)]
    [DataRow("candidate", NodeScenario.Basis)]
    public void TransferCannotSubstituteEndpointRevisions(string endpoint, string revision)
    {
        GitComparison comparison = RoutingComparison();
        JsonObject payload = RoutingTransfer(comparison);
        payload["endpoint_owners"]![endpoint]!["revision"] = revision;

        RejectTransfer(payload.ToJsonString(), comparison,
            "Scope responsibility has a different endpoint.");
    }

    [TestMethod]
    public void TransferCannotAssignResponsibilityAtAnAbsentEndpoint()
    {
        GitComparison comparison = RoutingComparison(basisPresent: false);
        JsonObject payload = RoutingTransfer(comparison);
        JsonNode owners = payload["endpoint_owners"]!;
        owners["basis"]!["paths"]![0]!["reasons"] =
            owners["candidate"]!["paths"]![0]!["reasons"]!.DeepClone();

        RejectTransfer(payload.ToJsonString(), comparison,
            "An absent coordinate has no responsibility.");
    }

    [TestMethod]
    [DataRow("\"mode\":\"100644\",", "", "Missing or duplicate scope field: mode")]
    [DataRow("\"full\":false", "\"full\":false,\"full\":false",
        "Missing or duplicate scope field: full")]
    [DataRow("\"full\":false", "\"full\":\"false\"", "Invalid scope Boolean.")]
    [DataRow("\"full\":false", "\"full\":true", "Scope has a different native comparison.")]
    [DataRow("\"changed_paths\":[\".github/CODEOWNERS\"]",
        "\"changed_paths\":[\"../CODEOWNERS\"]", "Expected a normalized repository-relative path")]
    public void TransferRejectsMalformedJsonFields(string original, string replacement,
        string diagnostic)
    {
        GitComparison comparison = RoutingComparison(candidatePresent: false);
        string payload = RoutingTransfer(comparison).ToJsonString();
        Assert.Contains(original, payload);

        RejectTransfer(payload.Replace(original, replacement, StringComparison.Ordinal),
            comparison, diagnostic);
    }

    private static void RejectTransfer(string payload, GitComparison comparison, string diagnostic)
    {
        InvalidDataException failure = Assert.ThrowsExactly<InvalidDataException>(() =>
            ScopeInputs.Read(payload, comparison, false));
        Assert.Contains(diagnostic, failure.Message);
    }

    [TestMethod]
    [DataRow(false, NodeScenario.Basis, 0)]
    [DataRow(true, NodeScenario.Candidate, 2)]
    public void EmptyAndExplicitFullTransfersKeepTheirComparison(
        bool full, string basisCommit, int expectedChecks)
    {
        var comparison = new GitComparison(RoutedRevision(basisCommit, false),
            RoutedRevision(NodeScenario.Candidate, false), []);
        ScopeInputs scope = ScopeInputs.Read(RoutingTransfer(comparison, full).ToJsonString(),
            comparison, full);

        CiPlan plan = CiPlanner.Plan(scope.Bind(
            RoutedFacts(comparison.Basis), RoutedFacts(comparison.Candidate)));

        Assert.AreEqual(basisCommit, plan.Comparison);
        Assert.AreEqual(NodeScenario.Candidate, plan.Candidate);
        Assert.HasCount(expectedChecks, plan.Checks);
    }

    private static GitRevision RoutedRevision(string revision, bool present)
    {
        GitRevision native = NodeScenario.Inputs(revision, NodeScenario.Project("src/a")).Revision;
        if (!present) return native;
        return native with { Entries = [.. native.Entries, NodeScenario.File(Codeowners)] };
    }

    private static GitComparison RoutingComparison(bool basisPresent = true,
        bool candidatePresent = true) => new(RoutedRevision(NodeScenario.Basis, basisPresent),
        RoutedRevision(NodeScenario.Candidate, candidatePresent), [Codeowners]);

    private static RepositoryFacts RoutedFacts(GitRevision revision)
    {
        PnpmProject project = NodeScenario.Project("src/a");
        NodeRevisionInputs inputs = NodeScenario.Inputs(revision.Commit, project) with
        { Revision = revision };
        RepositoryFacts facts = NodeFactsAssembler.Assemble(inputs);
        return facts with
        {
            Projects = [facts.Projects.Single() with
            {
                Checks = NodeQualityChecks.Expand(inputs.Quality["src/a"],
                    NodeScenario.Scripts(project)),
            }],
        };
    }

    private static JsonObject RoutingTransfer(GitComparison comparison, bool full = false) => new()
    {
        ["base"] = comparison.Basis.Commit,
        ["candidate"] = comparison.Candidate.Commit,
        ["full"] = full,
        ["changed_paths"] = new JsonArray(comparison.ChangedPaths.Select(path =>
            (JsonNode?)JsonValue.Create(path)).ToArray()),
        ["endpoint_owners"] = new JsonObject
        {
            ["basis"] = Endpoint(comparison.Basis, comparison.ChangedPaths),
            ["candidate"] = Endpoint(comparison.Candidate, comparison.ChangedPaths),
        },
    };

    private static JsonObject Endpoint(GitRevision revision, string[] paths) => new()
    {
        ["revision"] = revision.Commit,
        ["paths"] = new JsonArray(paths.Select(path => (JsonNode)Coordinate(revision, path))
            .ToArray()),
    };

    private static JsonObject Coordinate(GitRevision revision, string path)
    {
        bool present = revision.Entries.Any(entry => entry.Path == path);
        return new()
        {
            ["path"] = path,
            ["present"] = present,
            ["mode"] = present ? "100644" : null,
            ["reasons"] = present ? new JsonArray(new JsonObject
            {
                ["owner"] = "github",
                ["target"] = path,
                ["rule"] = "native-codeowners-routing",
                ["sources"] = new JsonArray(path),
            }) : new JsonArray(),
        };
    }

    private const string Basis = "1111111111111111111111111111111111111111";

    // Pinned against eng/scripts/repository_path_patterns.py over every current binding.
    [TestMethod]
    [DataRow("README.md", "README.md", true)]
    [DataRow("x/README.md", "README.md", false)]
    [DataRow("README.md/x", "README.md", false)]
    [DataRow("docs/engineering/agent-execution.md", "docs/engineering/*.md", true)]
    [DataRow("docs/engineering/x/y.md", "docs/engineering/*.md", false)]
    [DataRow("docs/engineering/.md", "docs/engineering/*.md", true)]
    [DataRow("docs/README.MD", "docs/README.md", false)]
    [DataRow("src/private/app/workflow-delivery/docs/a.md",
        "src/private/app/workflow-delivery/docs/**/*.md", true)]
    [DataRow("src/private/app/workflow-delivery/docs/research/x/y.md",
        "src/private/app/workflow-delivery/docs/**/*.md", true)]
    [DataRow("src/private/app/workflow-delivery/docs/.hidden.md",
        "src/private/app/workflow-delivery/docs/**/*.md", true)]
    [DataRow("src/private/app/workflow-delivery/docs/a.txt",
        "src/private/app/workflow-delivery/docs/**/*.md", false)]
    [DataRow("src/private/app/workflow-delivery/README.md",
        "src/private/app/workflow-delivery/docs/**/*.md", false)]
    [DataRow(".apm/skills/migrate-xunit-to-mstest/a/b.md",
        ".apm/skills/migrate-xunit-to-mstest/**/*.md", true)]
    [DataRow("src/private/app/im-acp-gateway/poc/a/README.md",
        "src/private/app/im-acp-gateway/poc/*/README.md", true)]
    [DataRow("src/private/app/im-acp-gateway/poc/a/b/README.md",
        "src/private/app/im-acp-gateway/poc/*/README.md", false)]
    [DataRow("src/public/app/markdown-hybrid-search-mcp/.AGENTS/DESIGN/CLARIFY-1.md",
        "src/public/app/markdown-hybrid-search-mcp/.AGENTS/DESIGN/CLARIFY*.md", true)]
    [DataRow("schemas/governance/record.schema.json", "schemas/governance/*.schema.json", true)]
    [DataRow("schemas/governance/record.json", "schemas/governance/*.schema.json", false)]
    public void RecordMatcherUsesComponentAwareStars(string path, string pattern, bool expected) =>
        Assert.AreEqual(expected, CiScope.Matches(path, pattern));

    [TestMethod]
    public void CurrentCatalogBindingsAreReadWithoutSchemaAdmission()
    {
        string catalog = File.ReadAllText(Path.Combine(Root(), CiScope.FamilyCatalog));
        (string Id, string Pattern)[] bindings = CiScope.Bindings(catalog);
        Assert.IsNotEmpty(bindings);
        Assert.Contains(("agent-interface", "AGENTS.md"), bindings);
        (string Id, string Pattern)[] read = CiScope.Bindings("""
            schema_version: 99
            unknown: ignored
            bindings:
              - {id: kept, state: current, path: "a/*.md", extra: ignored}
              - {id: implicit, path: c.md}
              - {id: later, state: scheduled, path: b.md}
            """);
        CollectionAssert.AreEqual(new[] { ("kept", "a/*.md"), ("implicit", "c.md") }, read);
    }

    [TestMethod]
    [DataRow("{}")]
    [DataRow("bindings: {}")]
    [DataRow("bindings: [{id: a, state: null, path: b.md}]")]
    [DataRow("bindings: [{id: a, state: current, path: [b.md]}]")]
    [DataRow("bindings: [")]
    [DataRow("bindings: [{id: a, state: scheduled, path: a/x**y}]")]
    [DataRow("bindings: [{id: a, state: current, path: 'a**'}]")]
    public void UnreadableBindingsFailInsteadOfDroppingResponsibility(string catalog) =>
        Assert.ThrowsExactly<InvalidDataException>(() => CiScope.Bindings(catalog));

    [TestMethod]
    public void NativeMiseTasksNameTheRecordScripts()
    {
        RecordTaskOwner[] owners = CiScope.RecordTasks("""
            [{"name":"//:records:check","dir":"/repo",
              "run":["uv run --script eng/scripts/check_repository_records.py"]},
             {"name":"//:records:test","dir":"/repo/",
              "run":["uv run --script tests/eng/test_repository_records.py"]},
             {"name":"//:other","run":["anything"]}]
            """, "/repo");
        CollectionAssert.AreEqual(new[] {
            new RecordTaskOwner("eng/scripts/check_repository_records.py",
                "record-control:repository-record-validation"),
            new RecordTaskOwner("tests/eng/test_repository_records.py",
                "record-regression:records:test") }, owners);
        Assert.ThrowsExactly<InvalidDataException>(() => CiScope.RecordTasks(
            """[{"name":"//:records:check","dir":"/repo","run":["python checker.py"]}]""",
            "/repo"));
        Assert.ThrowsExactly<InvalidDataException>(() => CiScope.RecordTasks("""
            [{"name":"//:records:check","dir":"/repo/tools",
              "run":["uv run --script eng/record_check.py"]}]
            """, "/repo"));
        Assert.ThrowsExactly<InvalidDataException>(() => CiScope.RecordTasks("{}", "/repo"));
    }

    [TestMethod]
    [DataRow("docs/delivery-wave.md", "record-system", "record-binding:delivery-wave")]
    [DataRow("eng/scripts/check_repository_records.py", "record-system",
        "record-control:repository-record-validation")]
    [DataRow(CiScope.RecordMatcher, "record-system",
        "record-control:repository-record-validation")]
    [DataRow("tests/eng/test_repository_records.py", "record-system",
        "record-regression:records:test")]
    [DataRow(".github/CODEOWNERS", "github", "native-codeowners-routing")]
    [DataRow(".git-blame-ignore-revs", "github", "native-git-blame-ignore-revs")]
    [DataRow("hk.pkl", "conformance", "native-hk-configuration")]
    [DataRow("src/private/lib/hk/Config.pkl", "conformance", "native-hk-configuration")]
    [DataRow("src/private/lib/hk/steps/Typos.pkl", "conformance", "native-hk-configuration")]
    [DataRow("renovate.json", "python", "configured-python-runtime-input")]
    [DataRow("mise.lock", "mise", "retained-special-job-input")]
    [DataRow("eng/native-resource.json", "dotnet", "native-embedded-resource")]
    [DataRow("src/private/lib/scholarly-publication/x.py", "scholarly",
        "retained-special-job-input")]
    [DataRow("src/lib/gem/lib/a.rb", "ruby", "retained-gem-input")]
    public void PresentCoordinatesReceiveTheirFiniteResponsibility(string path, string owner,
        string rule)
    {
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(Revision(path), [path],
            ["eng/native-resource.json"], [("delivery-wave", "docs/delivery-wave.md")], Tasks, Hk));
        Assert.IsTrue(row.Present);
        Assert.IsTrue(row.Reasons.Any(reason => reason.Owner == owner && reason.Rule == rule),
            string.Join(", ", row.Reasons.Select(reason => reason.Owner + ":" + reason.Rule)));
    }

    [TestMethod]
    [DataRow("tests/eng/test_repository_records.py", "record-regression:records:test")]
    [DataRow("eng/scripts/check_repository_records.py",
        "record-control:repository-record-validation")]
    [DataRow(CiScope.RecordMatcher, "record-control:repository-record-validation")]
    public void RecordTaskScriptsAreNotPythonGroupInputs(string path, string rule)
    {
        // PEP 723 record-task scripts run under their mise task; the Python group cannot
        // resolve them, so a Python reason would fail its planning (PR #1226).
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(Revision(path), [path], [],
            [], Tasks, Hk));
        ScopeResponsibility reason = Assert.ContainsSingle(row.Reasons);
        Assert.AreEqual("record-system", reason.Owner);
        Assert.AreEqual(path, reason.Target);
        Assert.AreEqual(rule, reason.Rule);
    }

    [TestMethod]
    public void TlaLauncherRetainsPythonCallerResponsibility()
    {
        const string Launcher = "eng/scripts/tla.py";
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(Revision(Launcher),
            [Launcher], [], [],
            Tasks, Hk));
        ScopeResponsibility reason = Assert.ContainsSingle(row.Reasons);
        Assert.AreEqual("python", reason.Owner);
        Assert.AreEqual(".github/workflows/ci.yml#python-tests", reason.Target);
    }

    [TestMethod]
    [DataRow("tests/eng/test_repository_records.py")]
    [DataRow("eng/scripts/check_repository_records.py")]
    [DataRow(CiScope.RecordMatcher)]
    public void RecordTaskDiscoveryDecidesPythonExclusion(string path)
    {
        // Without native record-task metadata the path is an ordinary Python caller input.
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(Revision(path), [path], [],
            [], [], Hk));
        Assert.AreEqual("python", Assert.ContainsSingle(row.Reasons).Owner);
        // Other tests/eng paths keep their Python responsibility.
        row = Assert.ContainsSingle(CiScope.Owners(Revision("tests/eng/test_typos_config.py"),
            ["tests/eng/test_typos_config.py"], [], [], Tasks, Hk));
        Assert.AreEqual("python", Assert.ContainsSingle(row.Reasons).Owner);
    }

    [TestMethod]
    [DataRow("docs/unbound/notes.md")]
    [DataRow("src/public/lib/hexo-renderer-asciidoc/index.js")]
    [DataRow("docs/root-gem.md")]
    [DataRow("docs/.git-blame-ignore-revs")]
    public void UnownedPresentCoordinatesStayUnresolvedForNativeConsumers(string path)
    {
        // A root gemspec is not a retained owner of every repository path.
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(
            Revision(path, "root.gemspec"), [path], [],
            [("delivery-wave", "docs/delivery-wave.md")], Tasks, Hk));
        Assert.IsTrue(row.Present);
        Assert.IsEmpty(row.Reasons);
    }

    [TestMethod]
    public void GitBlameIgnoreListTargetsItselfAndDeletionKeepsConfirmedAbsence()
    {
        const string path = ".git-blame-ignore-revs";
        ScopeResponsibility reason = Assert.ContainsSingle(Assert.ContainsSingle(CiScope.Owners(
            Revision(path), [path], [], [("delivery-wave", "docs/delivery-wave.md")], Tasks,
            Hk)).Reasons);
        Assert.AreEqual("github", reason.Owner);
        Assert.AreEqual(path, reason.Target);
        Assert.AreEqual("native-git-blame-ignore-revs", reason.Rule);
        Assert.AreEqual(path, Assert.ContainsSingle(reason.Sources));
        ScopeCoordinate deleted = Assert.ContainsSingle(CiScope.Owners(Revision(), [path], [],
            [("delivery-wave", "docs/delivery-wave.md")], Tasks, Hk));
        Assert.IsFalse(deleted.Present);
        Assert.IsEmpty(deleted.Reasons);
    }

    [TestMethod]
    public void AbsentCoordinatesAreConfirmedAbsenceWithoutReasons()
    {
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(Revision(),
            ["docs/delivery-wave.md"], [], [("delivery-wave", "docs/delivery-wave.md")], Tasks,
            Hk));
        Assert.IsFalse(row.Present);
        Assert.IsNull(row.Mode);
        Assert.IsEmpty(row.Reasons);
    }

    [TestMethod]
    [DataRow("docs/README.md", false, false)]
    [DataRow("mise.toml", true, true)]
    [DataRow("eng/dotnet-frameworks/mise.toml", true, true)]
    [DataRow("eng/dotnet-frameworks/mise.lock", true, true)]
    [DataRow("src/mise.toml", true, false)]
    [DataRow("src/public/lib/nbgv-python/src/nbgv_python/cli.py", false, false)]
    [DataRow("uv.lock", false, false)]
    [DataRow("src/private/lib/scholarly-publication/tests/test_x.py", false, true)]
    [DataRow("apm.lock.yaml", false, true)]
    [DataRow(".git-blame-ignore-revs", false, false)]
    [DataRow(CiScope.SkippedTestSummary, false, false)]
    public void RetainedJobsFollowTheirFiniteInputs(string path, bool mise, bool scholarly)
    {
        CiScopeApplicability result = CiScope.Select([path], Comparison(path), false, []);
        Assert.AreEqual(mise, result.Mise);
        Assert.AreEqual(scholarly, result.Scholarly);
        Assert.AreEqual("source conformance", Assert.ContainsSingle(result.Reasons["validation"]));
    }

    [TestMethod]
    [DataRow("eng/renovate/package.json", true)]
    [DataRow("eng/renovate/package-lock.json", true)]
    [DataRow("eng/renovate/.npmrc", true)]
    [DataRow("eng/renovate/verify-nbgv-python.sh", true)]
    [DataRow("eng/renovate/check-post-upgrade-commands.mjs", true)]
    [DataRow(".github/actions/setup-renovate/action.yml", true)]
    [DataRow(".github/workflows/renovate-preview.yml", true)]
    [DataRow("eng/renovate/preview.sh", true)]
    [DataRow("eng/renovate/test-preview.sh", true)]
    [DataRow(".github/workflows/renovate.yml", true)]
    [DataRow(".github/renovate/global.cjs", true)]
    [DataRow("renovate.json", true)]
    [DataRow("eng/scripts/locked_tool_versions.py", true)]
    [DataRow("global.json", true)]
    [DataRow(".config/dotnet-tools.json", true)]
    [DataRow("nuget.config", true)]
    [DataRow("pyproject.toml", true)]
    [DataRow("uv.lock", true)]
    [DataRow("src/sample/nbgv-hatch-demo/pyproject.toml", true)]
    [DataRow("src/public/lib/nbgv-python/src/nbgv_python/hatch_plugin.py", true)]
    [DataRow("src/sample/nbgv-hatch-demo/version.json", true)]
    [DataRow(CiScope.FixtureProductsRoot + "/hcoona-release-smoke-python/version.json", true)]
    [DataRow("mise.lock", true)]
    [DataRow("eng/dotnet-frameworks/mise.toml", true)]
    [DataRow("eng/dotnet-frameworks/mise.lock", true)]
    [DataRow(".github/workflows/ci.yml", true)]
    [DataRow("docs/README.md", false)]
    public void RenovateCompatibilityFollowsItsInputs(string path, bool expected)
    {
        CiScopeApplicability result = CiScope.Select([path], Comparison(path), false, []);
        Assert.AreEqual(expected, result.Renovate);
        if (expected) Assert.Contains(path, result.Reasons["renovate"]);
        else Assert.IsEmpty(result.Reasons["renovate"]);
    }

    [TestMethod]
    [DataRow("eng/renovate/check-post-upgrade-commands.mjs", true)]
    [DataRow("eng/renovate/verify-nbgv-python.sh", false)]
    public void OnlyRenovateInputsConsumedByPytestReceivePythonResponsibility(
        string path, bool expected)
    {
        GitRevision revision = Revision(path, "pyproject.toml");
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(revision, [path],
            [], [], Tasks, Hk));

        Assert.AreEqual(expected, row.Reasons.Any(reason => reason.Owner == "python" &&
            reason.Rule == "native-python-caller-responsibility"));
        Assert.IsTrue(row.Reasons.Any(reason => reason.Owner == "renovate" &&
            reason.Target == ".github/workflows/ci.yml#renovate-compat"));
    }

    [TestMethod]
    public void ApmDeploymentFiltersHaveEndpointOwners()
    {
        string config = File.ReadAllText(Path.Combine(Root(), CiScope.RenovateConfiguration));
        using var document = JsonDocument.Parse(config);
        JsonElement deployment = document.RootElement.GetProperty("packageRules").EnumerateArray()
            .Single(rule => rule.TryGetProperty("postUpgradeTasks", out var tasks) &&
                tasks.GetProperty("commands").EnumerateArray().Any(command =>
                    command.GetString() == "bash eng/renovate/update-apm-artifacts.sh"));
        var filters = deployment.GetProperty("postUpgradeTasks").GetProperty("fileFilters");
        foreach (JsonElement item in filters.EnumerateArray())
        {
            string filter = item.GetString()!;
            bool tree = filter.EndsWith("/**", StringComparison.Ordinal);
            string path = tree ? filter[..^2] + "agent.toml" : filter;
            ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(
                Revision(path, "apm.lock.yaml"), [path], [], [], Tasks, Hk, new(null, config)));
            Assert.IsTrue(row.Reasons.Any(reason => reason.Owner == "conformance" &&
                reason.Target == ".github/workflows/ci.yml#conformance" &&
                reason.Rule == (tree ? "apm-deployment" : "literal-tooling-reference")), path);
        }
    }

    [TestMethod]
    [DataRow(".codex/agents/code-testing-builder.toml")]
    [DataRow(".github/agents/test-migration.agent.md")]
    public void DeletedApmAgentsKeepOnlyTheirBasisResponsibility(string path)
    {
        ScopeCoordinate basis = Assert.ContainsSingle(CiScope.Owners(
            Revision(path, "apm.lock.yaml"), [path], [], [], Tasks, Hk));
        ScopeResponsibility reason = Assert.ContainsSingle(basis.Reasons);
        Assert.AreEqual("apm-deployment", reason.Rule);
        CollectionAssert.AreEqual(ApmSources, reason.Sources);
        ScopeCoordinate deleted = Assert.ContainsSingle(CiScope.Owners(
            Revision("apm.lock.yaml"), [path], [], [], Tasks, Hk));
        Assert.IsFalse(deleted.Present);
        Assert.IsEmpty(deleted.Reasons);
    }

    [TestMethod]
    [DataRow(".codex/agents-local/example.toml")]
    [DataRow(".github/agents-local/example.md")]
    public void UnrelatedAgentDirectoriesRemainUnresolved(string path)
    {
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(
            Revision(path, "apm.lock.yaml"), [path], [], [], Tasks, Hk));
        Assert.IsEmpty(row.Reasons);
    }

    [TestMethod]
    public void RenovateCompatibilityCoversFullValidationAndDeletedInputs()
    {
        CiScopeApplicability full = CiScope.Select([], Comparison(), true, []);
        Assert.IsTrue(full.Renovate);
        Assert.Contains("explicit full validation", full.Reasons["renovate"]);

        const string path = "eng/renovate/package-lock.json";
        var comparison = new GitComparison(Revision(path), Revision(), [path]);
        CiScopeApplicability deleted = CiScope.Select([path], comparison, false, []);
        Assert.IsTrue(deleted.Renovate);
        ScopeCoordinate basis = Assert.ContainsSingle(CiScope.Owners(comparison.Basis, [path],
            [], [], Tasks, Hk));
        Assert.IsTrue(basis.Reasons.Any(reason => reason.Owner == "renovate" &&
            reason.Target == ".github/workflows/ci.yml#renovate-compat"));
        Assert.IsFalse(Assert.ContainsSingle(CiScope.Owners(comparison.Candidate, [path],
            [], [], Tasks, Hk)).Present);
    }

    [TestMethod]
    public void NativeHkImportsNameTheLocalConfigurationModules()
    {
        string root = Path.Combine(Path.GetTempPath(), "hk root");
        string json = $$$"""
            {"imports":{
              "{{{FileUri(root, "hk.pkl")}}}":[
                {"uri":"{{{FileUri(root, "src/private/lib/hk/Config.pkl")}}}"},
                {"uri":"{{{FileUri(root, "src/private/lib/hk/Steps.pkl")}}}"}],
              "{{{FileUri(root, "src/private/lib/hk/Config.pkl")}}}":[
                {"uri":"package://github.com/jdx/hk/releases/download/v2.6.0/hk@2.6.0#/x.pkl"}],
              "{{{FileUri(root, "src/private/lib/hk/Steps.pkl")}}}":[
                {"uri":"{{{FileUri(root, "src/private/lib/hk/steps/Typos.pkl")}}}"},
                {"uri":"pkl:json"}],
              "{{{FileUri(root, "src/private/lib/hk/steps/Typos.pkl")}}}":[]},
             "resolvedImports":{
              "{{{FileUri(root, "hk.pkl")}}}":"{{{FileUri(root, "hk.pkl")}}}"}}
            """;
        CollectionAssert.AreEqual(LocalHkModules, CiScope.HkModules(json, root));
    }

    [TestMethod]
    [DataRow("{}")]
    [DataRow("[]")]
    [DataRow("""{"imports":[],"resolvedImports":{}}""")]
    [DataRow("""{"imports":{},"resolvedImports":{}}""")]
    [DataRow("""{"imports":{"ROOT":{}},"resolvedImports":{}}""")]
    [DataRow("""{"imports":{"ROOT":[{}]},"resolvedImports":{}}""")]
    [DataRow("""{"imports":{"ROOT":[{"uri":"https://example.com/x.pkl"}]},"resolvedImports":{}}""")]
    [DataRow("""{"imports":{"ROOT":[{"uri":"OUTSIDE"}]},"resolvedImports":{}}""")]
    [DataRow("""{"imports":{"ROOT":[]},"resolvedImports":{"ROOT":1}}""")]
    [DataRow("not json")]
    public void UnreadableHkImportsFailInsteadOfDroppingResponsibility(string json)
    {
        string root = Path.Combine(Path.GetTempPath(), "hk root");
        json = json.Replace("ROOT", FileUri(root, "hk.pkl"), StringComparison.Ordinal)
            .Replace("OUTSIDE", FileUri(Path.GetTempPath(), "outside.pkl"),
                StringComparison.Ordinal);
        Exception error = Assert.Throws<Exception>(() => CiScope.HkModules(json, root));
        Assert.IsTrue(error is InvalidDataException or JsonException, error.ToString());
    }

    private static string FileUri(string root, string path) =>
        new Uri(Path.GetFullPath(Path.Combine(root, path))).AbsoluteUri;

    private static readonly string[] LocalHkModules = ["hk.pkl",
        "src/private/lib/hk/Config.pkl", "src/private/lib/hk/Steps.pkl",
        "src/private/lib/hk/steps/Typos.pkl"];

    private static readonly string[] Hk = ["hk.pkl", "src/private/lib/hk/Config.pkl",
        "src/private/lib/hk/steps/Typos.pkl"];

    [TestMethod]
    [DataRow("renovate.json")]
    [DataRow(".github/renovate/global.cjs")]
    [DataRow(".github/workflows/renovate.yml")]
    public void RenovateConfigurationHasItsNativeOwner(string path)
    {
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(Revision(path), [path], [],
            [], Tasks, Hk));
        Assert.IsTrue(row.Reasons.Any(reason => reason.Owner == "renovate" &&
            reason.Target == ".github/workflows/renovate.yml" &&
            reason.Rule == "native-renovate-configuration"),
            string.Join(", ", row.Reasons.Select(reason => reason.Owner + ":" + reason.Rule)));
    }

    [TestMethod]
    [DataRow(".editorconfig-checker.json", HkSource)]
    [DataRow("eng/scripts/update.ps1", HkSource)]
    [DataRow("eng/linter/check.ps1", HkSource)]
    [DataRow("global.pkl", RenovateSource)]
    [DataRow("eng/scripts/update.ps1", RenovateSource)]
    public void LiteralToolingReferencesReceiveConformanceResponsibility(string path,
        string source)
    {
        var tooling = source == HkSource
            ? new ToolingConfiguration(ToolingHk, null)
            : new ToolingConfiguration(null, ToolingRenovate);
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(Revision(path), [path], [],
            [], Tasks, Hk, tooling));
        ScopeResponsibility reason = Assert.ContainsSingle(row.Reasons,
            string.Join(", ", row.Reasons.Select(item => item.Owner + ":" + item.Rule)));
        Assert.AreEqual("conformance", reason.Owner);
        Assert.AreEqual(".github/workflows/ci.yml#conformance", reason.Target);
        Assert.AreEqual("literal-tooling-reference", reason.Rule);
        CollectionAssert.Contains(reason.Sources, source);
    }

    [TestMethod]
    [DataRow("PklProject")]
    [DataRow(".editorconfig")]
    [DataRow("eng/scripts/update")]
    [DataRow("scripts/update.ps1")]
    [DataRow("docs/unreferenced.md")]
    public void PartialOrAbsentTokensReceiveNoToolingResponsibility(string path)
    {
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(Revision(path), [path], [],
            [], Tasks, Hk, new ToolingConfiguration(ToolingHk, ToolingRenovate)));
        Assert.IsFalse(row.Reasons.Any(reason => reason.Rule == "literal-tooling-reference"),
            string.Join(", ", row.Reasons.Select(reason => reason.Owner + ":" + reason.Rule)));
    }

    [TestMethod]
    // The committed tool-version guard (test_python_runtime.py) reads every root *.yml/*.yaml.
    [DataRow(".github/workflows/lint.yaml", true)]
    [DataRow(".github/workflows/codeql.yml", true)]
    [DataRow(".github/workflows/workflow-delivery-v3-npm-release.yml", true)]
    public void RootWorkflowsReceiveHkWorkflowLintResponsibility(string path, bool python)
    {
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(Revision(path), [path], [],
            [], Tasks, Hk));
        string rows = string.Join(", ", row.Reasons.Select(item => item.Owner + ":" + item.Rule));
        ScopeResponsibility lint = Assert.ContainsSingle(row.Reasons.Where(reason =>
            reason.Rule == "native-hk-workflow-lint"), rows);
        Assert.AreEqual("conformance", lint.Owner);
        Assert.AreEqual(".github/workflows/ci.yml#conformance", lint.Target);
        CollectionAssert.AreEquivalent(WorkflowLintSources, lint.Sources);
        Assert.AreEqual(python, row.Reasons.Any(reason => reason.Owner == "python"), rows);
        Assert.AreEqual(python ? 2 : 1, row.Reasons.Length, rows);
        CiScopeApplicability jobs = CiScope.Select([path], Comparison(path), false, []);
        Assert.IsFalse(jobs.Mise || jobs.Scholarly);
    }

    [TestMethod]
    [DataRow(".github/workflows/nested/caller.yml")]
    [DataRow(".github/workflows/README.md")]
    public void OnlyRootWorkflowYamlReceivesHkWorkflowLintResponsibility(string path)
    {
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(Revision(path), [path], [],
            [], Tasks, Hk));
        Assert.IsFalse(row.Reasons.Any(reason => reason.Rule == "native-hk-workflow-lint"));
    }

    [TestMethod]
    [DataRow("eng/scripts/test-python.sh", true)]
    [DataRow("tools/build.bash", false)]
    [DataRow("x/.agents/y.sh", false)]
    public void LintedShellScriptsReceiveHkShellLintResponsibility(string path, bool python)
    {
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(Revision(path), [path], [],
            [], Tasks, Hk));
        string rows = string.Join(", ", row.Reasons.Select(item => item.Owner + ":" + item.Rule));
        ScopeResponsibility lint = Assert.ContainsSingle(row.Reasons.Where(reason =>
            reason.Rule == "native-hk-shell-lint"), rows);
        Assert.AreEqual("conformance", lint.Owner);
        Assert.AreEqual(".github/workflows/ci.yml#conformance", lint.Target);
        CollectionAssert.AreEquivalent(WorkflowLintSources, lint.Sources);
        Assert.AreEqual(python, row.Reasons.Any(reason => reason.Owner == "python"), rows);
        CiScopeApplicability jobs = CiScope.Select([path], Comparison(path), false, []);
        Assert.IsFalse(jobs.Mise || jobs.Scholarly);
    }

    // The .NET test jobs run the skipped-test summary; no Python test reads it, and a Python
    // reason would fail the Python group's input projection.
    [TestMethod]
    public void SkippedTestSummaryIsNotAPythonGroupInput()
    {
        string path = CiScope.SkippedTestSummary;
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(Revision(path), [path], [],
            [], Tasks, Hk));
        string rows = string.Join(", ", row.Reasons.Select(item => item.Owner + ":" + item.Rule));
        Assert.IsFalse(row.Reasons.Any(reason => reason.Owner == "python"), rows);
    }

    [TestMethod]
    [DataRow(".github/x.sh")]
    [DataRow(".agents/x.sh")]
    [DataRow("a/generated/x.sh")]
    [DataRow(".specify/x.sh")]
    [DataRow("eng/scripts/notes.shell")]
    public void HkExcludedShellPathsReceiveNoShellLintResponsibility(string path)
    {
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(Revision(path), [path], [],
            [], Tasks, Hk));
        Assert.IsFalse(row.Reasons.Any(reason => reason.Rule == "native-hk-shell-lint"));
    }

    [TestMethod]
    public void DeletedScriptResolvesAtTheBasisAndConfirmsAbsenceAtTheCandidate()
    {
        const string path = "eng/scripts/publish_node_gpr_idempotent.sh";
        ScopeCoordinate basis = Assert.ContainsSingle(CiScope.Owners(Revision(path), [path], [],
            [], Tasks, Hk));
        ScopeResponsibility reason = Assert.ContainsSingle(basis.Reasons);
        Assert.AreEqual("native-hk-shell-lint", reason.Rule);
        Assert.IsFalse(Assert.ContainsSingle(CiScope.Owners(Revision(), [path], [], [], Tasks,
            Hk)).Present);
        var bare = new GitRevision(Basis, [new(path, "100644", "blob")]);
        Assert.IsEmpty(Assert.ContainsSingle(CiScope.Owners(bare, [path], [], [], Tasks, Hk))
            .Reasons);
    }

    [TestMethod]
    [DataRow("eng/scripts/find_node_project_path.py")]
    [DataRow("x/.agents/tool.py")]
    public void StandaloneScriptsReceiveHkPythonLintInsteadOfPython(string path)
    {
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(Revision(path), [path], [],
            [], Tasks, Hk, null, [path]));
        string rows = string.Join(", ", row.Reasons.Select(item => item.Owner + ":" + item.Rule));
        ScopeResponsibility reason = Assert.ContainsSingle(row.Reasons, rows);
        Assert.AreEqual("conformance", reason.Owner);
        Assert.AreEqual(".github/workflows/ci.yml#conformance", reason.Target);
        Assert.AreEqual("native-hk-python-lint", reason.Rule);
        CollectionAssert.AreEquivalent(WorkflowLintSources, reason.Sources);
        CiScopeApplicability jobs = CiScope.Select([path], Comparison(path), false, []);
        Assert.IsFalse(jobs.Mise || jobs.Scholarly);
    }

    [TestMethod]
    public void DeletedStandaloneScriptResolvesAtTheBasis()
    {
        const string path = "eng/scripts/find_project_path.py";
        ScopeCoordinate basis = Assert.ContainsSingle(CiScope.Owners(Revision(path), [path], [],
            [], Tasks, Hk, null, [path]));
        Assert.AreEqual("native-hk-python-lint", Assert.ContainsSingle(basis.Reasons).Rule);
        ScopeCoordinate candidate = Assert.ContainsSingle(CiScope.Owners(Revision(), [path], [],
            [], Tasks, Hk));
        Assert.IsFalse(candidate.Present);
        Assert.IsEmpty(candidate.Reasons);
        var bare = new GitRevision(Basis, [new(path, "100644", "blob")]);
        // Without committed hk.pkl and ci.yml the endpoint has no HK lint owner.
        Assert.IsFalse(Assert.ContainsSingle(CiScope.Owners(bare, [path], [], [], Tasks, Hk,
            null, [path])).Reasons.Any(reason => reason.Rule == "native-hk-python-lint"));
    }

    [TestMethod]
    [DataRow("src/conftest.py")]
    [DataRow("tests/eng/helper.py")]
    [DataRow("tests/tools/script.py")]
    [DataRow("eng/scripts/sync_python_version.py")]
    [DataRow("eng/scripts/release_batch_dispatch.py")]
    [DataRow("eng/scripts/release_triage.py")]
    [DataRow("src/private/lib/scholarly-publication/tool.py")]
    [DataRow(".agents/tool.py")]
    [DataRow(".github/scripts/tool.py")]
    [DataRow("a/generated/tool.py")]
    [DataRow("src/private/lib/scan-restoration/skills/x/tool.py")]
    public void NonStandaloneOrExcludedScriptsKeepPythonResponsibility(string path)
    {
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(Revision(path), [path], [],
            [], Tasks, Hk, null, [path]));
        string rows = string.Join(", ", row.Reasons.Select(item => item.Owner + ":" + item.Rule));
        Assert.IsTrue(row.Reasons.Any(reason => reason.Owner == "python"), rows);
        Assert.IsFalse(row.Reasons.Any(reason => reason.Rule == "native-hk-python-lint"), rows);
    }

    [TestMethod]
    [DataRow(".config/dotnet-tools.json")]
    [DataRow("Directory.Build.props")]
    [DataRow("pnpm-lock.yaml")]
    [DataRow("eng/scripts/check_supply_chain_policy.py")]
    [DataRow("tests/private/app/workflow-delivery/Native/Ruby/.bundle/config")]
    [DataRow("src/public/lib/asciidoctor-latexmath/.bundle/config")]
    [DataRow("src/public/lib/Directory.Packages.props")]
    public void SupplyChainPolicyInputsReceivePythonResponsibility(string path)
    {
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(Revision(path), [path], [],
            [], Tasks, Hk));
        string rows = string.Join(", ", row.Reasons.Select(item => item.Owner + ":" + item.Rule));
        Assert.IsTrue(row.Reasons.Any(reason => reason.Owner == "python" &&
            reason.Rule == "native-python-caller-responsibility"), rows);
    }

    [TestMethod]
    public void ScriptsWithoutInlineMetadataKeepPythonResponsibility()
    {
        const string path = "eng/scripts/workflow_delivery_v3_hk.py";
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(Revision(path), [path], [],
            [], Tasks, Hk));
        Assert.AreEqual("python", Assert.ContainsSingle(row.Reasons).Owner);
    }

    [TestMethod]
    public void RecordTaskScriptsKeepRecordOwnerWithoutPythonLint()
    {
        const string path = "eng/scripts/check_repository_records.py";
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(Revision(path), [path], [],
            [], Tasks, Hk, null, [path]));
        Assert.AreEqual("record-system", Assert.ContainsSingle(row.Reasons).Owner);
    }

    [TestMethod]
    [DataRow("# /// script\n# dependencies = []\n# ///\n", true)]
    [DataRow("# /// script\r\n# ///\r\n", true)]
    [DataRow("# /// script\n# dependencies = []\n", false)]
    [DataRow("#!/usr/bin/env python\n# /// script\n# ///\n", false)]
    [DataRow("", false)]
    [DataRow(null, false)]
    public void InlineScriptMetadataRequiresTheOpeningFirstLineAndAClosingLine(string? text,
        bool expected) => Assert.AreEqual(expected, CiScope.InlineScriptMetadata(text));

    [TestMethod]
    public void HkWorkflowLintRequiresCommittedHkAndCiWorkflow()
    {
        const string path = ".github/workflows/lint.yaml";
        var revision = new GitRevision(Basis, [new(path, "100644", "blob")]);
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(revision, [path], [], [],
            Tasks, Hk));
        Assert.IsFalse(row.Reasons.Any(reason => reason.Rule == "native-hk-workflow-lint"));
    }

    [TestMethod]
    public void DeletedWorkflowResolvesAtTheBasisAndConfirmsAbsenceAtTheCandidate()
    {
        const string path = ".github/workflows/official.yml";
        ScopeCoordinate basis = Assert.ContainsSingle(CiScope.Owners(Revision(path), [path], [],
            [], Tasks, Hk));
        Assert.IsTrue(basis.Present);
        Assert.IsTrue(basis.Reasons.Any(reason => reason.Owner == "conformance" &&
            reason.Rule == "native-hk-workflow-lint"));
        ScopeCoordinate candidate = Assert.ContainsSingle(CiScope.Owners(Revision(), [path],
            [], [], Tasks, Hk));
        Assert.IsFalse(candidate.Present);
        Assert.IsEmpty(candidate.Reasons);
    }

    [TestMethod]
    public void DeletedToolingReferencesKeepConfirmedAbsence()
    {
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(Revision(), ["global.pkl"],
            [], [], Tasks, Hk, new ToolingConfiguration(ToolingHk, ToolingRenovate)));
        Assert.IsFalse(row.Present);
        Assert.IsEmpty(row.Reasons);
    }

    [TestMethod]
    [DataRow("eng/scripts/hk_scope_drift.py", true)]
    [DataRow("eng/scripts/tla.py", true)]
    [DataRow("eng/linter/TlaSanyCheck.java", true)]
    [DataRow("src/private/app/workflow-delivery/Repository/resources/hk-scope-copies.json", false)]
    public void HkScopeDriftInputsResolveAgainstCommittedHk(string path, bool python)
    {
        var tooling = new ToolingConfiguration(
            File.ReadAllText(Path.Combine(Root(), CiScope.HkConfiguration)), null);
        ScopeCoordinate row = Assert.ContainsSingle(CiScope.Owners(Revision(path), [path], [],
            [], Tasks, Hk, tooling));
        string rows = string.Join(", ", row.Reasons.Select(item => item.Owner + ":" + item.Rule));
        Assert.IsTrue(row.Reasons.Any(reason => reason.Owner == "conformance" &&
            reason.Rule == "literal-tooling-reference"), rows);
        Assert.AreEqual(python, row.Reasons.Any(reason => reason.Owner == "python"), rows);
    }

    [TestMethod]
    [DataRow(CiScope.WorkflowLint, ".github/workflows/ci.yml", true)]
    [DataRow(CiScope.WorkflowLint, ".github/ci.yml", false)]
    [DataRow(CiScope.ShellLint, "x/.agents/y.sh", true)]
    [DataRow(CiScope.ShellLint, ".agents/y.sh", false)]
    [DataRow(CiScope.PythonLint, "src/private/lib/scan-restoration/skills/a/b.py", false)]
    [DataRow(CiScope.PythonLint, "src/private/lib/scan-restoration/x.py", true)]
    public void EmbeddedHkCopiesSelectTheirFiles(string rule, string path, bool expected) =>
        Assert.AreEqual(expected, CiScope.HkCopy(rule, path));

    [TestMethod]
    public void CurrentToolingReferencesResolveTheirOwnersInCommittedConfiguration()
    {
        string root = Root();
        var tooling = new ToolingConfiguration(
            File.ReadAllText(Path.Combine(root, CiScope.HkConfiguration)),
            File.ReadAllText(Path.Combine(root, CiScope.RenovateConfiguration)));
        foreach (string path in new[] { "eng/scripts/Update-RenovateGlobalJsonArtifacts.ps1",
            "eng/scripts/sync_python_version.py", "eng/scripts/update_node_release_schedule.py",
            "eng/node-release-schedule.json" })
            Assert.IsTrue(CiScope.ReferencesPath(tooling.Renovate!, path), path);
        Assert.IsFalse(CiScope.ReferencesPath(tooling.Hk!, "PklProject"));
        Assert.IsFalse(CiScope.ReferencesPath(tooling.Hk!, ".editorconfig"));
    }

    private static readonly string[] ApmSources = [".github/workflows/ci.yml", "apm.lock.yaml"];
    private static readonly string[] WorkflowLintSources = [".github/workflows/ci.yml",
        "hk.pkl"];
    private const string HkSource = "hk.pkl";
    private const string RenovateSource = "renovate.json";
    private const string ToolingHk = """
        local steps = new Mapping<String, Step> {
          ["guard"] { check = "pwsh -File eng/linter/check.ps1 -Source global.pkl" }
          ["editorconfig"] = (Steps.editorconfig_check) { glob = List("PklProject.deps.json") }
          ["editorconfig-config"] { check = new Command {
            argv = List(
              "editorconfig-checker", "-config", ".editorconfig-checker.json", "--", "{{files}}"
            )
          } }
          ["update"] { fix = "pwsh -File eng/scripts/update.ps1" }
        }
        """;
    private const string ToolingRenovate = """
        {"postUpgradeTasks": {"commands": ["pwsh -File eng/scripts/update.ps1"],
          "fileFilters": ["global.pkl", "global.json"]}}
        """;

    private static readonly RecordTaskOwner[] Tasks = [
        new("eng/scripts/check_repository_records.py",
            "record-control:repository-record-validation"),
        new("tests/eng/test_repository_records.py", "record-regression:records:test")];

    private static GitRevision Revision(params string[] paths) => new(Basis,
        [.. new[] { ".github/workflows/ci.yml", "hk.pkl", "mise.toml", "pyproject.toml",
                "tests/eng/test_python_runtime.py", "Gemfile", "src/lib/gem/gem.gemspec",
                "dirs.proj", "apm.yml", ControlTestInputs.Project,
                "src/private/lib/hk/Config.pkl", "src/private/lib/hk/steps/Typos.pkl",
                CiScope.RenovateConfiguration,
                "src/private/lib/scholarly-publication/pyproject.toml",
                CiScope.FamilyCatalog }
            .Concat(paths).Distinct(StringComparer.Ordinal)
            .Select(path => new GitEntry(path, "100644", "blob"))]);

    private static GitComparison Comparison(params string[] paths) =>
        new(Revision(paths), Revision(paths), paths);

    private static string Root()
    {
        string directory = AppContext.BaseDirectory;
        while (!File.Exists(Path.Combine(directory, "global.json")))
            directory = Path.GetDirectoryName(directory) ??
                throw new InvalidDataException("Missing source root.");
        return directory;
    }
}
