using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace Eng.Tests;

[TestClass]
public class ProtocolTests
{
    private const string Main = "Orders/Orders.csproj";
    private const string Other = "Client/package.json";
    private const string Suite = "Orders/tests";
    private const string Helper = "Orders/Extra/Support.csproj";
    private const string Config = "Orders/Extra/package.json";
    private const string Source = "Orders/note.md";

    private static Workspace Example(string peer, string helper, string suite)
    {
        var ws = new Workspace();
        ws.Catalog.Components["Orders"] = new("Orders.csproj",
            helper is "unregistered" or "configuration" ? [] : ["Extra/Support.csproj"], []);
        ws.Catalog.Components["Client"] = new("package.json", [], []);
        ws.Add(Main, "<Project />");
        ws.Add(Source, "");
        ws.MakeDirectory("Client");
        if (peer != "missing")
        {
            ws.Add(Other, peer == "collision" ? """{"name":"Orders"}""" : """{"name":"Client"}""");
        }

        if (peer == "unknown")
        {
            ws.UnreadableFiles.Add(Other);
        }

        if (helper == "configuration")
        {
            ws.Add(Config, """{"type":"module"}""");
        }
        else
        {
            ws.Add(Helper, helper == "misplaced" ? """<Project Sdk="MSTest.Sdk/4.5.3" />""" : "<Project />");
            if (helper == "unresolved")
            {
                ws.UnreadableFiles.Add(Helper);
            }
        }

        if (suite == "present")
        {
            ws.MakeDirectory(Suite);
        }
        else if (suite == "linked")
        {
            ws.Links.Add(Suite);
        }

        return ws;
    }

    [TestMethod]
    public async Task VerificationCannotLoseAnUnreadableCompetingClaim()
    {
        var ws = Example("collision", "registered", "present");
        ws.FailFirstRead.Add(Other);
        var first = await ws.Run(null);
        Assert.AreEqual("incomplete", first.Status);
        Assert.AreEqual("read-failed", first.Diagnostics.Single().Code);
        Assert.AreEqual(Other, first.Diagnostics.Single().Path);

        var retry = await ws.Run(null);
        Assert.AreEqual("failed", retry.Status);
        Assert.AreEqual(2, retry.Diagnostics.Count(d => d.Code == "identity-conflict"));

        // A second read would return a conclusive configuration role.
        ws.Add(Other, """{"type":"module"}""");
        ws.FailFirstRead.Add(Other);
        var local = await ws.Run(Other);
        Assert.AreEqual("read-failed", local.Diagnostics.Single().Code);
        Assert.IsNull(local.Context);
        Assert.AreEqual("configuration", (await ws.Run(Other)).Context?.Role);
    }

    [TestMethod]
    public async Task InvalidPrimaryRulesOutAnOwnerButCannotClassifyTheFile()
    {
        var ws = Example("distinct", "registered", "present");
        ws.Add(Main, "<Project");
        var source = await ws.Run(Source);
        Assert.AreEqual("failed", source.Status);
        Assert.IsNull(source.Context);
        Assert.AreEqual("missing-identity", source.Diagnostics.Single().Code);
        Assert.AreEqual(Main, source.Diagnostics.Single().Path);
        Assert.AreEqual("ok", (await ws.Run(Other)).Status);
        foreach (var query in new string?[] { Main, null })
        {
            var result = await ws.Run(query);
            Assert.AreEqual("incomplete", result.Status);
            Assert.AreEqual("invalid-declaration", result.Diagnostics.Single().Code);
        }
    }

