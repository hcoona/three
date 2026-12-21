using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace Eng.Tests;

[TestClass]
public class BoundaryTests
{
    private const string Group = "Checkout";
    private const string Parent = "Checkout/Orders";
    private const string Child = "Checkout/Orders/Rules";
    private const string Test = "tests/Unit.csproj";
    private const string Data = "Extra/tests/test_example.py";

    private static Workspace Example()
    {
        var ws = new Workspace();
        ws.Catalog.Groups[Group] = new(new()
        {
            ["Orders"] = new("Checkout.csproj", [Test], []),
            ["Orders/Rules"] = new("pyproject.toml", [], []),
        }, [Test]);
        ws.Add("AGENTS.md", "");
        foreach (var owner in new[] { Group, Parent, Child })
        {
            ws.Add($"{owner}/AGENTS.md", "");
            ws.Add($"{owner}/tests/README.md", "");
        }

        ws.Add($"{Parent}/Checkout.csproj", "<Project />");
        ws.Add($"{Child}/pyproject.toml", "[project]\nname='Order_Rules'");
        ws.Add($"{Child}/tests/AGENTS.md", "");
        ws.Add($"{Child}/tests/case", "");
        ws.Add($"{Child}/docs/AGENTS.md", "");
        ws.Add($"{Parent}/{Data}", "");
        ws.Add($"{Parent}/tests/fixtures/Broken.csproj.in", "invalid");
        ws.Add($"{Group}/OrdersExtra/item", "");
        foreach (var owner in new[] { Group, Parent })
        {
            ws.Add($"{owner}/{Test}", "<Project Sdk='MSTest.Sdk'/>");
        }

        return ws;
    }

    [TestMethod]
    [DataRow("absent", "ok", "ok")]
    [DataRow("suite-link", "incomplete", "failed")]
    [DataRow("suite-denied", "incomplete", "incomplete")]
    [DataRow("spelling", "ok", "failed")]
    [DataRow("missing", "ok", "failed")]
    [DataRow("linked", "ok", "failed")]
    [DataRow("denied", "ok", "incomplete")]
    public async Task ProjectlessDirectoryEvidence(string variation, string local, string verification)
    {
        var ws = new Workspace(ignoreCase: true);
        foreach (var name in new[] { "Orders", "Billing" })
        {
            ws.Catalog.Components[name] = new($"{name}.csproj", [], []);
            ws.Add($"{name}/{name}.csproj", "<Project />");
        }
        ws.Catalog.JointContracts[variation == "spelling" ? "team" : "Team"] = new(["Orders", "Billing"], []);
        if (variation != "missing") ws.Add("Team/contract.md", "");
        if (variation == "suite-link") ws.Links.Add("Orders/tests");
        if (variation == "suite-denied") ws.Denied.Add("Orders/tests");
        if (variation == "linked") ws.Links.Add("Team");
        if (variation == "denied") ws.Denied.Add("Team");

        var query = await ws.Run("Orders/Orders.csproj");
        Assert.AreEqual(local, query.Status);
        Assert.AreEqual("Orders", query.Context?.Owner?.Id);
        Assert.IsNull(query.Context!.Tests);
        var result = await ws.Run(null);
        Assert.AreEqual(verification, result.Status);
        if (verification != "ok")
        {
            var diagnostic = result.Diagnostics.Single();
            Assert.AreEqual(variation.StartsWith("suite-", StringComparison.Ordinal) ? "Orders/tests" : "Team",
                diagnostic.Path);
            Assert.AreEqual(variation switch
            {
                "missing" => "missing-path",
                "suite-denied" or "denied" => "read-failed",
                _ => "prohibited-path",
            }, diagnostic.Code);
        }
    }

    [TestMethod]
    [DataRow("Team", "team", true)]
    [DataRow("Team/Orders.csproj", "Team/orders.csproj", false)]
    public void RegistrationRequiresDiskSpelling(string diskName, string declared, bool directory)
    {
        var location = new Location(new(diskName), directory);
        Assert.IsNull(location.ForRegistration(new(diskName)).Error);
        var registration = location.ForRegistration(new(declared));
        Assert.AreEqual("prohibited-path", registration.Error?.Code);
        Assert.AreEqual(diskName, registration.Error?.Path);
        Assert.IsNull(location.Error);
    }

