using WorkflowDelivery.CI;
using WorkflowDelivery.Platform;

namespace WorkflowDelivery.Tests.CI;

[TestClass]
public sealed class VerificationExecutionTests(TestContext context)
{
    private static readonly string[] PlannedSolverArgs = ["--solver-version", "test-version"];
    private static readonly string[] OracleRows = ["first|pass", "second|reject"];

    [TestMethod]
    [DataRow("complete", true)]
    [DataRow("missing-case", false)]
    [DataRow("repeated-case", false)]
    [DataRow("failed-case", false)]
    [DataRow("missing-report", false)]
    [DataRow("missing-trace", false)]
    [DataRow("tool-failure", false)]
    public async Task ReplayRequiresEveryExpectedCaseAndDiagnostic(string observation, bool passed)
    {
        var operation = new VerificationOperation(VerificationKind.BoundaryTraceReplay,
            "replay", "Replay.tla", "Replay.cfg", [], ["positive", "truncated"], ["trace.ndjson"],
            new("python", "driver.py", "WorkspaceCases", 2));
        await VerifyAsync(operation, passed, command =>
        {
            string evidence = command.Environment!["WORKFLOW_DELIVERY_VERIFICATION_DIRECTORY"]!;
            Assert.AreEqual("WorkspaceCases",
                command.Environment!["WORKFLOW_DELIVERY_VERIFICATION_SUBSET"]);
            const string positive = """{"id":"positive","status":"passed"}""";
            const string truncated = """{"id":"truncated","status":"passed"}""";
            string? report = observation switch
            {
                "missing-case" => $"[{positive}]",
                "repeated-case" => $"[{positive},{positive}]",
                "failed-case" => """[{"id":"positive","status":"incomplete"},""" +
                    truncated + "]",
                "missing-report" => null,
                _ => $"[{positive},{truncated}]",
            };
            if (report is not null)
                File.WriteAllText(Path.Combine(evidence, "verification-cases.json"), report);
            if (observation != "missing-trace")
                File.WriteAllText(Path.Combine(evidence, "trace.ndjson"), "{}\n");
            return Exited(observation == "tool-failure" ? 7 : 0);
        });
    }

    [TestMethod]
    [DataRow("complete", true)]
    [DataRow("missing-row", false)]
    [DataRow("repeated-row", false)]
    [DataRow("wrong-prefix", false)]
    [DataRow("skipped-test", false)]
    [DataRow("missing-report", false)]
    public async Task OracleRequiresEveryProjectionRowAndSuccessfulNativeSubset(
        string observation, bool passed)
    {
        const string subset = "FullyQualifiedName=Project.Oracle.Agrees";
        var operation = new VerificationOperation(VerificationKind.OracleConformance, "oracle",
            "Oracle.tla", "Oracle.cfg", [], ["first", "second"], [],
            new("dotnet", "Oracle.Tests.csproj", subset, 1), OraclePrefix: "WD");
        await VerifyAsync(operation, passed, command =>
        {
            if (command.Executable == "python")
            {
                string prefix = observation == "wrong-prefix" ? "FOREIGN" : "WD";
                string second = observation switch
                {
                    "missing-row" => "",
                    "repeated-row" => $"\"{prefix}|first|wrong\"\n",
                    _ => $"\"{prefix}|second|reject\"\n",
                };
                return Exited(0, $"\"{prefix}|first|pass\"\n" + second +
                    "Model checking completed. No error has been found.\n");
            }
            Assert.AreEqual("dotnet", command.Executable);
            CollectionAssert.Contains(command.Arguments, subset);
            string oracle = command.Environment!["WORKFLOW_DELIVERY_TLC_ORACLES"]!;
            CollectionAssert.AreEqual(OracleRows,
                File.ReadAllLines(Path.Combine(oracle, "Oracle.txt")));
            if (observation == "missing-report") return Exited(0);
            string outcome = observation == "skipped-test" ? "NotExecuted" : "Passed";
            string report = $"""
                <TestRun xmlns="http://microsoft.com/schemas/VisualStudio/TeamTest/2010">
                  <Results><UnitTestResult outcome="{outcome}" /></Results>
                  <ResultSummary outcome="Completed"><Counters total="1" /></ResultSummary>
                </TestRun>
                """;
            string directory = command.Arguments[Array.IndexOf(command.Arguments,
                "--results-directory") + 1];
            File.WriteAllText(Path.Combine(directory, "oracle.trx"), report);
            return Exited(0);
        });
    }