    [TestMethod]
    [DataRow("package.json", """{"private":true,"workspaces":["*"],"scripts":{"start":"run-something"}}""", false)]
    [DataRow("package.json", """{"name":"Orders","private":true,"workspaces":["*"],"scripts":{"start":"run-something"}}""", true)]
    [DataRow("apm.yml", "targets: false", false)]
    [DataRow("apm.yml", "name: null\ntargets: false", false)]
    [DataRow("apm.yml", "name: ''\ntargets: false", false)]
    [DataRow("apm.yml", "name: Orders\ntargets: false", true)]
    [DataRow("pyproject.toml", "[build-system]\nbuild-backend = 'custom'", false)]
    public async Task UncertainRoleMayStillRuleOutAnIdentity(string manifest, string text, bool hidesId)
    {
        var ws = new Workspace();
        ws.Catalog.Components["Orders"] = new("Orders.csproj", [], []);
        ws.Catalog.Components["Tools"] = new(manifest, [], []);
        ws.Add(Main, "<Project />");
        ws.Add($"Tools/{manifest}", text);
        Assert.AreEqual("incomplete", (await ws.Run($"Tools/{manifest}")).Status);
        Assert.AreEqual("incomplete", (await ws.Run(null)).Status);
        var answer = await ws.Run(Main);
        Assert.AreEqual(hidesId ? "incomplete" : "ok", answer.Status);
        Assert.AreEqual(hidesId ? null : "Orders", answer.Context?.Owner?.Id);
    }

    [TestMethod]
    public async Task IncompleteDeclarationDoesNotDiscardRegistrationConflicts()
    {
        const string manifest = "Orders/Rules/apm.yml";
        const string copy = "Orders/Rules/hooks/copy.json";
        var ws = new Workspace();
        ws.Catalog.Components["Orders"] = new("Orders.csproj", ["Rules/apm.yml"], []);
        ws.Catalog.Components["Orders/Rules"] = new("apm.yml", [], []);
        ws.Add(Main, "<Project />");
        ws.Add(manifest, "name: rules");
        ws.Add("Orders/Rules/SKILL.md", "Review");
        ws.Add(copy, "changed");
        ws.Add("apm.lock.yaml", "deployments:\n" + Record(copy, "{}"));
        foreach (var query in new string?[] { manifest, null })
        {
            var result = await ws.Run(query);
            Assert.AreEqual("incomplete", result.Status);
            Assert.IsNull(result.Context);
            CollectionAssert.AreEquivalent(new[] { "unresolved-evidence", "registration-conflict", "misplaced-project" },
                result.Diagnostics.Select(d => d.Code).ToArray());
        }
    }

    [TestMethod]
    [DataRow("name: tools", true)]
    [DataRow("name: Orders", true)]
    [DataRow("name: null", false)]
    [DataRow("targets: [copilot]", false)]
    public async Task AgentParseErrorsIdentifyTheSupportingFile(string manifest, bool hidesId)
    {
        const string path = "Package/.apm/agents/team/notes.md";
        var ws = new Workspace();
        ws.Catalog.Components["Package"] = new("apm.yml", [], []);
        ws.Catalog.Components["Orders"] = new("Orders.csproj", [], []);
        ws.Add(Main, "<Project />");
        ws.Add("Package/apm.yml", manifest);
        ws.Add("Package/SKILL.md", "Review");
        ws.Add(path, "---\n- note\n---\nText");
        foreach (var query in new string?[] { "Package/apm.yml", null })
        {
            var result = await ws.Run(query);
            Assert.AreEqual("incomplete", result.Status);
            var evidence = result.Diagnostics.Single(d => d.Code == "unresolved-evidence");
            Assert.AreEqual("Package/apm.yml", evidence.Path);
            Assert.AreEqual(path, evidence.RelatedPaths?.Single());
        }
        Assert.AreEqual(hidesId ? "incomplete" : "ok", (await ws.Run(Main)).Status);
    }

    [TestMethod]
    public async Task UnconditionalSdkImportsRequireATestLocation()
    {
        var ws = Example("distinct", "registered", "present");
        ws.Add(Helper, """
            <Project>
              <Import Project="Sdk.props" Sdk="MSTest.Sdk" Version="4.5.3" />
              <Import Project="Sdk.targets" Sdk="MSTest.Sdk" Version="4.5.3" />
            </Project>
            """);
        foreach (var query in new string?[] { Helper, null })
        {
            var result = await ws.Run(query);
            Assert.AreEqual("failed", result.Status);
            Assert.AreEqual("misplaced-project", result.Diagnostics.Single().Code);
        }
        Assert.AreEqual("ok", (await ws.Run(Source)).Status);
    }

