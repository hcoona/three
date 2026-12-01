using System.Text.Json;
using WorkflowDelivery.CI;
using WorkflowDelivery.CI.Callers;
using WorkflowDelivery.Repository;

namespace WorkflowDelivery.Tests.CI;

[TestClass]
public sealed class AdoptedSelectionTests
{
    private const string App = "app";
    private const string Preset = "dotnet/formal-v1";
    private const string Source = "product/Source.cs";
    private const string BuildInput = "build/Directory.Build.props";
    private const string Declaration = "product/workflow-delivery.quality.yml";
    private const string SharedModule = "models/Common.tla";
    private const string FormerModule = "models/Previous.tla";
    private const string Launcher = "eng/scripts/tla.py";
    private const string OracleTest = "tests/oracle/OracleTests.cs";
    private const string Driver = "drivers/capture/Program.cs";
    private const string Unrelated = "docs/guide.md";

    private static readonly CheckKey Model = new(App, "model", "linux");
    private static readonly CheckKey Oracle = new(App, "oracle", "linux");
    private static readonly CheckKey Replay = new(App, "replay", "linux");

    [TestMethod]
    [TestCategory("DeliveryTlcConformance")]
    public void AdoptedSelectionAgreesWithComponentPlan()
    {
        foreach (string[] row in DeliveryModelOracle.Rows("CiAdoptedSelectionOracle"))
        {
            if (row is not [var name, var scope, var owners, var required, var advisory] ||
                name.Split(':') is not [var mode, var adoption, var input])
                throw new AssertFailedException("Incomplete adopted selection observation.");

            string path = input switch
            {
                "config" => "models/model.cfg",
                "module" => SharedModule,
                "former-module" => FormerModule,
                "checker" => Launcher,
                "source" => Source,
                "build-props" => BuildInput,
                "oracle-test" => OracleTest,
                "driver" => Driver,
                "preset" => Declaration,
                "inert" => Unrelated,
                "unknown" => "unclaimed/path",
                _ => throw new AssertFailedException($"Unexpected model input: {input}"),
            };
            PlanRequest request = Request(adoption, path) with { Full = mode == "full" };
            CiPlan? plan = null;
            try { plan = CiPlanner.Plan(request); }
            catch (InvalidDataException) when (scope == "unresolved") { }

            Assert.AreEqual(scope, plan is null ? "unresolved" : plan.Full ? "full" : "selective",
                name);
            PlannedCheck[] work = plan?.Checks ?? [];
            AssertObservation(owners, work.Select(item => item.Work.Key.Target)
                .Distinct(StringComparer.Ordinal), name);
            AssertObservation(required, Keys(work.Where(item => item.Work.Required)), name);
            AssertObservation(advisory, Keys(work.Where(item => !item.Work.Required)), name);
        }
    }

    [TestMethod]
    public void DriverChangeKeepsTheAdvisoryReplayProducer()
    {
        CiPlan plan = CiPlanner.Plan(Request("advisory-replay", Driver));

        PlannedCheck replay = Assert.ContainsSingle(plan.Checks);
        Assert.AreEqual(Replay, replay.Work.Key);
        Assert.IsFalse(replay.Work.Required);
        Assert.AreEqual("grp-ext", replay.Work.Verification!.Producer);
        Assert.AreEqual(Preset, Assert.ContainsSingle(replay.QualityPresets));
        Assert.AreEqual(CheckOrigin.Preset, Assert.ContainsSingle(replay.Origins));
        Assert.AreEqual("comparison", plan.Comparison);
        Assert.AreEqual("tested-candidate", plan.Candidate);
        Assert.AreEqual("projects", plan.Scope);
        CollectionAssert.AreEquivalent(new[] {
            new SelectionReason(Driver, plan.Comparison, App),
            new SelectionReason(Driver, plan.Candidate, App),
        }, replay.Reasons);
    }

    [TestMethod]
    public void RenamedModuleSelectsSurvivingKeysWithBothRevisionReasons()
    {
        var request = Request("adopted", FormerModule, SharedModule);
        CiPlan plan = CiPlanner.Plan(request);

        CollectionAssert.AreEquivalent(new[] { Model, Oracle, Replay },
            plan.Checks.Select(item => item.Work.Key).ToArray());
        foreach (PlannedCheck item in plan.Checks)
            CollectionAssert.AreEquivalent(new[] {
                new SelectionReason(FormerModule, plan.Comparison, App),
                new SelectionReason(SharedModule, plan.Candidate, App),
            }, item.Reasons);
    }

