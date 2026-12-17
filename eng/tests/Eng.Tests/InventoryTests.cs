using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace Eng.Tests;

[TestClass]
public class InventoryTests
{
    private const string Target = "Orders/Client/package.json";
    private const string Gone = "Orders/Gone.csproj";

    // CheckInventory.tla. A separate absent project makes the difference
    // between unobserved paths and unreadable contents visible in the result.
    [TestMethod]
    public async Task CheckInventory()
    {
        var cases =
            from source in new[] { "tracked", "added", "ignored" }
            from state in new[] { "project", "outside", "unresolved", "absent", "unseen" }
            from registered in new[] { true, false }
            from covered in new[] { true, false }
            select (source, state, registered, covered);

        var count = 0;
        foreach (var (source, state, registered, covered) in cases)
        {
            var ws = new Workspace();
            ws.Catalog.Components["Orders"] = new("Orders.csproj",
                registered ? ["Gone.csproj", "Client/package.json"] : ["Gone.csproj"], []);
            ws.Add("Orders/Orders.csproj", "<Project />");
            ws.MakeDirectory("Orders/Client");
            if (state != "absent")
            {
                ws.Add(Target, state == "outside" ? """{"type":"module"}""" : """{"name":"Client"}""");
            }

            if (state == "unseen")
            {
                ws.Denied.Add("Orders/Client");
            }
            else if (state == "unresolved")
            {
                ws.UnreadableFiles.Add(Target);
            }

            // Git combines tracked and non-ignored local names into one list.
            ws.Listing = Workspace.Output(source == "ignored" ? "" : Target + "\0", covered ? 0 : 1);
            var result = await ws.Run(null);
            var scenario = $"{source} {state} registered={registered} covered={covered}";
            var inScope = source != "ignored" || registered;
            var complete = covered && (!inScope || state != "unseen");
            bool Has(string code, string path) => result.Diagnostics.Any(d => d.Code == code && d.Path == path);
            Assert.AreEqual(complete, Has("missing-path", Gone), scenario);
            Assert.AreEqual(complete && registered && state == "absent", Has("missing-path", Target), scenario);
            Assert.AreEqual(inScope && !registered && state == "project", Has("unregistered-project", Target), scenario);
            Assert.AreEqual(registered && state == "outside", Has("registration-conflict", Target), scenario);
            Assert.AreEqual(inScope && state == "unresolved", Has("read-failed", Target), scenario);
            Assert.AreEqual(!complete, result.Diagnostics.Any(d => d.Code == "incomplete-scan"), scenario);
            Assert.AreEqual(!complete || (inScope && state == "unresolved") ? "incomplete" : "failed",
                result.Status, scenario);
            count++;
        }

        Assert.AreEqual(60, count);
    }

    [TestMethod]
    public async Task GitSpellingDoesNotOverrideTheWorkingFile()
    {
        var ws = new Workspace(ignoreCase: true);
        ws.Catalog.Components["Orders"] = new("Orders.csproj", [], []);
        ws.Add("Orders/Orders.csproj", "<Project />");
        ws.Listing = Workspace.Output("orders/Orders.csproj\0");
        Assert.AreEqual("ok", (await ws.Run(null)).Status);
        Assert.AreEqual("Orders", (await ws.Run("orders/Orders.csproj")).Context?.Owner?.Id);

        ws.Add("Client/package.json", """{"name":"client"}""");
        ws.Listing = Workspace.Output("orders/Orders.csproj\0client/Package.json\0");
        var missing = (await ws.Run(null)).Diagnostics.Single();
        Assert.AreEqual("unregistered-project", missing.Code);
        Assert.AreEqual("Client/package.json", missing.Path);
        ws.Catalog.Components["Client"] = new("Package.json", [], []);
        var rejected = await ws.Run(null);
        Assert.IsTrue(rejected.Diagnostics.Any(d => d.Code == "prohibited-path"));
        ws.Catalog.Components["Client"] = new("package.json", [], []);
        Assert.AreEqual("ok", (await ws.Run(null)).Status);
    }

    [TestMethod]
    [DataRow("Package.json", false)]
    [DataRow("package.json", true)]
    public async Task OnlyNativeLeafNamesAreCandidates(string leaf, bool candidate)
    {
        var ws = new Workspace();
        ws.Add(leaf, "");
        ws.Links.Add(leaf);
        var result = await ws.Run(null);
        Assert.AreEqual(candidate ? "failed" : "ok", result.Status);
        if (candidate)
        {
            Assert.AreEqual("prohibited-path", result.Diagnostics.Single().Code);
        }
    }