    [TestMethod]
    [DataRow("complete", true)]
    [DataRow("missing-command", false)]
    [DataRow("unspecified-expectation", false)]
    [DataRow("wrong-satisfiability", false)]
    public async Task AlloyRequiresEveryNamedCommandAndExpectedSatisfiability(
        string observation, bool passed)
    {
        var operation = new VerificationOperation(VerificationKind.ModelCheck,
            "alloy", "Model.als", null, [], ["some_item", "impossible"], ["alloy/receipt.json"]);
        await VerifyAsync(operation, passed, command =>
        {
            const string sat = "\"some_item\":{\"name\":\"some_item\",\"expects\":1," +
                "\"solution\":[{}]}";
            string other = observation switch
            {
                "missing-command" => "",
                "unspecified-expectation" => ""","impossible":{"name":"impossible","expects":-1}""",
                "wrong-satisfiability" => ""","impossible":{"name":"impossible","solution":[{}]}""",
                _ => ""","impossible":{"name":"impossible"}""",
            };
            string directory = Directory.CreateDirectory(command.Arguments[^1]).FullName;
            File.WriteAllText(Path.Combine(directory, "receipt.json"),
                "{\"commands\":{" + sat + other + "}}");
            return Exited(0);
        });
    }

    [TestMethod]
    public async Task TlcUsesThePlannedModelWorkerCount()
    {
        var operation = new VerificationOperation(VerificationKind.ModelCheck,
            "model", "Model.tla", "Model.cfg", [], ["positive"], ["model.stdout"],
            TlcWorkers: 4);
        await VerifyAsync(operation, true, command =>
        {
            int workers = Array.IndexOf(command.Arguments, "-workers");
            Assert.IsGreaterThanOrEqualTo(0, workers);
            Assert.AreEqual("4", command.Arguments[workers + 1]);
            return Exited(0, "Model checking completed. No error has been found.\n");
        });
    }

    [TestMethod]
    [DataRow(12, "Safe is violated.", true)]
    [DataRow(12, "Safe is violated by the initial state:", true)]
    [DataRow(12, "Different is violated.", false)]
    [DataRow(2, "Safe is violated.", false)]
    public async Task TlcRequiresTheNamedInvariantAndViolationExit(
        int exit, string diagnostic, bool passed)
    {
        var operation = new VerificationOperation(VerificationKind.ModelCheck,
            "tlc", "Model.tla", "Model.cfg", [], ["counterexample"], [],
            ExpectedViolation: new("invariant", "Safe"));
        await VerifyAsync(operation, passed,
            _ => Exited(exit, "Error: Invariant " + diagnostic + "\n"));
    }