    [TestMethod]
    public void RemovingAdoptionRetiresExecutionOfFormerKeys()
    {
        var request = Request("adopted", FormerModule, Declaration);
        CiPlan plan = CiPlanner.Plan(request with { Candidate = Facts("none", false) });

        PlannedCheck native = Assert.ContainsSingle(plan.Checks);
        Assert.AreEqual(new CheckKey(App, "native", "linux"), native.Work.Key);
        Assert.IsNull(native.Work.Verification);
    }

    [TestMethod]
    public void OriginalPlanDistinguishesTheNamedTlcViolationFromOtherOutcomes()
    {
        PlanRequest request = Request("adopted", "models/model.cfg");
        CiPlan Plan(TlcViolation? expected)
        {
            VerificationUnit[] units = request.Candidate.Verification!.Select(unit =>
                unit.Work.Key == Model ? unit with
                {
                    Work = unit.Work with
                    {
                        Verification = unit.Work.Verification! with { ExpectedViolation = expected }
                    }
                } : unit).ToArray();
            RepositoryFacts candidate = request.Candidate with { Verification = units };
            return CiPlanner.Plan(request with { Candidate = candidate });
        }
        CiPlan negative = Plan(new("invariant", "NoLostReplay"));
        CiPlan transferred = JsonSerializer.Deserialize(JsonSerializer.Serialize(negative,
            TransferJson.Default.CiPlan), TransferJson.Default.CiPlan)!;

        CheckSpec transferredModel = Assert.ContainsSingle(transferred.Checks).Work;
        TlcViolation? observed = transferredModel.Verification!.ExpectedViolation;
        Assert.AreEqual(new TlcViolation("invariant", "NoLostReplay"), observed);
        Assert.IsTrue(negative.SamePlan(transferred));
        Assert.IsFalse(negative.SamePlan(Plan(null)));
        Assert.IsFalse(negative.SamePlan(Plan(new("invariant", "OtherInvariant"))));
        Assert.IsFalse(negative.SamePlan(Plan(new("temporal", "NoLostReplay"))));
    }

    [TestMethod]
    public void ReplayKeepsItsPrerequisitesNativeExecutorAndSelectionReason()
    {
        PlanRequest request = Request("adopted", Driver);
        CheckKey native = new(App, "native", "linux");
        ProjectFacts[] projects = request.Candidate.Projects.Select(project => project with
        {
            Checks = project.Checks.Select(check => check with
            { Dimensions = new() { [DotNetTools.Dimension] = "{}" } }).ToArray(),
        }).ToArray();
        VerificationUnit[] units = request.Candidate.Verification!.Select(unit =>
            unit.Work.Key == Replay ? unit with
            { Work = unit.Work with { Prerequisites = [native] } } : unit).ToArray();
        RepositoryFacts candidate = request.Candidate with
        {
            Projects = projects,
            Verification =
            units
        };

        CiPlan plan = CiPlanner.Plan(request with { Candidate = candidate });

        PlannedCheck prerequisite = Assert.ContainsSingle(VerificationCiCaller.NativePlan(plan)
            .Checks);
        Assert.AreEqual(native, prerequisite.Work.Key);
        Assert.AreEqual(CheckOrigin.NativeRetained, Assert.ContainsSingle(prerequisite.Origins));
        Assert.IsEmpty(prerequisite.QualityPresets);
        Assert.IsTrue(prerequisite.Work.Required);
        Assert.AreEqual("linux-none", DotNetTools.Group(prerequisite));
        Assert.AreEqual(plan.VerificationPartitions()[Replay],
            plan.VerificationPartitions()[native]);
        CollectionAssert.AreEquivalent(new[] {
            new SelectionReason(Driver, plan.Comparison, App),
            new SelectionReason(Driver, plan.Candidate, App),
        }, prerequisite.Reasons);
    }

