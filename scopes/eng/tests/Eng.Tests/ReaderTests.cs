using System.Text;
using System.Text.Json;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace Eng.Tests;

[TestClass]
public class ReaderTests
{
    [TestMethod]
    [DataRow("null")]
    [DataRow("""{"components":{},"components":{},"groups":{}}""")]
    [DataRow("""{"components":{"a":null},"groups":{}}""")]
    [DataRow("""{"components":{},"groups":null}""")]
    [DataRow("""{"Components":{},"groups":{}}""")]
    [DataRow("""{"components":{},"groups":{},"version":1}""")]
    [DataRow("""{"components":{},"groups":{"g":{"components":{},"projects":["other/p.csproj"]}}}""")]
    [DataRow("""{"components":{},"groups":{"g":{"components":{},"projects":[null]}}}""")]
    [DataRow("""{"components":{},"groups":{"g":{"components":{"C":null},"projects":[]}}}""")]
    public void RejectMalformedDocument(string input)
    {
        // Preserve the earlier malformed wire cases. Also exercise the
        // same faults with the new required map and a nonempty group.
        Reject(input);
        if (input.StartsWith('{'))
        {
            const string member = """
                "components":{"A":{"primaryProject":"A.csproj","additionalProjects":[],"contracts":{}}},"projects":
                """;
            Reject(input.Insert(1, "\"jointContracts\":{},")
                .Replace("\"components\":{},\"projects\":", member, StringComparison.Ordinal));
        }
    }

    private static void Reject(string input) =>
        Assert.Throws<JsonException>(() => CatalogReader.Decode(Encoding.UTF8.GetBytes(input)));

    [TestMethod]
    [DataRow("""{"components":{},"groups":{}}""")]
    [DataRow("""{"components":{},"groups":{},"jointContracts":null}""")]
    [DataRow("""{"components":{},"groups":{"g":{"components":{},"projects":[]}},"jointContracts":{}}""")]
    [DataRow("""{"components":{},"groups":{},"jointContracts":{"../bad":{"participants":["A","B"],"projects":[]}}}""")]
    public void RequiresCurrentOwnerShape(string input) => Reject(input);

    [TestMethod]
    [DataRow("null")]
    [DataRow("""{"participants":["A","B"]}""")]
    [DataRow("""{"participants":["A"],"projects":[]}""")]
    [DataRow("""{"participants":["A","A"],"projects":[]}""")]
    [DataRow("""{"participants":["A",null],"projects":[]}""")]
    [DataRow("""{"participants":["A","B"],"projects":["src/App.csproj"]}""")]
    [DataRow("""{"participants":["A","B"],"projects":["tests/T.csproj","tests/T.csproj"]}""")]
    [DataRow("""{"participants":["A","B"],"projects":[],"primaryProject":"a"}""")]
    [DataRow("""{"participants":["A","B"],"projects":[],"components":{}}""")]
    public void RejectInvalidJointContract(string contract) =>
        Reject("""{"components":{},"groups":{},"jointContracts":{"Pair":""" + contract + "}}");

    [TestMethod]
    [DataRow("""{"primaryProject":"a","additionalProjects":[]}""")]
    [DataRow("""{"primaryProject":"a","additionalProjects":null,"contracts":{}}""")]
    [DataRow("""{"primaryProject":"a","additionalProjects":[null],"contracts":{}}""")]
    [DataRow("""{"primaryProject":"a","additionalProjects":["a"],"contracts":{}}""")]
    [DataRow("""{"primaryProject":"a","additionalProjects":["b","b"],"contracts":{}}""")]
    [DataRow("""{"primaryProject":"a","additionalProjects":[],"contracts":{"app":"internal"}}""")]
    [DataRow("""{"primaryProject":"a","additionalProjects":[],"contracts":{"unknown":"private"}}""")]
    [DataRow("""{"primaryProject":"a","primaryProject":"b","additionalProjects":[],"contracts":{}}""")]
    [DataRow("""{"primaryProject":"a","additionalProjects":[],"contracts":{},"name":"b"}""")]
    [DataRow("""{"primaryProject":"tests/a","additionalProjects":[],"contracts":{}}""")]
    [DataRow("""{"primaryProject":"../a","additionalProjects":[],"contracts":{}}""")]
    [DataRow("""{"primaryProject":"a","additionalProjects":["a//b"],"contracts":{}}""")]
    public void RejectInvalidSibling(string value)
    {
        var input = """{"components":{},"groups":{"g":{"projects":[],"components":{"child":""" + value + "}}}}";
        RejectMalformedDocument(input);
    }