    // CheckProtocol.tla, using independent expectations over the raw cases.
    [TestMethod]
    public async Task CheckProtocol()
    {
        var cases =
            from peer in new[] { "distinct", "missing", "unknown", "collision" }
            from helper in new[] { "registered", "unregistered", "misplaced", "configuration", "unresolved" }
            from suite in new[] { "present", "absent", "linked" }
            from scan in new[] { true, false }
            from export in new[] { "valid", "badDocument", "failedExit" }
            from query in new[] { Source, Main, helper == "configuration" ? Config : Helper, null }
            select (peer, helper, suite, scan, export, query);
        var count = 0;
        foreach (var (peer, helper, suite, scan, export, query) in cases)
        {
            var ws = Example(peer, helper, suite);
            var json = JsonSerializer.Serialize(ws.Catalog, JsonSerializerOptions.Web);
            ws.Export = export switch
            {
                "badDocument" => Workspace.Output(json + "{}"),
                "failedExit" => Workspace.Output(json, 23),
                _ => Workspace.Output(json, stderr: "Information from Pkl"),
            };
            if (!scan)
            {
                ws.Listing = Workspace.Output($"{Main}\0{Other}\0{(helper == "configuration" ? Config : Helper)}\0",
                    stderr: "warning: could not open directory 'Restricted/'");
            }

            var scenario = $"{query ?? "verify"} {peer} {helper} {suite} scan={scan} {export}";
            var result = await ws.Run(query);
            Assert.AreEqual(1, ws.Exports, scenario);
            Assert.AreEqual(query == null && export == "valid" ? 1 : 0, ws.Scans, scenario);
            Assert.AreEqual(result.Status == "ok" ? 0 : 1, result.ExitCode, scenario);
            Assert.AreEqual(result.Status == "ok", result.Diagnostics.Length == 0, scenario);
            if (export != "valid")
            {
                Assert.IsEmpty(ws.Visits, scenario);
                Assert.AreEqual("incomplete", result.Status, scenario);
                Assert.AreEqual("catalog-evaluation", result.Diagnostics.Single().Code, scenario);
                Assert.IsNull(result.Context, scenario);
            }
            else if (query == null)
            {
                var gap = !scan || peer == "unknown" || helper == "unresolved";
                var pass = peer == "distinct" && helper is "registered" or "configuration" && suite != "linked";
                Assert.AreEqual(gap ? "incomplete" : pass ? "ok" : "failed", result.Status, scenario);
                Assert.IsNull(result.Context, scenario);
                bool Has(string code, string path) => result.Diagnostics.Any(d => d.Code == code && d.Path == path);
                Assert.AreEqual(!scan, Has("incomplete-scan", "Restricted"), scenario);
                Assert.AreEqual(scan && peer == "missing", Has("missing-path", Other), scenario);
                Assert.AreEqual(peer == "unknown", Has("read-failed", Other), scenario);
                Assert.AreEqual(helper == "unresolved", Has("read-failed", Helper), scenario);
                Assert.AreEqual(peer == "collision", Has("identity-conflict", "Orders"), scenario);
                Assert.AreEqual(peer == "collision", Has("identity-conflict", "Client"), scenario);
                Assert.AreEqual(helper == "unregistered", Has("unregistered-project", Helper), scenario);
                Assert.AreEqual(helper == "misplaced", Has("misplaced-project", Helper), scenario);
                Assert.AreEqual(suite == "linked", Has("prohibited-path", Suite), scenario);
            }
            else if (query == Config)
            {
                Assert.AreEqual("ok", result.Status, scenario);
                Assert.AreEqual("configuration", result.Context?.Role, scenario);
                Assert.IsNull(result.Context?.Owner, scenario);
            }
            else
            {
                var owned = peer is "distinct" or "missing" && (query != Helper || helper == "registered");
                var gap = peer == "unknown" || (query == Helper && helper == "unresolved") || (owned && suite == "linked");
                Assert.AreEqual(gap ? "incomplete" : owned ? "ok" : "failed", result.Status, scenario);
                Assert.AreEqual(owned ? "Orders" : null, result.Context?.Owner?.Id, scenario);
                Assert.AreEqual(owned && suite == "present" ? Suite : null, result.Context?.Tests, scenario);
                Assert.AreEqual(owned && query != Source ? new ProjectInfo(query[7..], query == Main) : null,
                    result.Context?.Project, scenario);
                if (query != Helper)
                {
                    Assert.DoesNotContain(Helper, ws.Visits, scenario);
                }
            }

            count++;
        }

        Assert.AreEqual(1440, count);
    }