    [TestMethod]
    [DataRow("complete", true, true)]
    [DataRow("complete", false, true)]
    [DataRow("short", false, false)]
    [DataRow("extra", false, false)]
    [DataRow("duplicate-test", false, false)]
    [DataRow("duplicate-execution", false, false)]
    [DataRow("skipped", false, false)]
    [DataRow("counter-mismatch", false, false)]
    [DataRow("missing-report", false, false)]
    [DataRow("missing-binlog", false, false)]
    [DataRow("restore-failure", true, false)]
    public async Task NativeSubsetRequiresExactDistinctPassingRowsAndEvidence(
        string observation, bool restore, bool passed)
    {
        const string project = "tests/Native.Tests.csproj";
        const string fixture = "fixtures/Product.csproj";
        const string filter = "TestCategory=NuGetNativePreparation&TestCategory=NuGetUnit:fixture";
        string[] outputs = [NativeTestSubset.Report, NativeTestSubset.TestBinlog];
        if (restore) outputs = [.. outputs, NativeTestSubset.RestoreBinlog];
        var operation = new VerificationOperation(VerificationKind.NativeTestSubset,
            "native-preparation", null, null, [], [], outputs,
            NativeTest: new(project, filter, 2, restore ? fixture : null));
        operation.Validate("windows-latest");
        Assert.AreEqual("dotnet", Assert.ContainsSingle(operation.Tools()));
        bool restored = false;
        await VerifyAsync(operation, passed, command =>
        {
            Assert.AreEqual("dotnet", command.Executable);
            string binaryLog = Assert.ContainsSingle(command.Arguments
                .Where(argument => argument.StartsWith("-bl:", StringComparison.Ordinal)))[4..];
            CollectionAssert.Contains(command.Arguments, "-p:RestoreLockedMode=true");
            if (command.Arguments[0] == "restore")
            {
                Assert.IsTrue(restore);
                Assert.AreEqual(Path.GetFullPath(fixture, command.Directory),
                    command.Arguments[1]);
                Assert.EndsWith(NativeTestSubset.RestoreBinlog, binaryLog);
                restored = true;
                if (observation == "restore-failure") return Exited(7);
                File.WriteAllText(binaryLog, "restore log");
                return Exited(0);
            }
            Assert.AreEqual(restore, restored, "The selected fixture restore must precede tests.");
            string directory = Path.GetDirectoryName(binaryLog)!;
            CollectionAssert.AreEqual(new[]
            {
                "test", "--project", Path.GetFullPath(project, command.Directory),
                "-p:RestoreLockedMode=true", "--filter", filter, "--report-trx",
                "--report-trx-filename", NativeTestSubset.Report, "--results-directory",
                directory, "-bl:" + Path.Combine(directory, NativeTestSubset.TestBinlog),
                "--minimum-expected-tests", "2"
            }, command.Arguments);
            if (observation != "missing-binlog") File.WriteAllText(binaryLog, "test log");
            if (observation == "missing-report") return Exited(0);
            int count = observation switch { "short" => 1, "extra" => 3, _ => 2 };
            Guid firstTest = Guid.NewGuid();
            Guid firstExecution = Guid.NewGuid();
            string rows = string.Join("", Enumerable.Range(0, count).Select(i =>
            {
                Guid test = i == 0 || observation == "duplicate-test" ? firstTest : Guid.NewGuid();
                Guid execution = i == 0 || observation == "duplicate-execution" ?
                    firstExecution : Guid.NewGuid();
                string outcome = i == 1 && observation == "skipped" ? "NotExecuted" : "Passed";
                return $"""
                    <UnitTestResult testId="{test}" executionId="{execution}" outcome="{outcome}" />
                    """;
            }));
            int passedRows = observation is "counter-mismatch" or "skipped" ? count - 1 : count;
            File.WriteAllText(Path.Combine(directory, NativeTestSubset.Report), $"""
                <TestRun xmlns="http://microsoft.com/schemas/VisualStudio/TeamTest/2010">
                  <Results>{rows}</Results>
                  <ResultSummary outcome="Completed">
                    <Counters total="{count}" executed="{count}" passed="{passedRows}" />
                  </ResultSummary>
                </TestRun>
                """);
            return Exited(0);
        }, "windows-latest");
        Assert.AreEqual(restore, restored);
    }

    [TestMethod]
    [DataRow("complete", true)]
    [DataRow("missing-case", false)]
    [DataRow("repeated-case", false)]
    [DataRow("foreign-case", false)]
    [DataRow("unknown-status", false)]
    [DataRow("missing-report", false)]
    [DataRow("nonzero-exit", false)]
    public async Task Z3ExecutionRequiresExactPassingCaseEvidence(string observation, bool passed)
    {
        const string module = "src/sample/ProofFixture/proofs/z3/suite.py";
        const string first = """{"id":"first","status":"passed"}""";
        const string second = """{"id":"second","status":"passed"}""";
        var operation = new VerificationOperation(VerificationKind.Z3Proof, "z3-proofs-linux",
            module, null, [], ["first", "second"], ["verification-cases.json"]);
        await VerifyAsync(operation, passed, command =>
        {
            Assert.AreEqual("uv", command.Executable);
            Assert.AreEqual("1", command.Environment!["MISE_LOCKED"]);
            Assert.AreEqual("0", command.Environment["MISE_EXEC_AUTO_INSTALL"]);
            Assert.AreEqual("never", command.Environment["UV_PYTHON_DOWNLOADS"]);
            string[] args = command.Arguments;
            int reportOption = Array.IndexOf(args, "--report");
            Assert.IsGreaterThanOrEqualTo(0, reportOption);
            int reportIndex = reportOption + 1;
            string reportPath = args[reportIndex];
            Assert.IsTrue(Path.IsPathFullyQualified(reportPath));
            Assert.AreEqual("verification-cases.json", Path.GetFileName(reportPath));
            CollectionAssert.AreEqual(new[]
            {
                "run", "--isolated", "--locked", "--only-group", "z3", "--python",
                "test-version", "--", "python", "-I",
                Path.GetFullPath("eng/scripts/z3_proofs.py", command.Directory), "run", module,
            }, args[..reportOption]);
            CollectionAssert.AreEqual(PlannedSolverArgs, args[(reportIndex + 1)..]);
            string? report = observation switch
            {
                "missing-case" => $"[{first}]",
                "repeated-case" => $"[{first},{first}]",
                "foreign-case" => $$"""[{{first}},{"id":"foreign","status":"passed"}]""",
                "unknown-status" => $$"""[{{first}},{"id":"second","status":"unknown"}]""",
                "missing-report" => null,
                _ => $"[{first},{second}]",
            };
            if (report is not null) File.WriteAllText(reportPath, report);
            return Exited(observation == "nonzero-exit" ? 1 : 0);
        });
    }

