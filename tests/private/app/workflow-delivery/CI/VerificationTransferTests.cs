using System.Globalization;
using WorkflowDelivery.CI;
using WorkflowDelivery.CI.Callers;
using WorkflowDelivery.Platform;
using WorkflowDelivery.Repository;

namespace WorkflowDelivery.Tests.CI;

[TestClass]
public sealed class VerificationTransferTests(TestContext context)
{
    private static readonly string[] Z3Owners = ["src/sample/ProofLeft", "src/sample/ProofRight"];
    private static readonly string[] RequiredChecks = ["model", "oracle", "replay"];

    [TestMethod]
    public async Task Z3JoinRequiresOneReceiptWithEveryPlannedSuite()
    {
        using var files = new CiCallerState();
        string basis = CiCallerState.Foreign;
        string candidate = CiCallerState.Candidate;
        const string prefix = "31-2";
        const string producer = "z3-proofs-linux";
        var tools = new Dictionary<string, string>(StringComparer.Ordinal)
        {
            ["python"] = "3.14.10",
            ["uv"] = "0.13.10",
            ["z3-solver"] = "5.4.1.0",
        };
        PlannedCheck[] suites = Z3Owners
            .Select(owner =>
            {
                var key = new CheckKey("z3:" + owner, "z3-proof", "linux");
                var operation = new VerificationOperation(VerificationKind.Z3Proof, producer,
                    owner + "/proofs/z3/suite.py", null, [], ["proof-case"],
                    ["verification-cases.json"]);
                return new PlannedCheck(new CheckSpec(key, tools, "ubuntu-latest", true, [],
                    Verification: operation), ["fixture"], [], [CheckOrigin.Preset]);
            }).ToArray();
        var original = new CiPlan(basis, candidate, PythonFactsAssembler.Scope, suites);
        string native = files.Put("native.json", original, TransferJson.Default.CiPlan);
        string parts = files.At("parts");
        string transfer = files.At("transfer");
        string receipts = files.Make("receipts");
        const string receipt = "receipts/verification-receipt-31-2-0.json";

        await RunAsync(files, 0, "export", "python", native, files.At("native-results.json"),
            parts);
        await RunAsync(files, 0, "plan", parts, transfer, basis, candidate, "false", "python");
        CiPlan planned = files.Read("transfer/verification-plan.json",
            TransferJson.Default.VerificationPlan).Original;
        Assert.IsTrue(original.SamePlan(planned with { Scope = original.Scope }));
        VerificationGroup group = Assert.ContainsSingle(VerificationCiCaller.Groups(planned));
        Assert.AreEqual(producer, group.Key);
        Assert.AreEqual("ubuntu-latest", group.Runner);
        CollectionAssert.AreEquivalent(tools.ToArray(), group.Tools.ToArray());
        Assert.AreEqual("python uv", group.Install);

        await RunAsync(files, 1, "join", transfer, receipts, files.At("missing"), basis,
            candidate, prefix);
        CiOutcome missing = files.Read("missing/outcome.json", TransferJson.Default.CiOutcome);
        Assert.IsFalse(missing.Satisfied);
        Assert.AreEqual("Verification producer reported no result set: " + producer,
            Assert.ContainsSingle(missing.Errors));
        CollectionAssert.AreEquivalent(suites.Select(suite =>
            new CheckOutcome(suite.Work.Key, true, "missing")).ToArray(), missing.Checks);

        CheckResult[] passed = suites.Select(suite => new CheckResult(candidate, suite.Work.Key,
            CheckStatus.Passed)).ToArray();
        WriteReceipt([passed[0]]);
        NativeCommandResult incomplete = await RunAsync(files, 2, "join", transfer, receipts,
            files.At("incomplete"), basis, candidate, prefix);
        Assert.Contains("omitted required checks: " + producer, incomplete.Stderr);

        WriteReceipt(passed);
        await RunAsync(files, 0, "join", transfer, receipts, files.At("complete"), basis,
            candidate, prefix);
        CiOutcome complete = files.Read("complete/outcome.json", TransferJson.Default.CiOutcome);
        Assert.IsTrue(complete.Satisfied);
        Assert.IsEmpty(complete.Errors);
        CollectionAssert.AreEquivalent(suites.Select(suite =>
            new CheckOutcome(suite.Work.Key, true, "passed")).ToArray(), complete.Checks);

        WriteReceipt([passed[0] with { Status = CheckStatus.Failed }, passed[1]]);
        await RunAsync(files, 1, "join", transfer, receipts, files.At("failure"), basis,
            candidate, prefix);
        CiOutcome failed = files.Read("failure/outcome.json", TransferJson.Default.CiOutcome);
        Assert.IsFalse(failed.Satisfied);
        CollectionAssert.AreEquivalent(new[]
        {
            new CheckOutcome(passed[0].Key, true, "failed"),
            new CheckOutcome(passed[1].Key, true, "passed"),
        }, failed.Checks);

        PlannedCheck first = planned.Checks[0];
        var wrongTools = new Dictionary<string, string>(first.Work.Dimensions,
            StringComparer.Ordinal)
        { ["z3-solver"] = "5.4.2.0" };
        PlannedCheck changed = first with { Work = first.Work with { Dimensions = wrongTools } };
        WriteReceipt(passed, planned with { Checks = [changed, .. planned.Checks[1..]] });
        NativeCommandResult different = await RunAsync(files, 2, "join", transfer, receipts,
            files.At("different"), basis, candidate, prefix);
        Assert.Contains("different original plan: " + producer, different.Stderr);

        void WriteReceipt(CheckResult[] checks, CiPlan? binding = null) => files.Put(receipt,
            new CiGroupReceipt(producer, candidate, checks, binding ?? planned),
            TransferJson.Default.CiGroupReceipt);
    }