    [TestMethod]
    public async Task NoWorktreeOrEvaluator()
    {
        var outside = await Eng.Program.RunAsync(null, ".", (_, _, _) =>
            Task.FromResult(Workspace.Output("", 128, "not a worktree")), new Disk());
        Assert.AreEqual("checkout-unavailable", outside.Diagnostics.Single().Code);
        Assert.AreEqual(1, outside.ExitCode);
        var ws = new Workspace { Export = new(null, [], "not found") };
        var result = await ws.Run(null);
        Assert.AreEqual("incomplete", result.Status);
        Assert.AreEqual("catalog-evaluation", result.Diagnostics.Single().Code);
        Assert.IsEmpty(ws.Visits);
        Assert.AreEqual(0, ws.Scans);
    }

    [TestMethod]
    public async Task OnlyVerifiedScopesMayBePublished()
    {
        var ws = new Workspace();
        var empty = await ws.Run(null, includeScopes: true);
        Assert.AreEqual("ok", empty.Status);
        var repository = empty.Scopes!.Single();
        Assert.AreEqual("repository", repository.Owner.Kind);
        Assert.IsEmpty(repository.EligibleTests);
        Assert.IsNull(repository.Tests);
        Assert.AreEqual(1, ws.Exports);
        Assert.AreEqual(1, ws.Scans);

        ws.MakeDirectory("repo");
        ws.Denied.Add("repo/tests");
        var blocked = await ws.Run(null, includeScopes: true);
        Assert.AreEqual("incomplete", blocked.Status);
        Assert.IsNull(blocked.Scopes);
        Assert.IsNull((await ws.Run(null)).Scopes);
        ws.Denied.Clear();

        ws.Catalog.Components["tests/Child"] = new("Child.csproj", [], []);
        ws.Add("tests/Child/Child.csproj", "<Project />");
        var invalid = await ws.Run(null, includeScopes: true);
        Assert.IsNull(invalid.Scopes);
        Assert.AreEqual("root-conflict", invalid.Diagnostics.Single().Code);

        ws.Catalog.Components.Clear();
        ws.Listing = new(0, [0xff, 0], "");
        var partial = await ws.Run(null, includeScopes: true);
        Assert.IsNull(partial.Scopes);
        Assert.AreEqual("incomplete", partial.Status);
    }

    [TestMethod]
    public async Task EmptyCatalogStillRequiresCompleteCoverage()
    {
        var ws = new Workspace();
        Assert.AreEqual("ok", (await ws.Run(null)).Status);
        ws.Listing = new(0, [0xff, 0, 1], "");
        var partial = await ws.Run(null);
        Assert.AreEqual("incomplete", partial.Status);
        Assert.AreEqual(2, partial.Diagnostics.Length);
    }