    [TestMethod]
    [DataRow(false)]
    [DataRow(true)]
    public async Task IncorrectlyCasedBoundaryCannotGiveItsFilesToTheParent(bool group)
    {
        var ws = new Workspace(ignoreCase: true);
        ws.Catalog.Components["Orders"] = new("Orders.csproj", [], []);
        ws.Add("Orders/Orders.csproj", "<Project />");
        ws.Add("Orders/Rules/tests/README.md", "");
        ws.MakeDirectory("Orders/Unrelated");
        ws.Denied.Add("Orders/Unrelated");
        if (group)
        {
            ws.Catalog.Groups["Orders/rules"] = new(new()
            {
                ["Nested"] = new("Nested.csproj", [], []),
            }, []);
            ws.Add("Orders/Rules/Nested/Nested.csproj", "<Project />");
        }
        else
        {
            ws.Catalog.Components["Orders/rules"] = new("Rules.csproj", [], []);
            ws.Add("Orders/Rules/Rules.csproj", "<Project />");
        }

        Assert.AreEqual("failed", (await ws.Run(null)).Status);
        Assert.AreEqual("Orders", (await ws.Run("Orders")).Context?.Owner?.Id);
        foreach (var path in new[] { "Orders/Rules", "Orders/rules/tests/README.md", "ORDERS/RULES/tests" })
        {
            var result = await ws.Run(path);
            Assert.AreEqual("failed", result.Status, path);
            Assert.IsNull(result.Context, path);
            Assert.AreEqual("prohibited-path", result.Diagnostics.Single().Code, path);
            Assert.AreEqual("Orders/Rules", result.Diagnostics.Single().Path, path);
        }

        Assert.AreEqual(1, ws.Scans);
        Assert.DoesNotContain("Orders/Unrelated", ws.Visits);

        ws.Catalog.Groups.Clear();
        // Keep the original case-spelling probe independent of the former member.
        if (group)
        {
            ws.Catalog.Components["Orders/Rules/Nested"] = new("Nested.csproj", [], []);
        }
        ws.Catalog.Components.Remove("Orders/rules");
        ws.Catalog.Components["Orders/Rules"] = new("Rules.csproj", [], []);
        ws.Add("Orders/Rules/Rules.csproj", "<Project />");
        var repaired = await ws.Run("ORDERS/rules/TESTS/readme.md");
        Assert.AreEqual("ok", repaired.Status);
        Assert.AreEqual("Rules", repaired.Context?.Owner?.Id);
        Assert.AreEqual("Orders/Rules/tests/README.md", repaired.Context?.Path);
        Assert.AreEqual("ok", (await ws.Run(null)).Status);
    }

    [TestMethod]
    public async Task MistakenProjectClaimCannotBreakSuiteRoundTrip()
    {
        var ws = new Workspace();
        ws.Catalog.Components["Orders"] = new("Orders.csproj", ["tests"], []);
        ws.Add("Orders/Orders.csproj", "<Project />");
        ws.Add("Orders/tests/README.md", "");
        var owner = (await ws.Run("Orders")).Context!;
        Assert.AreEqual("Orders/tests", owner.Tests);
        Assert.AreEqual(owner.Owner, (await ws.Run(owner.Tests)).Context?.Owner);
        Assert.AreEqual(owner.Owner, (await ws.Run("Orders/tests/README.md")).Context?.Owner);
        Assert.AreEqual("invalid-declaration", (await ws.Run(null)).Diagnostics.Single().Code);
    }

