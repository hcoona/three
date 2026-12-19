using System.Text.Json;

namespace Eng.Tests;

[TestClass]
public class TraceTests
{
    private const string Declaration = """
        {
          "problems": [],
          "records": [],
          "documents": [{
            "owner": ".",
            "requirements": {"R-1":"repo/docs/03-requirements/a.md"},
            "criteria": {"R-1":"repo/docs/06-acceptance/a.md"},
            "bases": {"repo/docs/03-requirements/a.md#r-1":["repo/docs/README.md"]},
            "references": {"R-1":[]},
            "routes": [{
              "owner": ".", "id": "R-1", "kind": "repository",
              "requirement": "repo/docs/03-requirements/a.md#r-1",
              "acceptance": "repo/docs/06-acceptance/a.md#r-1",
              "basis": "repo/docs/README.md", "implementation": "repo/scripts/task.py",
              "symbol": "read", "refinement": "observe input",
              "predicate": "same value", "manual": "review finding"
            }]
          }]
        }
        """;

    private static readonly string[] Paths =
    [
        "repo/docs/README.md", "repo/docs/03-requirements/a.md", "repo/docs/06-acceptance/a.md",
        "repo/docs/02-architecture/adr/README.md", "repo/scripts/task.py", "repo/AGENTS.md",
    ];

    private static Workspace Sample()
    {
        var ws = new Workspace();
        foreach (var path in Paths)
        {
            ws.Add(path, "data");
        }
        return ws;
    }

    [TestMethod]
    [DataRow(null)]
    [DataRow("repo/scripts/task.py")]
    public async Task OneSnapshot(string? query)
    {
        var ws = Sample();
        var calls = 0;
        var result = await ws.Trace((root, input) =>
        {
            calls++;
            Assert.IsTrue(Path.IsPathFullyQualified(root));
            using var request = JsonDocument.Parse(input);
            var names = request.RootElement.GetProperty("files").EnumerateArray().Select(v => v.GetString()).ToArray();
            CollectionAssert.AreEquivalent(Paths, names);
            var scope = request.RootElement.GetProperty("owners").EnumerateArray().Single();
            Assert.AreEqual(".", scope.GetProperty("root").GetString());
            return Task.FromResult(Workspace.Output(Declaration));
        }, query);
        Assert.AreEqual(1, calls);
        Assert.AreEqual(1, ws.Scans);
        Assert.AreEqual(1, ws.Exports);
        Assert.AreEqual("ok", result.Status, string.Join(";", result.Diagnostics.Select(p => p.Message)));
        Assert.AreEqual(query, result.Context?.Path);
        Assert.AreEqual("R-1", result.Trace!.Requirements.Single().Declaration.Id);
        Assert.IsNull(result.Scopes);
    }

    [TestMethod]
    [DataRow("exit")]
    [DataRow("extra")]
    [DataRow("no-reader")]
    [DataRow("field")]
    [DataRow("omitted")]
    [DataRow("missing-record")]
    [DataRow("no-index")]
    [DataRow("foreign")]
    [DataRow("duplicate")]
    public async Task IncompleteCannotPublish(string fault)
    {
        var ws = Sample();
        if (fault == "missing-record")
        {
            ws.Add("repo/docs/02-architecture/adr/0001-missing.md", "record");
        }

        var invalid = fault switch
        {
            "exit" => Workspace.Output(Declaration, 7),
            "extra" => Workspace.Output(Declaration + "{}"),
            "no-reader" => new ProcessOutput(null, [], "unavailable"),
            "field" => Workspace.Output(Declaration.Replace("\"problems\"", "\"problems\": [], \"problems\"")),
            "omitted" => Workspace.Output(Declaration.Replace("\"R-1\":\"repo/docs/03-requirements/a.md\"", "")),
            "no-index" => Workspace.Output(Declaration.Replace("\"criteria\"", "\"missing\"")),
            "foreign" => Workspace.Output(Declaration.Replace("\"owner\": \".\"", "\"owner\": \"scopes/other\"")),
            "duplicate" => Workspace.Output(Declaration.Replace("\"documents\": [", "\"documents\": [null,")),
            _ => Workspace.Output(Declaration),
        };
        var result = await ws.Trace((_, _) => Task.FromResult(invalid));
        Assert.AreEqual("incomplete", result.Status);
        Assert.AreEqual("trace-unavailable", result.Diagnostics.Single().Code);
        Assert.IsNull(result.Trace);
        Assert.IsNull(result.Scopes);
    }

    [TestMethod]
    [DataRow("warning")]
    [DataRow("conflict")]
    [DataRow("blocked")]
    public async Task NoDocumentsAfterFailedInventory(string fault)
    {
        var ws = Sample();
        if (fault == "warning")
        {
            ws.Listing = Workspace.Output("", 0, "warning: incomplete");
        }
        else if (fault == "conflict")
        {
            ws.Catalog.Components["scopes/A"] = new("A.csproj", [], []);
            ws.Catalog.Components["scopes/B"] = new("A.csproj", [], []);
            ws.Add("scopes/A/A.csproj", "<Project />");
            ws.Add("scopes/B/A.csproj", "<Project />");
        }
        else
        {
            ws.Links.Add("repo/scripts/linked");
        }
        var result = await ws.Trace((_, _) => throw new AssertFailedException("Unexpected observation."),
            fault == "blocked" ? "repo/scripts/linked/../task.py" : "repo/scripts/task.py");
        var code = fault switch
        {
            "warning" => "incomplete-scan",
            "conflict" => "identity-conflict",
            _ => "prohibited-path",
        };
        Assert.IsTrue(result.Diagnostics.Any(d => d.Code == code));
        Assert.IsNull(result.Trace);
        Assert.IsNull(result.Scopes);
        Assert.AreEqual(1, ws.Exports);
        Assert.AreEqual(1, ws.Scans);
    }
}