    private const string Skill = "Orders/.agents/skills/review-adr";
    private const string Manifest = Skill + "/apm.yml";
    private const string Text = Skill + "/SKILL.md";
    private const string Package = "name: review-adr";
    private const string Body = "Review";

    private static string Record(string path, string? content)
    {
        var digest = content == null ? "null" : "sha256:" + Convert.ToHexStringLower(
            SHA256.HashData(Encoding.UTF8.GetBytes(content)));
        return $"- kind: project-relative\n  value: {path}\n  content_hash: {digest}\n";
    }

    [TestMethod]
    [DataRow("copy")]
    [DataRow("manifestCopy")]
    [DataRow("changed")]
    [DataRow("independentUse")]
    [DataRow("otherRecord")]
    [DataRow("unreadable")]
    [DataRow("prohibited")]
    [DataRow("missingSuiteConflict")]
    [DataRow("suiteConflict")]
    public async Task CheckLocal(string mode)
    {
        foreach (var peer in new[] { "distinct", "unknown" })
        {
            var ws = Example(peer, "registered", mode == "missingSuiteConflict" ? "absent" : "present");
            ws.Add(Manifest, Package);
            ws.Add(Text, mode == "changed" ? "changed" : Body);
            var authored = mode is "otherRecord" or "independentUse";
            ws.Add("apm.lock.yaml", "deployments:\n" + Record(Skill, null) + Record(Manifest, Package)
                + (authored ? "" : Record(Text, Body)));

            if (mode == "prohibited")
            {
                ws.Links.Add(Skill);
            }
            if (mode == "unreadable")
            {
                ws.Denied.Add(Skill);
            }

            var clash = mode is "missingSuiteConflict" or "suiteConflict";
            if (clash)
            {
                ws.Catalog.Components[Suite + "/Nested"] = new("Nested.csproj", [], []);
            }

            // An unrecorded SKILL.md is independent evidence of use for a
            // deployed manifest. Query that manifest to observe the conflict.
            var query = clash ? Source : mode is "manifestCopy" or "independentUse" ? Manifest : Text;
            var result = await ws.Run(query);
            var deployment = mode is "copy" or "manifestCopy";
            var owner = (mode == "otherRecord" || clash) && peer == "distinct";
            var ok = deployment || (owner && !clash);
            Assert.AreEqual(ok ? "ok" : mode == "prohibited" ? "failed" : "incomplete", result.Status, peer);
            Assert.AreEqual(ok ? 0 : 1, result.ExitCode);
            Assert.AreEqual(deployment ? "deployment" : owner ? "owned" : null, result.Context?.Role);
            Assert.AreEqual(owner ? "Orders" : null, result.Context?.Owner?.Id);
            Assert.AreEqual(owner && ok ? Suite : null, result.Context?.Tests);
            Assert.IsNull(result.Context?.Project);
            Assert.AreEqual(0, ws.Scans);
            if (mode is "prohibited" or "unreadable")
            {
                Assert.DoesNotContain(query, ws.Visits);
            }
        }
    }

    [TestMethod]
    [DataRow(null)]
    [DataRow("old")]
    public async Task MissingOrChangedDigestIsNotARegistration(string? digest)
    {
        var ws = Example("distinct", "registered", "present");
        ws.Add(Manifest, Package);
        ws.Add("apm.lock.yaml", "deployments:\n" + Record(Manifest, digest));
        foreach (var query in new string?[] { Manifest, null })
        {
            var result = await ws.Run(query);
            Assert.AreEqual("incomplete", result.Status);
            Assert.AreEqual("unresolved-evidence", result.Diagnostics.Single().Code);
            Assert.IsNull(result.Context);
        }
    }