    [TestMethod]
    public async Task Z3ExecutionRejectsMismatchedToolBeforeInvokingProof()
    {
        using var files = new CiCallerState();
        const string module = "src/sample/ProofFixture/proofs/z3/suite.py";
        var operation = new VerificationOperation(VerificationKind.Z3Proof, "z3-proofs-linux",
            module, null, [], ["first"], ["verification-cases.json"]);
        var tools = new Dictionary<string, string>(StringComparer.Ordinal)
        {
            ["python"] = "3.14.10",
            ["uv"] = "0.13.10",
            ["z3-solver"] = "5.4.1.0",
        };
        var key = new CheckKey("z3:src/sample/ProofFixture", "z3-proof", "linux");
        var work = new CheckSpec(key, tools, "ubuntu-latest", true, [],
            Verification: operation);
        CiPlan plan = new(CiCallerState.Foreign, CiCallerState.Candidate, "verification-fixture",
            [new(work, ["fixture"], [], [CheckOrigin.Preset])]);

        InvalidDataException failure = await Assert.ThrowsExactlyAsync<InvalidDataException>(
            () => VerificationExecution.RunAsync(files.Make("checkout"), files.Make("diagnostics"),
                plan, [], tools, context.CancellationToken, (command, _) =>
                {
                    Assert.AreEqual("mise", command.Executable);
                    return Task.FromResult(command.Arguments switch
                    {
                        ["current", "python"] => Exited(0, "3.14.10"),
                        ["current", "uv"] => Exited(0, "0.13.9"),
                        _ => throw new AssertFailedException("Unexpected command: " + command),
                    });
                }));
        Assert.Contains("Verification tool uv differs from planned 0.13.10", failure.Message);
    }

    private async Task VerifyAsync(VerificationOperation operation, bool passed,
        Func<NativeCommand, NativeCommandResult> observe, string runner = "ubuntu-latest")
    {
        using var files = new CiCallerState();
        files.Make("checkout/eng/scripts");
        foreach (string input in operation.FileInputs())
        {
            Directory.CreateDirectory(Path.GetDirectoryName(files.At("checkout/" + input))!);
            files.Put("checkout/" + input, "fixture");
        }
        var dimensions = operation.Tools().ToDictionary(tool => tool, _ => "test-version",
            StringComparer.Ordinal);
        var key = new CheckKey("verified-app", "verification", runner);
        var work = new CheckSpec(key, dimensions, runner, true, [],
            Verification: operation);
        CiPlan plan = new(CiCallerState.Foreign, CiCallerState.Candidate, "verification-fixture",
            [new(work, ["fixture"], [], [CheckOrigin.Preset])]);
        var (results, failures) = await VerificationExecution.RunAsync(files.At("checkout"),
            files.Make("diagnostics"), plan, [], dimensions, context.CancellationToken,
            (command, _) => Task.FromResult(command.Arguments switch
            {
                ["current", _] or ["--version"] => Exited(0, "test-version\n"),
                ["where", "github:tlaplus/tlaplus"] => Exited(0, files.At("tlaplus") + "\n"),
                _ => observe(command),
            }));
        CheckResult result = Assert.ContainsSingle(results);
        Assert.AreEqual(new CheckResult(plan.Candidate, key,
            passed ? CheckStatus.Passed : CheckStatus.Failed), result);
        Assert.AreEqual(passed, ResultCollector.Collect(plan, results).Satisfied);
        Assert.HasCount(passed ? 0 : 1, failures);
    }

    private static NativeCommandResult Exited(int exit, string stdout = "") =>
        new(NativeTermination.Exited, exit, stdout, "", 0, null);
}
