using WorkflowDelivery.CI;
using WorkflowDelivery.CI.Callers;

namespace WorkflowDelivery.Tests.CI;

[TestClass]
public sealed class AdoptedJoinConformanceTests
{
    private const string Core = "grp-core";
    private const string External = "grp-ext";
    private static readonly CheckKey Replay = new("app", "replay", "linux");

    [TestMethod]
    [TestCategory("DeliveryTlcConformance")]
    public void AdoptedJoinMatchesAllCandidateOracleObservations()
    {
        CiPlan required = CiPlanner.Plan(AdoptedSelectionTests.Request("adopted",
            "models/Common.tla"));
        CiPlan advisory = CiPlanner.Plan(AdoptedSelectionTests.Request("advisory-replay",
            "drivers/capture/Program.cs"));
        string[][] rows = DeliveryModelOracle.Rows("CiAdoptedJoinOracle").ToArray();
        Assert.HasCount(36, rows);
        foreach (string[] row in rows)
        {
            if (row is not [var name, var verdict] ||
                name.Split(':') is not [var fixture, var fault])
                throw new AssertFailedException("Incomplete adopted join observation.");
            CiPlan original = fixture switch
            {
                "required" => required,
                "advisory" => advisory,
                _ => throw new AssertFailedException("Unknown adopted join fixture: " + fixture),
            };
            // TLC represents the baseline native producer as an empty core group when only
            // advisory adopted work is selected. Ordinary CI checks that group independently.
            string[] groups = [.. VerificationCiCaller.Groups(original).Select(group => group.Key)
                .Append(Core).Distinct(StringComparer.Ordinal)];
            Dictionary<CheckKey, string> partition = original.VerificationPartitions();
            CiGroupReceipt Receipt(string group) => new(group, original.Candidate,
                original.Checks.Where(check => partition[check.Work.Key] == group)
                    .Select(check => new CheckResult(original.Candidate, check.Work.Key,
                        CheckStatus.Passed)).ToArray(), original);

            CiGroupReceipt first = Receipt(Core);
            CiGroupReceipt second = Receipt(External);
            CheckResult focus = second.Results.Single(result => result.Key == Replay);
            CheckResult[] rest = second.Results.Where(result => result.Key != Replay).ToArray();
            var received = new List<KeyValuePair<string, CiGroupReceipt>>();
            switch (fault)
            {
                case "passed":
                case "missing-group":
                    break;
                case "foreign-group-plan":
                    CiPlan foreign = original with { Comparison = "foreign" };
                    second = second with { OriginalPlan = foreign };
                    break;
                case "foreign-contract":
                    CiPlan differentTool = Alter(original, tool: true);
                    AssertVerdict(first, second with { OriginalPlan = differentTool });
                    second = second with { OriginalPlan = Alter(original, tool: false) };
                    break;
                case "other-tree":
                case "other-basis":
                case "other-plan":
                    // The wire contract relates individual results to the candidate and binds
                    // the basis and whole plan once per producer. These model rows make the
                    // individual receipt foreign while leaving its producer binding intact.
                    second = second with
                    { Results = [.. rest, focus with { Candidate = "foreign" }] };
                    break;
                case "duplicate":
                case "conflicting":
                    second = second with
                    {
                        Results = [.. second.Results, fault == "duplicate" ? focus :
                            focus with { Status = CheckStatus.Failed }],
                    };
                    break;
                case "misplaced-group":
                    first = first with { Results = [.. first.Results, focus] };
                    goto case "missing";
                case "missing":
                    second = second with { Results = rest };
                    break;
                case "duplicate-group":
                    received.Add(KeyValuePair.Create(Core, first));
                    break;
                case "extra-group":
                    received.Add(KeyValuePair.Create("rogue", Receipt("rogue")));
                    break;
                default:
                    CheckStatus status = fault switch
                    {
                        "failed" => CheckStatus.Failed,
                        "skipped" => CheckStatus.Skipped,
                        "cancelled" => CheckStatus.Cancelled,
                        "timed-out" => CheckStatus.TimedOut,
                        "unknown" => (CheckStatus)(-1),
                        _ => throw new AssertFailedException("Unknown adopted result: " + fault),
                    };
                    second = second with { Results = [.. rest, focus with { Status = status }] };
                    break;
            }
            AssertVerdict(first, second);

            void AssertVerdict(CiGroupReceipt core, CiGroupReceipt external)
            {
                KeyValuePair<string, CiGroupReceipt>[] sets = fault == "missing-group"
                    ? [.. received, KeyValuePair.Create(Core, core)]
                    : [.. received, KeyValuePair.Create(Core, core),
                        KeyValuePair.Create(External, external)];
                CiOutcome? outcome = null;
                try
                {
                    outcome = ResultCollector.Join(original, groups,
                        check => partition[check.Work.Key], sets, "Verification producer",
                        requireCompleteSets: true).Outcome;
                }
                catch (InvalidDataException) { }
                Assert.AreEqual(verdict, outcome?.Satisfied == true ? "pass" : "reject", name);
                if (fixture == "advisory" && fault is "passed" or "failed" or "skipped")
                    Assert.AreEqual(fault, outcome!.Checks.Single(check => check.Key == Replay)
                        .Status);
            }
        }
    }

    private static CiPlan Alter(CiPlan original, bool tool) => original with
    {
        Checks = original.Checks.Select(check => check.Work.Key != Replay ? check : check with
        {
            Work = tool ? check.Work with
            {
                Dimensions = new(check.Work.Dimensions, StringComparer.Ordinal)
                { ["tlaplus"] = "1.8.0" },
            } : check.Work with
            {
                Verification = check.Work.Verification! with
                {
                    Driver = check.Work.Verification.Driver! with { EntryPoint = "other.cs" },
                },
            },
        }).ToArray(),
    };
}