    [TestMethod]
    public async Task DeploymentDigestUsesTheOriginalBytes()
    {
        var ws = Example("distinct", "registered", "present");
        var bytes = "\uFEFF" + Package;
        ws.Add(Manifest, bytes);
        ws.Add("apm.lock.yaml", "\uFEFFdeployments:\n" + Record(Manifest, bytes));
        Assert.AreEqual("deployment", (await ws.Run(Manifest)).Context?.Role);
        Assert.AreEqual("ok", (await ws.Run(null)).Status);
        ws.Add(Manifest, Package);
        Assert.AreEqual("unresolved-evidence", (await ws.Run(Manifest)).Diagnostics.Single().Code);
    }

    [TestMethod]
    public async Task WorkspaceSelectionRequiresMatchingDeploymentEvidence()
    {
        const string settings = "Tools/pnpm-workspace.yaml";
        const string package = "Tools/package.json";
        var ws = new Workspace();
        ws.Add(package, """{"name":"lab","private":true}""");
        ws.Add(settings, "packages: ['members/*']");
        foreach (var digest in new[] { null, "packages: []" })
        {
            ws.Add("apm.lock.yaml", "deployments:\n" + Record(settings, digest));
            Assert.AreEqual("unresolved-evidence", (await ws.Run(settings)).Diagnostics.Single().Code);
            foreach (var query in new string?[] { package, null })
            {
                var result = await ws.Run(query);
                var error = result.Diagnostics.Single();
                Assert.AreEqual("incomplete", result.Status);
                Assert.AreEqual("unresolved-evidence", error.Code);
                Assert.AreEqual(package, error.Path);
                Assert.AreEqual(settings, error.RelatedPaths?.Single());
                Assert.IsNull(result.Context);
            }
        }

        ws.Add("apm.lock.yaml", "deployments:\n" + Record(settings, "packages: ['members/*']"));
        Assert.AreEqual("configuration", (await ws.Run(package)).Context?.Role);
        Assert.AreEqual("ok", (await ws.Run(null)).Status);
    }

    [TestMethod]
    [DataRow("hooks/check.json")]
    [DataRow(".apm/hooks/check.json")]
    [DataRow("check.agent.md")]
    [DataRow("check.prompt.md")]
    [DataRow("check.instructions.md")]
    [DataRow(".apm/agents/check.md")]
    [DataRow(".apm/agents/team/check.agent.md")]
    [DataRow(".apm/instructions/team/check.instructions.md")]
    public async Task AuthoredPrimitiveRequiresRegistration(string relative)
    {
        const string manifest = "Package/apm.yml";
        var ws = new Workspace();
        ws.Add(manifest, "name: tools\ntargets: [copilot]");
        var path = $"Package/{relative}";
        var content = relative.EndsWith(".json", StringComparison.Ordinal) ? "{}" : "---\ndescription: Check\n---\nCheck";
        ws.Add(path, content);
        Assert.AreEqual("unregistered-project", (await ws.Run(null)).Diagnostics.Single().Code);
        Assert.IsTrue((await ws.Run(manifest)).Diagnostics.Any(d => d.Code == "unregistered-project"));

        ws.Catalog.Components["Package"] = new("apm.yml", [], []);
        Assert.AreEqual("ok", (await ws.Run(null)).Status);
        Assert.AreEqual("tools", (await ws.Run(manifest)).Context?.Owner?.Id);

        ws.Catalog.Components.Clear();
        ws.Add("apm.lock.yaml", "deployments:\n" + Record(path, content));
        Assert.AreEqual("configuration", (await ws.Run(manifest)).Context?.Role);
        ws.Add(path, "changed");
        Assert.AreEqual("unresolved-evidence", (await ws.Run(null)).Diagnostics.Single().Code);
    }