    [TestMethod]
    [DataRow("Orders.Core.csproj", "<Project />", "Orders.Core", false)]
    [DataRow("T.csproj", "<Project Sdk='MSTest.Sdk/4.5.3' />", "T", true)]
    [DataRow("T.csproj", "<Project Sdk='Microsoft.NET.Sdk; MSTest.Sdk/4.5.3' />", "T", true)]
    [DataRow("T.csproj", "<Project><Sdk Name='MSTest.Sdk' Version='4.5.3' /></Project>", "T", true)]
    [DataRow("T.csproj", "<Project><Sdk Name='MSTest.Sdk' Condition='false' /></Project>", "T", false)]
    [DataRow("T.csproj", "<Project><Import Project='missing.props' /></Project>", "T", false)]
    [DataRow("T.csproj", "<Project><Import Project='Sdk.props' Sdk='MSTest.Sdk' Condition='false' /></Project>", "T", false)]
    [DataRow("T.csproj", "<Project><ImportGroup Condition='x'><Import Project='Sdk.targets' Sdk='MSTest.Sdk' /></ImportGroup></Project>", "T", false)]
    [DataRow("T.csproj", "<Project><ImportGroup><Import Project='Sdk.props' Sdk='MSTest.Sdk' /></ImportGroup></Project>", "T", true)]
    [DataRow("T.csproj", "<Project><PropertyGroup><IsTestProject>$(Flag)</IsTestProject></PropertyGroup></Project>", "T", false)]
    [DataRow("T.csproj", "<Project><PropertyGroup><IsTestProject>true</IsTestProject></PropertyGroup></Project>", "T", true)]
    [DataRow("T.csproj", "<Project><PropertyGroup><IsTestproject>true</IsTestproject></PropertyGroup></Project>", "T", true)]
    [DataRow("T.csproj", "<Project><PropertyGroup><istestproject Condition='false'>true</istestproject></PropertyGroup></Project>", "T", false)]
    [DataRow("T.csproj", "<Project><PropertyGroup Condition='x'><IsTestProject>true</IsTestProject></PropertyGroup></Project>", "T", false)]
    [DataRow("pyproject.toml", "[project]\nname='Order_._Parser'\n[tool.uv]\npackage=false", "order-parser", false)]
    [DataRow("package.json", """{"name":"@team/app","private":true}""", "@team/app", false)]
    [DataRow("package.json", """{"name":"@team/_internal"}""", "@team/_internal", false)]
    [DataRow("package.json", """{"name":"Orders.Core"}""", "Orders.Core", false)]
    [DataRow("package.json", """{"name":"app","private":true,"workspaces":[]}""", "app", false)]
    [DataRow("package.json", """{"name":"client","private":true,"workspaces":["*"],"exports":"."}""", "client", false)]
    [DataRow("apm.yml", "name: mixed\ndependencies: {}\ntargets: [agent-skills]", "mixed", false)]
    [DataRow("apm.yml", "name: 'null'", "null", false)]
    [DataRow("apm.yml", "name: !!str 23", "23", false)]
    [DataRow("apm.yml", "name: 08", "08", false)]
    [DataRow("apm.yml", "name: 1e3", "1e3", false)]
    [DataRow("apm.yml", "name: 0.1.0", "0.1.0", false)]
    [DataRow("pyproject.toml", "[project]\nname='A'", "a", false)]
    public void ReadNativeIdentity(string path, string input, string expected, bool test)
    {
        var result = ProjectInspector.Inspect(new(path), Encoding.UTF8.GetBytes(input), bundle: true);
        Assert.AreEqual(FileRole.Project, result.Role);
        Assert.AreEqual(expected, result.Name);
        Assert.AreEqual(test, result.IsTest);
    }

    [TestMethod]
    [DataRow("<Project><NotAProject /></Project>")]
    [DataRow("<Project><PropertyGroup><IsTestProject xmlns='other'>true</IsTestProject></PropertyGroup></Project>")]
    public void RejectInvalidMsBuildStructure(string xml)
    {
        var result = ProjectInspector.Inspect(new("T.csproj"), Encoding.UTF8.GetBytes(xml));
        Assert.AreEqual(FileRole.Unresolved, result.Role);
        Assert.AreEqual("invalid-declaration", result.Error?.Code);
        Assert.IsNull(result.Name);
        Assert.IsFalse(result.IsTest);
    }