    [TestMethod]
    [DataRow(true)]
    [DataRow(false)]
    public async Task RepositorySuiteRoundTripsWithDiskSpelling(bool ignoreCase)
    {
        var ws = new Workspace(ignoreCase);
        ws.MakeDirectory("repo/Tests");
        if (!ignoreCase) ws.MakeDirectory("repo/tests");
        var expected = ignoreCase ? "repo/Tests" : "repo/tests";
        var empty = await ws.Run(null, layout: true);
        Assert.AreEqual(expected, empty.Scopes!.Single().Tests);
        var query = await ws.Run(expected);
        Assert.AreEqual("ok", query.Status);
        Assert.AreEqual(".", query.Context!.Owner?.Root);
        Assert.AreEqual(expected, query.Context.Tests);

        ws.Add("repo/Tests/README.md", "");
        var view = await ws.Run(null, includeScopes: true);
        Assert.AreEqual(expected, view.Scopes!.Single().Tests);
        var file = await ws.Run("repo/Tests/README.md");
        var placed = await ws.Run(null, layout: true);
        if (ignoreCase)
        {
            Assert.AreEqual("ok", placed.Status);
            Assert.AreEqual(expected, placed.Scopes!.Single().Tests);
            Assert.AreEqual(".", file.Context!.Owner?.Root);
            Assert.AreEqual(expected, file.Context.Tests);
            Assert.Contains("repo/Tests/README.md", file.Context.Guidance);
        }
        else
        {
            Assert.AreEqual("no-owner", file.Diagnostics.Single().Code);
            Assert.AreEqual("invalid-layout", placed.Diagnostics.Single().Code);
        }
    }

    [TestMethod]
    [DataRow(true)]
    [DataRow(false)]
    public async Task TestPlacementUsesTheResolvedSuite(bool ignoreCase)
    {
        var ws = new Workspace(ignoreCase);
        ws.Catalog.Components["Orders"] = new("Orders.csproj", ["Tests/Unit.csproj"], []);
        ws.Add("Orders/Orders.csproj", "<Project />");
        ws.Add("Orders/Tests/Unit.csproj", "<Project Sdk='MSTest.Sdk'/>");
        ws.Add("Orders/Tests/README.md", "");
        if (!ignoreCase)
        {
            ws.MakeDirectory("Orders/tests");
        }

        var expected = ignoreCase ? "Orders/Tests" : "Orders/tests";
        Assert.AreEqual(expected, (await ws.Run("Orders")).Context?.Tests);
        foreach (var query in new string?[] { "Orders/Tests/Unit.csproj", null })
        {
            var result = await ws.Run(query);
            Assert.AreEqual(ignoreCase ? "ok" : "failed", result.Status);
            if (!ignoreCase)
            {
                Assert.AreEqual("misplaced-project", result.Diagnostics.Single().Code);
            }
            else if (query != null)
            {
                Assert.Contains("Orders/Tests/README.md", result.Context!.Guidance);
            }
        }
    }

    [TestMethod]
    [DataRow(false)]
    [DataRow(true)]
    public async Task CompetingOwnersAtOneRootDoNotMoveProjects(bool reverse)
    {
        var ws = new Workspace();
        var groups = new Dictionary<string, Group>
        {
            ["A"] = new(new() { ["B/C"] = new("One.csproj", [], []) }, []),
            ["A/B"] = new(new() { ["C"] = new("Two.csproj", [], []) }, []),
        };
        foreach (var (path, group) in reverse ? groups.Reverse() : groups.AsEnumerable())
        {
            ws.Catalog.Groups[path] = group;
        }
        ws.Add("A/B/C/One.csproj", "<Project />");
        ws.Add("A/B/C/Two.csproj", "<Project />");
        foreach (var query in new string?[] { "A/B/C/One.csproj", "A/B/C/Two.csproj", null })
        {
            var result = await ws.Run(query);
            Assert.AreEqual("failed", result.Status);
            Assert.IsNull(result.Context);
            Assert.IsTrue(result.Diagnostics.Any(d => d.Code == "root-conflict"));
            Assert.IsFalse(result.Diagnostics.Any(d => d.Code == "misplaced-project"));
        }
    }

    [TestMethod]
    public async Task CaseSensitiveSiblingsStayDistinct()
    {
        var ws = new Workspace();
        ws.Catalog.Components["Orders"] = new("Orders.csproj", [], []);
        ws.Catalog.Components["Orders/rules"] = new("Rules.csproj", [], []);
        ws.Add("Orders/Orders.csproj", "<Project />");
        ws.Add("Orders/rules/Rules.csproj", "<Project />");
        ws.Add("Orders/Rules/item", "");
        Assert.AreEqual("Orders", (await ws.Run("Orders/Rules/item")).Context?.Owner?.Id);
        Assert.AreEqual("Rules", (await ws.Run("Orders/rules")).Context?.Owner?.Id);
        Assert.AreEqual("ok", (await ws.Run(null)).Status);
    }