    [TestMethod]
    public async Task ExportPlanAndJoinKeepTheMandatoryReplayAndItsExecutionContract()
    {
        using var files = new CiCallerState();
        PlanRequest request = AdoptedSelectionTests.Request("adopted", "models/Common.tla");
        CiPlan original = CiPlanner.Plan(request with
        {
            Basis = request.Basis with
            { Revision = CiCallerState.Foreign, Scope = DotNetCiCaller.Scope },
            Candidate = request.Candidate with
            { Revision = CiCallerState.Candidate, Scope = DotNetCiCaller.Scope },
        });
        string nativePlan = files.Put("native.json", original, TransferJson.Default.CiPlan);
        string parts = files.At("parts");
        string transfer = files.At("transfer");
        string receipts = files.Make("receipts");
        string basis = original.Comparison;
        string candidate = original.Candidate;
        const string prefix = "31-2";

        await RunAsync(files, 0, "export", "dotnet", nativePlan, files.At("native-results.json"),
            parts);
        VerificationPlan part = files.Read("parts/verification-dotnet.json",
            TransferJson.Default.VerificationPlan);
        Assert.IsTrue(original.SamePlan(part.Original));
        await RunAsync(files, 0, "plan", parts, transfer, basis, candidate, "false", "dotnet");
        VerificationPlan planned = files.Read("transfer/verification-plan.json",
            TransferJson.Default.VerificationPlan);
        Assert.IsTrue(original.SamePlan(planned.Original with { Scope = original.Scope }));
        CollectionAssert.AreEquivalent(RequiredChecks,
            planned.Original.Checks.Select(item => item.Work.Key.Check).ToArray());
        Assert.IsEmpty(planned.NativePrerequisites);

        Dictionary<CheckKey, string> partitions = original.VerificationPartitions();
        foreach (VerificationGroup group in VerificationCiCaller.Groups(planned.Original))
        {
            CheckResult[] checks = original.Checks.Where(item =>
                partitions[item.Work.Key] == group.Key).Select(item =>
                    new CheckResult(candidate, item.Work.Key, CheckStatus.Passed)).ToArray();
            WriteReceipt(group, checks);
        }
        await RunAsync(files, 0, "join", transfer, receipts, files.At("complete"), basis, candidate,
            prefix);
        CiOutcome complete = files.Read("complete/outcome.json", TransferJson.Default.CiOutcome);
        Assert.IsTrue(complete.Satisfied);
        Assert.HasCount(3, complete.Checks);
        Assert.IsTrue(complete.Checks.All(check => check.Required && check.Status == "passed"));

        VerificationGroup replayProducer = VerificationCiCaller.Groups(planned.Original)
            .Single(group => group.Key == partitions[new("app", "replay", "linux")]);
        WriteReceipt(replayProducer, [new(candidate, new("app", "oracle", "linux"),
            CheckStatus.Passed)]);
        NativeCommandResult rejected = await RunAsync(files, 2, "join", transfer, receipts,
            files.At("incomplete"), basis, candidate, prefix);
        Assert.Contains("omitted required checks", rejected.Stderr);

        void WriteReceipt(VerificationGroup group, CheckResult[] checks)
        {
            string index = group.Index.ToString(CultureInfo.InvariantCulture);
            files.Put($"receipts/verification-receipt-{prefix}-{index}.json",
                new CiGroupReceipt(group.Key, candidate, checks, planned.Original),
                TransferJson.Default.CiGroupReceipt);
        }
    }

    private async Task<NativeCommandResult> RunAsync(CiCallerState files, int expected,
        params string[] arguments)
    {
        var command = new NativeCommand("dotnet", files.Root,
            [typeof(WorkflowDelivery.Program).Assembly.Location, "ci",
                "caller-verification", .. arguments], 60,
            new Dictionary<string, string?> { ["GITHUB_OUTPUT"] = files.At("actions-output") });
        NativeCommandResult result = await NativeProcess.ExecuteAsync(command,
            context.CancellationToken);
        Assert.AreEqual(NativeTermination.Exited, result.Termination, result.Error);
        Assert.AreEqual(expected, result.ExitCode, result.Stderr);
        return result;
    }
}