    [TestMethod]
    [DataRow("foreign-producer", "crosses verification partitions")]
    [DataRow("different-runner", "crosses verification partitions")]
    [DataRow("shared-prerequisite", "two verification producers")]
    public void IncompatiblePrerequisitePartitionsFailPlanning(string fault, string diagnostic)
    {
        PlanRequest request = Request("adopted", Driver);
        CheckKey native = new(App, "native", "linux");
        VerificationUnit[] units = request.Candidate.Verification!.Select(unit =>
        {
            CheckSpec work = unit.Work;
            if (work.Key == Replay)
                work = fault switch
                {
                    "foreign-producer" => work with { Prerequisites = [Model] },
                    "different-runner" => work with
                    {
                        Prerequisites = [native],
                        Runner = "windows-latest",
                        Verification = work.Verification! with
                        { Producer = "windows-replay" }
                    },
                    _ => work with { Prerequisites = [native] },
                };
            if (fault == "shared-prerequisite" && work.Key == Model)
                work = work with { Prerequisites = [native] };
            return unit with { Work = work };
        }).ToArray();

        RepositoryFacts candidate = request.Candidate with { Verification = units };
        InvalidDataException rejected = Assert.ThrowsExactly<InvalidDataException>(() =>
            CiPlanner.Plan(request with { Candidate = candidate }));

        Assert.Contains(diagnostic, rejected.Message);
    }

    private static void AssertObservation(string expected, IEnumerable<string> actual, string name)
    {
        string observed = string.Join(';', actual.Order(StringComparer.Ordinal));
        Assert.AreEqual(expected.TrimEnd(';'), observed, name);
    }

    private static IEnumerable<string> Keys(IEnumerable<PlannedCheck> work) =>
        work.Select(item => item.Work.Key).Select(key => $"{key.Target}/{key.Check}/{key.Variant}");

    internal static PlanRequest Request(string adoption, params string[] paths) =>
        new(Facts(adoption, true), Facts(adoption, false), paths, false);

    private static RepositoryFacts Facts(string adoption, bool basis)
    {
        string reference = basis ? FormerModule : SharedModule;
        VerificationUnit[] units = adoption == "none" ? [] :
        [
            Unit(Model, VerificationKind.ModelCheck, reference, null),
            Unit(Oracle, VerificationKind.OracleConformance, reference, OracleTest),
            Unit(Replay, VerificationKind.BoundaryTraceReplay, reference, Driver,
                required: adoption != "advisory-replay"),
        ];
        // Only the candidate consumes the dependency whose inherited input the basis supplies.
        CheckSpec native = Scenario.Check(App, "native", "linux");
        ProjectFacts app = new(App, "product", basis ? [] : ["dependency"], [], null, null,
            [native], [Source], CheckOrigin.NativeRetained);
        // The product's native test also covers the library, giving both one native check key.
        ProjectFacts dependency = new("dependency", "library", [], [], null, null, [native], [],
            CheckOrigin.NativeRetained);
        var inputs = new List<SharedInput> { new(Declaration, [App]) };
        if (basis) inputs.Add(new(BuildInput, ["dependency"]));
        var inert = new List<string> { Unrelated };
        if (adoption == "none")
            inert.AddRange([reference, "models/model.cfg", Launcher, OracleTest, Driver]);
        else
        {
            inputs.Add(new(reference, [], [Model, Oracle, Replay]));
            inputs.Add(new(Launcher, [], [Model, Oracle, Replay]));
            inputs.Add(new("models/model.cfg", [], [Model]));
            inputs.Add(new(OracleTest, [], [Oracle]));
            inputs.Add(new(Driver, [], [Replay]));
            inputs.Add(new(Declaration, [], [Model, Oracle, Replay]));
        }
        return new(basis ? "comparison" : "tested-candidate", "projects", [app, dependency],
            inputs.ToArray(), inert.ToArray(),
            adoption == "invalid" ? ["unresolved adoption"] : [], units);
    }

    private static VerificationUnit Unit(CheckKey key, VerificationKind kind, string reference,
        string? entry, bool required = true)
    {
        var tools = new Dictionary<string, string> { ["java"] = "25", ["tlaplus"] = "1.7.4" };
        VerificationDriver? driver = null;
        if (entry is not null)
        {
            tools.Add("dotnet", "11.0.100");
            driver = new("dotnet", entry, "MatchingCases", 1);
        }
        var operation = new VerificationOperation(kind, entry is null ? "grp-core" : "grp-ext",
            $"models/{key.Check}.tla", $"models/{key.Check}.cfg", [reference],
            ["positive"], ["report.json"], driver);
        return new(Preset, new(key, tools, "ubuntu-latest", required, [], Verification: operation),
            entry is null ? [] : [App]);
    }
}