    [TestMethod]
    public async Task TypedOwnersCanShareANameAndProjectPath()
    {
        var ws = Example();
        Assert.AreEqual("ok", (await ws.Run(null)).Status);
        var group = (await ws.Run($"{Group}/{Test}")).Context!;
        var member = (await ws.Run($"{Parent}/{Test}")).Context!;
        Assert.AreEqual(new OwnerInfo("group", Group, null, null), group.Owner);
        Assert.AreEqual(new OwnerInfo("component", Parent, "Checkout", "Checkout.csproj"), member.Owner);
        Assert.AreEqual(new ProjectInfo(Test, false), group.Project);
        Assert.AreEqual(group.Project, member.Project);
        Assert.AreEqual(group.Owner, (await ws.Run("OrdersExtra/item", Group)).Context?.Owner);
        var data = (await ws.Run(Data, Parent)).Context!;
        Assert.AreEqual(member.Owner, data.Owner);
        Assert.AreEqual($"{Parent}/tests", data.Tests);
        Assert.DoesNotContain($"{Parent}/tests/README.md", data.Guidance);

        ws.Catalog.Groups[Group] = ws.Catalog.Groups[Group] with { Projects = [] };
        Assert.AreEqual("unregistered-project", (await ws.Run(null)).Diagnostics.Single().Code);
        Assert.IsNull((await ws.Run($"{Group}/{Test}")).Context);
        Assert.AreEqual(member.Owner, (await ws.Run($"{Parent}/{Test}")).Context?.Owner);
    }

    [TestMethod]
    public async Task NavigationDoesNotRegisterTheRepositoryOrMergeTypedOwners()
    {
        var ws = Example();
        ws.Add("unassigned.txt", "");
        ws.Add("repo/tests/README.md", "");
        var result = await ws.Run(null, includeScopes: true);
        Assert.AreEqual("ok", result.Status);
        Assert.AreEqual(1, ws.Exports);
        Assert.AreEqual(1, ws.Scans);
        var rows = result.Scopes!.ToDictionary(row => row.Owner.Root);
        Assert.AreEqual(4, rows.Count);
        Assert.IsNull(rows["."].ParentRoot);
        Assert.IsEmpty(rows["."].Projects);
        Assert.AreEqual(".", rows[Group].ParentRoot);
        Assert.AreEqual(Parent, rows[Child].ParentRoot);
        Assert.AreEqual("order-rules", rows[Child].Owner.Id);
        Assert.AreEqual(Group, rows[Parent].Owner.Id);
        CollectionAssert.AreEquivalent(new[] { Parent, Child },
            rows.Values.Where(row => row.DirectGroup == Group).Select(row => row.Owner.Root).ToArray());
        Assert.AreEqual(new ProjectInfo(Test, false), rows[Group].Projects.Single());
        Assert.AreEqual(2, rows[Parent].Projects.Length);
        Assert.AreEqual(new ProjectInfo("pyproject.toml", true), rows[Child].Projects.Single());

        var unassigned = await ws.Run("unassigned.txt");
        Assert.AreEqual("no-owner", unassigned.Diagnostics.Single().Code);
        Assert.IsNull(unassigned.Context);
        Assert.AreEqual(1, ws.Scans);
    }

