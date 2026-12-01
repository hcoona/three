using System.Globalization;
using WorkflowDelivery.CI;
using WorkflowDelivery.CI.Callers;
using WorkflowDelivery.Platform;

namespace WorkflowDelivery.Tests.CI;

[TestClass]
public sealed class VerificationTransferTests(TestContext context)
{
    private static readonly string[] RequiredChecks = ["model", "oracle", "replay"];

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

        await RunAsync(0, "export", "dotnet", nativePlan, files.At("native-results.json"), parts);
        VerificationPlan part = files.Read("parts/verification-dotnet.json",
            TransferJson.Default.VerificationPlan);
        Assert.IsTrue(original.SamePlan(part.Original));
        await RunAsync(0, "plan", parts, transfer, basis, candidate, "false", "dotnet");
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
        await RunAsync(0, "join", transfer, receipts, files.At("complete"), basis, candidate,
            prefix);
        CiOutcome complete = files.Read("complete/outcome.json", TransferJson.Default.CiOutcome);
        Assert.IsTrue(complete.Satisfied);
        Assert.HasCount(3, complete.Checks);
        Assert.IsTrue(complete.Checks.All(check => check.Required && check.Status == "passed"));

        VerificationGroup replayProducer = VerificationCiCaller.Groups(planned.Original)
            .Single(group => group.Key == partitions[new("app", "replay", "linux")]);
        WriteReceipt(replayProducer, [new(candidate, new("app", "oracle", "linux"),
            CheckStatus.Passed)]);
        NativeCommandResult rejected = await RunAsync(2, "join", transfer, receipts,
            files.At("incomplete"), basis, candidate, prefix);
        Assert.Contains("omitted required checks", rejected.Stderr);

        void WriteReceipt(VerificationGroup group, CheckResult[] checks)
        {
            string index = group.Index.ToString(CultureInfo.InvariantCulture);
            files.Put($"receipts/verification-receipt-{prefix}-{index}.json",
                new CiGroupReceipt(group.Key, candidate, checks, planned.Original),
                TransferJson.Default.CiGroupReceipt);
        }

        async Task<NativeCommandResult> RunAsync(int expected, params string[] arguments)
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
}