    [TestMethod]
    [DataRow("hooks/own.json", true)]
    [DataRow("hooks/own.json", false)]
    [DataRow("SKILL.md", true)]
    public async Task AuthoredFilesDoNotHideDisputedBundleEvidence(string authored, bool first)
    {
        const string manifest = "Package/apm.yml";
        const string copy = "Package/hooks/copy.json";
        var ws = new Workspace();
        ws.Catalog.Components["Package"] = new("apm.yml", [], []);
        ws.Add(manifest, "name: tools");
        ws.Add("apm.lock.yaml", "deployments:\n" + Record(copy, "{}"));
        if (first)
        {
            ws.Add($"Package/{authored}", "{}");
        }
        ws.Add(copy, "changed");
        if (!first)
        {
            ws.Add($"Package/{authored}", "{}");
        }

        foreach (var query in new string?[] { manifest, null })
        {
            var result = await ws.Run(query);
            Assert.AreEqual("incomplete", result.Status);
            Assert.AreEqual("unresolved-evidence", result.Diagnostics.Single().Code);
            Assert.Contains(copy, result.Diagnostics.Single().Message);
        }

        ws.Add(copy, "{}");
        Assert.AreEqual("ok", (await ws.Run(null)).Status);
    }

    [TestMethod]
    public async Task AgentDocumentsAndNestedHookDataAreNotPrimitives()
    {
        var ws = new Workspace();
        ws.Add("apm.yml", "name: tools\ndependencies: {}");
        ws.Add(".apm/agents/notes.md", "---\ntitle: Notes\n---\nRead me");
        ws.Add(".apm/agents/notes.agent.md", "---\ntitle: Notes\n---\nRead me");
        ws.Add("hooks/data/example.json", "{}");
        ws.Add("docs/check.instructions.md", "Example");
        Assert.AreEqual("configuration", (await ws.Run("apm.yml")).Context?.Role);
        ws.Add(".apm/agents/plain.md", "Review all changes.");
        Assert.AreEqual("unregistered-project", (await ws.Run(null)).Diagnostics.Single().Code);
    }

    [TestMethod]
    public async Task NestedPrimitiveEvidenceRequiresAccessibleDirectories()
    {
        var ws = new Workspace();
        ws.Add("apm.yml", "name: tools\ndependencies: {}");
        const string folder = ".apm/instructions/team";
        ws.Add(folder + "/check.instructions.md", "Check");
        ws.Denied.Add(folder);
        Assert.AreEqual("incomplete", (await ws.Run(null)).Status);
        ws.Denied.Clear();
        ws.Links.Add(folder);
        Assert.AreEqual("incomplete", (await ws.Run("apm.yml")).Status);
        Assert.IsFalse(ws.Visits.Any(p => p.StartsWith(folder + "/", StringComparison.Ordinal)));
    }

    [TestMethod]
    [DataRow("hooks")]
    [DataRow("skills")]
    [DataRow(".apm")]
    [DataRow(".apm/instructions")]
    public async Task AnOrdinaryFileCannotContainPrimitives(string name)
    {
        var ws = new Workspace();
        ws.Add("apm.yml", "name: tools\ntargets: [copilot]");
        ws.Add(name, "notes");
        Assert.AreEqual("configuration", (await ws.Run("apm.yml")).Context?.Role);
        Assert.AreEqual("ok", (await ws.Run(null)).Status);

        ws.Add("SKILL.md", "Review");
        Assert.AreEqual("unregistered-project", (await ws.Run(null)).Diagnostics.Single().Code);
    }

    [TestMethod]
    public async Task EmptyPrimitiveDirectoryIsNotAnAuthoredBundle()
    {
        var ws = new Workspace();
        ws.Add("apm.yml", "name: tools\ndependencies: {}");
        ws.MakeDirectory(".apm");
        Assert.AreEqual("configuration", (await ws.Run("apm.yml")).Context?.Role);
        ws.Add(".apm/instructions/style.instructions.md", "Style");
        Assert.AreEqual("unregistered-project", (await ws.Run(null)).Diagnostics.Single().Code);
    }
}