    [TestMethod]
    public async Task ParticipantsDoNotBecomeMembers()
    {
        var ws = Example();
        foreach (var name in new[] { "Paid", "Audit" })
        {
            ws.Catalog.JointContracts[name] = new(["Checkout", "order-rules"], [Test]);
            ws.Add($"{name}/{Test}", "<Project Sdk='MSTest.Sdk'/>");
            ws.Add($"{name}/tests/README.md", "");
            ws.Add($"{name}/AGENTS.md", "");
        }

        Assert.AreEqual("ok", (await ws.Run(null)).Status);
        var own = (await ws.Run($"Paid/{Test}")).Context!;
        Assert.AreEqual("joint-contract", own.Owner?.Kind);
        Assert.AreEqual("Paid", own.Owner?.Root);
        CollectionAssert.AreEqual(new[] { "Checkout", "order-rules" }, own.Owner!.Participants);
        Assert.IsNull(own.Owner.PrimaryProject);
        Assert.AreEqual(new ProjectInfo(Test, false), own.Project);
        Assert.AreEqual("Paid/tests", own.Tests);
        CollectionAssert.AreEqual(new[] { "AGENTS.md", "Paid/AGENTS.md", "Paid/tests/README.md" }, own.Guidance);
        Assert.AreEqual("Audit", (await ws.Run($"Audit/{Test}")).Context?.Owner?.Root);
        var member = (await ws.Run(Child)).Context!;
        Assert.AreEqual(Child, member.Owner?.Root);
        Assert.IsNull(member.Owner?.Participants);
        Assert.DoesNotContain("Paid/AGENTS.md", member.Guidance);

        ws.Catalog.Components["Another"] = new("Checkout.csproj", [], []);
        ws.Add("Another/Checkout.csproj", "<Project />");
        var result = await ws.Run("Paid");
        Assert.IsNull(result.Context);
        Assert.IsTrue(result.Diagnostics.Any(d => d.Code == "invalid-participant"));
        Assert.IsTrue((await ws.Run(null)).Diagnostics.Any(d => d.Code == "identity-conflict"));
    }

    [TestMethod]
    [DataRow("Paid/nested", "component")]
    [DataRow("PAID/Tests/nested", "component")]
    [DataRow("Paid/nested", "group")]
    [DataRow("Paid/nested", "joint-contract")]
    public async Task JointContractCannotAcquireChildren(string path, string kind)
    {
        var ws = Example();
        ws.Catalog.JointContracts["Paid"] = new(["Checkout", "order-rules"], []);
        ws.Add("Paid/terms", "");
        if (kind == "component")
        {
            ws.Catalog.Components[path] = new("C.csproj", [], []);
            ws.Add($"{path}/C.csproj", "<Project />");
        }
        else if (kind == "group")
        {
            ws.Catalog.Groups[path] = new(new() { ["C"] = new("C.csproj", [], []) }, []);
            ws.Add($"{path}/C/C.csproj", "<Project />");
        }
        else
        {
            ws.Catalog.JointContracts[path] = new(["Checkout", "order-rules"], []);
            ws.MakeDirectory(path);
        }

        foreach (var query in new string?[] { null, "Paid/terms", path })
        {
            var result = await ws.Run(query);
            Assert.AreEqual("failed", result.Status);
            Assert.IsNull(result.Context);
            Assert.IsTrue(result.Diagnostics.Any(d => d.Code == "root-conflict"));
        }
        Assert.AreEqual("ok", (await ws.Run(Parent)).Status);
    }

    [TestMethod]
    public async Task GuidanceFollowsTheResolvedRoute()
    {
        var ws = Example();
        var query = await ws.Run("Orders/Rules/docs/../tests/case", Group);
        Assert.AreEqual("ok", query.Status);
        Assert.AreEqual("order-rules", query.Context?.Owner?.Id);
        CollectionAssert.AreEqual(new[] { "AGENTS.md", $"{Group}/AGENTS.md", $"{Parent}/AGENTS.md",
            $"{Child}/AGENTS.md", $"{Child}/tests/AGENTS.md", $"{Child}/tests/README.md" }, query.Context!.Guidance);
        CollectionAssert.AreEqual(query.Serialize(), (await ws.Run("./tests/case", Child)).Serialize());

        ws.Denied.Add($"{Child}/AGENTS.md");
        ws.Links.Add($"{Child}/tests/README.md");
        var partial = await ws.Run("tests", Child);
        Assert.AreEqual("incomplete", partial.Status);
        Assert.AreEqual(query.Context.Owner, partial.Context?.Owner);
        Assert.AreEqual(2, partial.Diagnostics.Length);
        Assert.IsTrue(partial.Diagnostics.All(d => d.Code == "guidance-unavailable"));
        Assert.AreEqual("ok", (await ws.Run(null)).Status);
        Assert.AreEqual("ok", (await ws.Run(Parent)).Status);
    }