    [TestMethod]
    [DataRow("pyproject.toml", "[project]\nname='A'\nname='B'")]
    [DataRow("pyproject.toml", "[project]\nname='A'\n[project]\nversion='1'")]
    [DataRow("pyproject.toml", "[build-system]\nbuild-backend='custom'")]
    [DataRow("apm.yml", "name: A\nname: B")]
    [DataRow("apm.yml", "name: A\n---\nname: B")]
    [DataRow("A.csproj", "<Other />")]
    [DataRow("A.csproj", "<!DOCTYPE Project><Project/>")]
    [DataRow("package.json", """{"name":"A","name":"B"}""")]
    [DataRow("package.json", """{"name":"bad name","private":true,"main":"index.js"}""")]
    [DataRow("package.json", """{"name":"@team/"}""")]
    [DataRow("package.json", """{"name":"missing/scope"}""")]
    [DataRow("package.json", """{"name":"@scope/one/two"}""")]
    [DataRow("package.json", """{"name":"_private"}""")]
    [DataRow("package.json", """{"name":"app","scripts":{"start":"node server.js","start:prod":false}}""")]
    [DataRow("package.json", """{"name":"app","scripts":{"start:prod":false,"start":"node server.js"}}""")]
    [DataRow("package.json", """{"name":"app","private":true,"workspaces":["*"],"scripts":{"start":"run-something"}}""")]
    [DataRow("pyproject.toml", "tool = false")]
    [DataRow("pyproject.toml", "dependency-groups = false")]
    [DataRow("package.json", """{"name":"app","private":true,"workspaces":[false]}""")]
    [DataRow("package.json", """{"\udfff":"A"}""")]
    [DataRow("package.json", """{"name":"\ud800"}""")]
    [DataRow("pyproject.toml", "[project]\nname='Bad Name'")]
    [DataRow("pyproject.toml", "[project]\nname='.bad'")]
    [DataRow("pyproject.toml", "[project]\nname=\"bad\\n\"")]
    [DataRow("apm.yml", "name: null")]
    [DataRow("apm.yml", "name: true")]
    [DataRow("apm.yml", "name: 23")]
    [DataRow("apm.yml", "name: on")]
    [DataRow("apm.yml", "name: 12:34")]
    [DataRow("apm.yml", "name: 1.2")]
    [DataRow("apm.yml", "name: 2026-03-01T12:34:00Z")]
    [DataRow("apm.yml", "name: 2026-03-01")]
    [DataRow("apm.yml", "name: &id one\nalias: *id")]
    [DataRow("apm.yml", "name: !!int '23'")]
    [DataRow("package.json", "{")]
    public void UnresolvedDeclarationCannotSupplyName(string path, string input)
    {
        var result = ProjectInspector.Inspect(new(path), Encoding.UTF8.GetBytes(input), bundle: true);
        Assert.AreEqual(FileRole.Unresolved, result.Role);
        Assert.IsNull(result.Name);
        Assert.IsTrue(result.Error?.Incomplete);
    }

    [TestMethod]
    [DataRow("targets: false")]
    [DataRow("targets: [false]")]
    [DataRow("targets: []")]
    [DataRow("target: copilot\ntargets: [codex]")]
    [DataRow("dependencies: null")]
    [DataRow("dependencies: {apm: false}")]
    public async Task InvalidConsumerEvidenceCannotExemptAManifest(string settings)
    {
        var ws = new Workspace();
        ws.Add("apm.yml", $"name: local\nversion: 1.0.0\n{settings}");
        foreach (var query in new string?[] { "apm.yml", null })
        {
            var result = await ws.Run(query);
            Assert.IsNull(result.Context);
            Assert.AreEqual("incomplete", result.Status);
        }
    }

    [TestMethod]
    [DataRow("pyproject.toml", "[tool.ruff]\nline-length=88")]
    [DataRow("package.json", """{"name":"app","private":true,"workspaces":["src/*"]}""")]
    [DataRow("package.json", """{"name":"app","private":true,"workspaces":{"packages":["src/*"]}}""")]
    [DataRow("package.json", """{"name":"lab","private":true,"workspaces":["src/*"],"prettier":{"singleQuote":true},"eslintConfig":{"root":true}}""")]
    [DataRow("package.json", """{"name":"lab","private":true,"workspaces":["src/*"],"scripts":{"test":"node --test"}}""")]
    [DataRow("apm.yml", "name: local\ndependencies: {}\ntargets: [agent-skills]")]
    [DataRow("apm.yml", "name: local\ntarget: copilot")]
    [DataRow("apm.yml", "name: local\ntargets: copilot")]
    [DataRow("apm.yml", "name: local\ndevDependencies:\n  apm: [example/skill]")]
    public void ConfigurationNeedsNoRegistration(string path, string input)
    {
        var result = ProjectInspector.Inspect(new(path), Encoding.UTF8.GetBytes(input));
        Assert.AreEqual(FileRole.Configuration, result.Role);
    }
}