    [TestMethod]
    public async Task BuildTargetTakesPrecedenceOverSharedPythonSettings()
    {
        var ws = new Workspace();
        const string path = "Tools/pyproject.toml";
        const string settings = """
            [project]
            name = "Example.Tools"
            [tool.uv]
            package = false
            [tool.ruff]
            line-length = 88
            [dependency-groups]
            dev = ["pytest"]
            """;
        ws.Add(path, settings);
        Assert.AreEqual("configuration", (await ws.Run(path)).Context?.Role);
        ws.Add(path, settings + "\n[tool.hatch.build.targets.wheel]\npackages = ['src/sample']");
        Assert.AreEqual("unregistered-project", (await ws.Run(null)).Diagnostics.Single().Code);
        ws.Catalog.Components["Tools"] = new("pyproject.toml", [], []);
        Assert.AreEqual("example-tools", (await ws.Run(path)).Context?.Owner?.Id);
        Assert.AreEqual("ok", (await ws.Run(null)).Status);
    }

    [TestMethod]
    [DataRow(true, "start", "node ./server.js")]
    [DataRow(false, "start", "node ./server.js")]
    [DataRow(false, "start:prod", "node dist/server.js")]
    [DataRow(true, "start:prod", "node .output/server/index.mjs")]
    [DataRow(true, "start", "node ./server.js --port 3000")]
    public async Task WorkspaceMayAlsoLaunchItsOwnApplication(bool pnpm, string script, string command)
    {
        var ws = new Workspace();
        var members = pnpm ? "" : "\"workspaces\":[\"members/*\"],";
        if (pnpm)
        {
            ws.Add("App/pnpm-workspace.yaml", "packages: ['members/*']");
        }

        const string path = "App/package.json";
        ws.Add(path, $$"""
            {
              "name": "orders-server", "private": true, {{members}}
              "prettier": {}, "scripts": { "{{script}}": "{{command}}" }
            }
            """);
        ws.Add("App/server.js", "throw new Error('Do not run');");
        ws.Add("App/dist/server.js", "throw new Error('Do not run');");
        ws.Add("App/.output/server/index.mjs", "throw new Error('Do not run');");
        Assert.AreEqual("unregistered-project", (await ws.Run(null)).Diagnostics.Single().Code);
        ws.Catalog.Components["App"] = new("package.json", [], []);
        Assert.AreEqual("orders-server", (await ws.Run(path)).Context?.Owner?.Id);
        Assert.AreEqual("ok", (await ws.Run(null)).Status);
    }

    [TestMethod]
    public async Task PrivateWorkspaceCanSelectMembersOutsidePackageJson()
    {
        var ws = new Workspace();
        ws.Catalog.Components["members/client"] = new("package.json", [], []);
        ws.Add("members/client/package.json", """{"name":"@example/client","private":true}""");
        ws.Add("package.json", """{"name":"lab","version":"1.0.0","private":true}""");
        ws.Add("pnpm-workspace.yaml", "packages: ['members/*']");

        Assert.AreEqual("configuration", (await ws.Run("package.json")).Context?.Role);
        Assert.AreEqual("ok", (await ws.Run(null)).Status);
        Assert.AreEqual("@example/client", (await ws.Run("members/client/package.json")).Context?.Owner?.Id);

        ws.Add("package.json", """{"name":"lab","private":true,"exports":"./index.js"}""");
        ws.Denied.Add("pnpm-workspace.yaml");
        ws.Visits.Clear();
        Assert.AreEqual("unregistered-project", (await ws.Run(null)).Diagnostics.Single().Code);
        Assert.IsFalse(ws.Visits.Contains("pnpm-workspace.yaml"));
    }

    [TestMethod]
    [DataRow("packages: []", "unregistered-project")]
    [DataRow("catalog: {}", "unregistered-project")]
    [DataRow("packages: [false]", "unresolved-evidence")]
    [DataRow("packages: [", "unresolved-evidence")]
    [DataRow(null, "unresolved-evidence")]
    public async Task WorkspaceExemptionRequiresMemberEvidence(string? settings, string code)
    {
        var ws = new Workspace();
        ws.Add("package.json", """{"name":"lab","private":true}""");
        ws.Add("pnpm-workspace.yaml", settings ?? "packages: ['members/*']");
        if (settings == null)
        {
            ws.Links.Add("pnpm-workspace.yaml");
        }

        var result = await ws.Run(null);
        Assert.AreEqual(code, result.Diagnostics.Single().Code);
        Assert.IsNull((await ws.Run("package.json")).Context);
    }

    [TestMethod]
    public async Task EachMissingRegistrationIdentifiesItsFirstMissingSegment()
    {
        var ws = new Workspace();
        ws.Catalog.Components["Orders"] = new("Orders.csproj", ["lib/One.csproj", "lib/Two.csproj"], []);
        ws.Add("Orders/Orders.csproj", "<Project />");
        var result = await ws.Run(null);
        Assert.AreEqual("failed", result.Status);
        CollectionAssert.AreEquivalent(new[] { "Orders/lib/One.csproj", "Orders/lib/Two.csproj" },
            result.Diagnostics.Select(d => d.Path).ToArray());
        foreach (var issue in result.Diagnostics)
        {
            Assert.AreEqual("missing-path", issue.Code);
            Assert.AreEqual("Orders/lib", issue.RelatedPaths?.Single());
        }
    }
}