    [TestMethod]
    [DataRow("missing", "missing-path")]
    [DataRow("link", "prohibited-path")]
    [DataRow("unreadable", "read-failed")]
    public async Task CannotCancelBlockedSegment(string mode, string code)
    {
        var ws = Example();
        ws.Links.Add($"{Parent}/link");
        ws.Denied.Add($"{Parent}/unreadable");
        var result = await ws.Run($"{mode}/../{Data}", Parent);
        Assert.IsNull(result.Context);
        Assert.AreEqual(code, result.Diagnostics.Single().Code);
        Assert.AreEqual($"{Parent}/{mode}", result.Diagnostics.Single().Path);
        Assert.DoesNotContain($"{Parent}/{Data}", ws.Visits);
        Assert.AreEqual("ok", (await ws.Run(null)).Status);
    }

    [TestMethod]
    public async Task InvalidNestedOwnerNeverFallsBackToTheParent()
    {
        var ws = Example();
        var group = ws.Catalog.Groups[Group];
        ws.Catalog.Components[Child] = group.Components["Orders/Rules"];
        group.Components.Remove("Orders/Rules");
        Assert.AreEqual("invalid-membership", (await ws.Run(null)).Diagnostics.Single().Code);
        Assert.IsNull((await ws.Run("tests/case", Child)).Context);
        Assert.AreEqual("ok", (await ws.Run(Parent)).Status);
    }

    [TestMethod]
    [DataRow("orders", "unique", "root-conflict")]
    [DataRow("Sibling", "ORDER.RULES", "identity-conflict")]
    public async Task CollisionsAffectBothClaims(string path, string id, string code)
    {
        var ws = Example();
        ws.Catalog.Groups[Group].Components[path] = new("pyproject.toml", [], []);
        ws.Add($"{Group}/{path}/pyproject.toml", $"[project]\nname='{id}'");
        var result = await ws.Run(null);
        Assert.AreEqual(2, result.Diagnostics.Count(d => d.Code == code));
        Assert.IsNull((await ws.Run(path, Group)).Context);
        Assert.IsNull((await ws.Run(code == "root-conflict" ? Parent : Child)).Context);
        Assert.AreEqual("ok", (await ws.Run(Group)).Status);
    }

    [TestMethod]
    public async Task ParentCannotClaimTheChildsProject()
    {
        var ws = Example();
        var members = ws.Catalog.Groups[Group].Components;
        members["Orders"] = members["Orders"] with { AdditionalProjects = [Test, "Rules/pyproject.toml"] };
        var verification = await ws.Run(null);
        Assert.IsTrue(verification.Diagnostics.Any(d => d.Code == "misplaced-project"));
        Assert.IsTrue(verification.Diagnostics.Any(d => d.Code == "registration-conflict"));
        Assert.IsNull((await ws.Run("pyproject.toml", Child)).Context);
        Assert.AreEqual("ok", (await ws.Run(Parent)).Status);
    }

    [TestMethod]
    [DataRow("tests/Nested")]
    [DataRow("Tests/Unit/Nested")]
    public async Task ChildUnderTestsDoesNotEraseTheSuiteGuidance(string path)
    {
        var ws = Example();
        ws.Catalog.Groups[Group].Components["Orders/" + path] = new("Nested.csproj", [], []);
        ws.Add($"{Parent}/{path}/Nested.csproj", "<Project />");
        Assert.AreEqual("root-conflict", (await ws.Run(null)).Diagnostics.Single().Code);
        Assert.IsNull((await ws.Run(path, Parent)).Context);
        var parent = await ws.Run("tests", Parent);
        Assert.AreEqual("incomplete", parent.Status);
        Assert.IsNull(parent.Context?.Tests);
        Assert.AreEqual(Parent, parent.Context?.Owner?.Root);
        Assert.Contains($"{Parent}/tests/README.md", parent.Context!.Guidance);
    }
}
