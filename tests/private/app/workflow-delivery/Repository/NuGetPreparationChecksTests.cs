using WorkflowDelivery.CI;
using WorkflowDelivery.Ecosystems;
using WorkflowDelivery.Repository;
using WorkflowDelivery.Tests.CI;

namespace WorkflowDelivery.Tests.Repository;

[TestClass]
public sealed class NuGetPreparationChecksTests
{
    [TestMethod]
    [DataRow("src/public/lib/CircularList/README.md", "circular-list")]
    [DataRow("src/public/lib/Memoization.Generators/MemoizationGenerator.cs", "memoization")]
    [DataRow("tests/private/app/workflow-delivery/fixtures/products/" +
        "hcoona-release-smoke-github-packages/Smoke.cs", "hcoona-release-smoke-github-packages")]
    [DataRow("src/private/lib/Dependency/Leaf.cs", "circular-list")]
    [DataRow(".github/workflows/ci.yml", "*")]
    [DataRow("docs/guide.md", "")]
    public void PlanSchedulesOnlyAffectedRegisteredRows(string path, string expected)
    {
        const string dependency = "src/private/lib/Dependency/Leaf.csproj";
        NuGetReleaseUnit[] catalog = [.. ReleaseUnitCatalog.NuGetUnits];
        var projects = new List<ProjectFacts>
        {
            Scenario.Project(ControlTestInputs.Project, directory: "tests/control"),
            Scenario.Project(dependency, directory: "src/private/lib/Dependency"),
        };
        var units = new List<VerificationUnit>();
        var bindings = new List<SharedInput>();
        foreach (NuGetReleaseUnit unit in catalog)
        {
            bool native = !unit.SmokeFixture;
            if (native)
                projects.Add(Scenario.Project(unit.ProjectPath,
                    directory: ReleaseUnitCatalog.ParentDirectory(unit.ProjectPath),
                    dependencies: unit.Id == "circular-list" ? [dependency] : []));
            RegisteredVerification check = NuGetPreparationChecks.Register(unit, [path], native);
            var spec = new CheckSpec(check.Key, new() { ["dotnet"] = "11.0.100" }, check.Runner,
                check.Required, check.Prerequisites, Verification: check.Operation);
            units.Add(new("preparation", spec, check.NativeProjects));
            if (check.Operation.Inputs.Any(input => input == path ||
                    path.StartsWith(input + "/", StringComparison.Ordinal)))
                bindings.Add(new(path, [], [check.Key]));
        }
        RepositoryFacts facts = Scenario.Facts("candidate", [.. projects]) with
        {
            Verification = [.. units],
            SharedInputs = [.. bindings],
        };
        CiPlan plan = CiPlanner.Plan(new(facts with { Revision = "base" }, facts, [path], false));
        PlannedCheck[] selected = [.. plan.Checks.Where(check =>
            check.Work.Verification?.Kind == VerificationKind.NativeTestSubset)];
        string[] ids = expected switch
        {
            "*" => [.. catalog.Select(unit => unit.Id)],
            "" => [],
            _ => [expected],
        };
        CollectionAssert.AreEquivalent(ids, selected.Select(row => row.Work.Key.Variant).ToArray());
        foreach (PlannedCheck row in selected)
        {
            NuGetReleaseUnit unit = catalog.Single(unit => unit.Id == row.Work.Key.Variant);
            NativeTestSubset subset = row.Work.Verification!.NativeTest!;
            Assert.AreEqual($"TestCategory=NuGetNativePreparation&TestCategory=NuGetUnit:{unit.Id}",
                subset.Filter);
            int expectedCount = unit.SmokeFixture ? 2 : 1;
            int executedRowsRequired = subset.ExpectedTests;
            Assert.AreEqual(expectedCount, executedRowsRequired);
            Assert.AreEqual(unit.SmokeFixture ? unit.ProjectPath : null, subset.RestoreProject);
            Assert.AreEqual("windows-latest", row.Work.Runner);
        }
    }
}
