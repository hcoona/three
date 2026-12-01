using System.Globalization;
using System.Text.Json;
using System.Xml;
using System.Xml.Linq;
using WorkflowDelivery.CI.Callers;
using WorkflowDelivery.Platform;

namespace WorkflowDelivery.CI;

internal static class VerificationExecution
{
    private const int Deadline = 1200;
    private const string CaseReport = "verification-cases.json";

    internal static async Task<(CheckResult[] Results, CiCallerFailure[] Failures)> RunAsync(
        string root, string directory, CiPlan plan, IEnumerable<CheckResult> prerequisites,
        Dictionary<string, string> tools, CancellationToken token,
        Func<NativeCommand, CancellationToken, Task<NativeCommandResult>>? execute = null)
    {
        var statuses = prerequisites.ToDictionary(result => result.Key, result => result.Status);
        var work = plan.Checks.ToDictionary(check => check.Work.Key, check => check.Work);
        var failures = new List<CiCallerFailure>();
        var environment = new Dictionary<string, string?>(StringComparer.Ordinal)
        {
            ["MISE_LOCKED"] = "1",
            ["MISE_EXEC_AUTO_INSTALL"] = "0",
        };
        execute ??= NativeProcess.ExecuteAsync;
        await BindToolsAsync(root, directory, tools, environment, execute, token);
        int ordinal = 0;
        foreach (PlannedCheck check in plan.Checks) await ExecuteCheckAsync(check.Work);
        return (plan.Checks.Select(check => new CheckResult(plan.Candidate, check.Work.Key,
            statuses[check.Work.Key])).ToArray(), [.. failures]);

        async Task<CheckStatus> ExecuteCheckAsync(CheckSpec check)
        {
            if (statuses.TryGetValue(check.Key, out CheckStatus status)) return status;
            VerificationOperation operation = check.Verification ??
                throw new InvalidDataException("Missing native prerequisite for " + check.Key);
            bool ready = true;
            foreach (CheckKey prerequisite in check.Prerequisites)
                ready &= await ExecuteCheckAsync(work[prerequisite]) == CheckStatus.Passed;
            if (ready)
            {
                string evidence = Directory.CreateDirectory(Path.Combine(directory, "checks",
                    (ordinal++).ToString(CultureInfo.InvariantCulture))).FullName;
                CiCallerTransfer.Write(Path.Combine(evidence, "key.json"), check.Key,
                    TransferJson.Default.CheckKey);
                try
                {
                    await ExecuteAsync(operation, root, evidence, check.Dimensions, environment,
                        execute, token);
                    status = CheckStatus.Passed;
                }
                catch (VerificationCommandException exception)
                {
                    status = exception.Status;
                    failures.Add(new(check.Key, exception.Message));
                }
                catch (Exception exception) when (exception is IOException or InvalidDataException
                    or JsonException or XmlException or UnauthorizedAccessException)
                {
                    status = CheckStatus.Failed;
                    failures.Add(new(check.Key, exception.Message));
                }
            }
            else
            {
                status = CheckStatus.Skipped;
                failures.Add(new(check.Key, "A planned prerequisite did not pass."));
            }
            statuses.Add(check.Key, status);
            return status;
        }
    }

    private static async Task BindToolsAsync(string root, string directory,
        Dictionary<string, string> tools, Dictionary<string, string?> environment,
        Func<NativeCommand, CancellationToken, Task<NativeCommandResult>> execute,
        CancellationToken token)
    {
        foreach ((string tool, string version) in tools)
        {
            // uv installs and verifies the solver in the same isolated environment as the suite.
            if (tool == "z3-solver") continue;
            NativeCommand command = tool == "dotnet" ? new("dotnet", root, ["--version"], 30,
                environment) : new("mise", root, ["current", VerificationOperation.ToolId(tool)],
                    30, environment);
            NativeCommandResult result = await CiCallerTransfer.RunAsync(command, directory,
                "tool-" + tool, token, execute);
            if (result.Stdout.Trim() != version)
                throw new InvalidDataException(
                    $"Verification tool {tool} differs from planned {version}.");
        }
        if (tools.ContainsKey("tlaplus"))
        {
            NativeCommandResult tool = await CiCallerTransfer.RunAsync(new("mise", root,
                ["where", VerificationOperation.ToolId("tlaplus")], 30, environment),
                directory, "tlaplus-location", token, execute);
            string installPath = CiCallerTransfer.Absolute(tool.Stdout.Trim());
            environment["TLA2TOOLS_JAR"] = Path.Combine(installPath, "tla2tools.jar");
        }
    }

    private static async Task ExecuteAsync(VerificationOperation operation, string root,
        string evidence, Dictionary<string, string> dimensions,
        Dictionary<string, string?> inherited,
        Func<NativeCommand, CancellationToken, Task<NativeCommandResult>> execute,
        CancellationToken token)
    {
        var environment = new Dictionary<string, string?>(inherited, StringComparer.Ordinal);
        if (operation.NativeTest is { } subset)
        {
            await RunNativeTestAsync(subset);
            RequireOutputs();
            return;
        }

        string module = Input(operation.Module ??
            throw new InvalidDataException("Missing verification model."));
        if (operation.Kind == VerificationKind.Z3Proof)
        {
            environment["UV_PYTHON_DOWNLOADS"] = "never";
            string report = Path.Combine(evidence, CaseReport);
            RequirePassed(await RunAsync("uv", root,
                ["run", "--isolated", "--locked", "--only-group", "z3", "--python",
                    dimensions["python"], "--", "python", "-I", Input("eng/scripts/z3_proofs.py"),
                    "run", operation.Module!, "--report", report, "--solver-version",
                    dimensions["z3-solver"]], "proof"));
            ReadDriverCases(report, operation.ExpectedCases, operation.ExpectedCases.Length);
            return;
        }
        string? config = operation.Configuration is { } cfg ? Input(cfg) : null;
        if (operation.IsAlloy)
        {
            string alloy = Path.Combine(evidence, "alloy");
            RequirePassed(await RunAsync("python", root,
                ["-I", Input("eng/scripts/alloy.py"), "exec", module, "--output", alloy], "model"));
            ReadAlloyCases(Path.Combine(alloy, "receipt.json"), operation.ExpectedCases);
        }
        else if (operation.Kind != VerificationKind.BoundaryTraceReplay)
        {
            string tla = Input("eng/scripts/tla.py");
            if (operation.ExpectedViolation is { Category: "temporal" } temporal)
            {
                NativeCommandResult properties = await RunAsync("python", root,
                    ["-I", tla, "properties", config!], "temporal-properties");
                RequirePassed(properties);
                if (properties.Stdout.Trim() != temporal.Property)
                    throw new InvalidDataException("The temporal control must name one property.");
            }
            NativeCommandResult tlc = await RunAsync("python", Path.GetDirectoryName(module)!,
                ["-I", tla, "tlc", "-workers",
                    operation.TlcWorkers.ToString(CultureInfo.InvariantCulture),
                    "-lncheck", "final", "-config", config!, module],
                "model");
            if (operation.ExpectedViolation is { } expected)
            {
                int violation = expected.Category == "invariant" ? 12 : 13;
                string invariant = $"Error: Invariant {expected.Property} is violated";
                bool observed = Lines(tlc.Stdout).Any(line => expected.Category == "invariant"
                    ? line == invariant + "." || line == invariant + " by the initial state:"
                    : line == "Error: Temporal properties were violated.");
                if (tlc.Termination != NativeTermination.Exited || tlc.ExitCode != violation ||
                    tlc.Error is not null || !observed)
                    throw CommandFailure(tlc, "TLC did not report the planned violation.");
            }
            else
            {
                RequirePassed(tlc);
                const string complete = "Model checking completed. No error has been found.";
                if (!Lines(tlc.Stdout).Contains(complete, StringComparer.Ordinal))
                    throw new InvalidDataException("TLC supplied no completed model-check result.");
            }
            if (operation.Kind == VerificationKind.OracleConformance)
            {
                string oracle = Path.Combine(evidence, "oracle");
                Directory.CreateDirectory(oracle);
                WriteOracleRows(tlc.Stdout, operation.ExpectedCases, operation.OraclePrefix,
                    Path.Combine(oracle, Path.GetFileNameWithoutExtension(config) + ".txt"));
                environment["WORKFLOW_DELIVERY_TLC_ORACLES"] = oracle;
            }
            else if (operation.ExpectedCases.Length != 1)
                throw new InvalidDataException("A TLC model check requires one case.");
        }

        if (operation.Driver is { } driver)
        {
            string entry = Input(driver.EntryPoint);
            environment["WORKFLOW_DELIVERY_VERIFICATION_DIRECTORY"] = evidence;
            environment["WORKFLOW_DELIVERY_VERIFICATION_SUBSET"] = driver.Subset;
            environment["WORKFLOW_DELIVERY_VERIFICATION_MODULE"] = module;
            environment["WORKFLOW_DELIVERY_VERIFICATION_CONFIGURATION"] = config;
            if (operation.Kind == VerificationKind.OracleConformance &&
                driver.Runtime == "dotnet")
            {
                const string report = "oracle.trx";
                RequirePassed(await RunAsync("dotnet", root,
                    ["test", "--project", entry, "-p:RestoreLockedMode=true", "--filter",
                        driver.Subset, "--report-trx", "--report-trx-filename", report,
                        "--results-directory", evidence, "--minimum-expected-tests",
                        driver.MinimumCases.ToString(CultureInfo.InvariantCulture)], "comparison"));
                CheckTrx(Path.Combine(evidence, report), driver.MinimumCases);
            }
            else
            {
                (string Executable, string[] Arguments) command = driver.Runtime switch
                {
                    _ when operation.Kind == VerificationKind.BoundaryTraceReplay &&
                        entry.EndsWith(".sh", StringComparison.Ordinal) =>
                        ("bash", [entry, evidence]),
                    "dotnet" when entry.EndsWith(".cs", StringComparison.Ordinal) =>
                        ("dotnet", ["run", "--file", entry, "-p:RestoreLockedMode=true"]),
                    "dotnet" =>
                        ("dotnet", ["run", "--project", entry, "-p:RestoreLockedMode=true"]),
                    "python" => ("python", [entry]),
                    "node" => ("node", [entry]),
                    _ => throw new InvalidDataException("Unsupported verification entry point."),
                };
                RequirePassed(await RunAsync(command.Executable, root, command.Arguments,
                    "driver"));
                ReadDriverCases(Path.Combine(evidence, CaseReport), operation.ExpectedCases,
                    driver.MinimumCases);
            }
        }
        RequireOutputs();

        async Task RunNativeTestAsync(NativeTestSubset subset)
        {
            if (subset.RestoreProject is { } restore)
                RequirePassed(await RunAsync("dotnet", root,
                    ["restore", Input(restore), "-p:RestoreLockedMode=true",
                        "-bl:" + Path.Combine(evidence, NativeTestSubset.RestoreBinlog)],
                    "product-restore"));

            RequirePassed(await RunAsync("dotnet", root,
                ["test", "--project", Input(subset.Project), "-p:RestoreLockedMode=true",
                    "--filter", subset.Filter, "--report-trx", "--report-trx-filename",
                    NativeTestSubset.Report, "--results-directory", evidence,
                    "-bl:" + Path.Combine(evidence, NativeTestSubset.TestBinlog),
                    "--minimum-expected-tests",
                    subset.ExpectedTests.ToString(CultureInfo.InvariantCulture)],
                "native-preparation"));
            CheckTrx(Path.Combine(evidence, NativeTestSubset.Report), subset.ExpectedTests,
                exact: true);
        }

        void RequireOutputs()
        {
            foreach (string file in operation.Outputs)
            {
                string path = OwnedPath.ResolveWithin(evidence, file,
                    "Invalid verification directory.",
                    "Verification output is outside its evidence directory.");
                if (!File.Exists(path) || new FileInfo(path).Length == 0)
                    throw new InvalidDataException("Missing or empty verification output: " + file);
            }
        }

        string Input(string relative)
        {
            string path = OwnedPath.ResolveWithin(root, relative, "Invalid verification checkout.",
                "Verification input is outside its checkout.");
            return File.Exists(path) ? path :
                throw new InvalidDataException("Missing verification input: " + relative);
        }

        async Task<NativeCommandResult> RunAsync(string tool, string workingDirectory,
            string[] args, string label)
        {
            var command = new NativeCommand(tool, workingDirectory, args, Deadline, environment);
            NativeCommandResult result = await execute(command, token);
            File.WriteAllText(Path.Combine(evidence, label + ".stdout"), result.Stdout);
            File.WriteAllText(Path.Combine(evidence, label + ".stderr"), result.Stderr);
            CiCallerTransfer.Write(Path.Combine(evidence, label + ".command.json"),
                new CiCallerCommand(command, result), TransferJson.Default.CiCallerCommand);
            return result;
        }
    }

    private static void RequirePassed(NativeCommandResult result)
    {
        if (!result.Succeeded || result.Error is not null)
            throw CommandFailure(result, "Verification command did not pass.");
    }

    private static VerificationCommandException CommandFailure(NativeCommandResult result,
        string message) => new(result.Termination switch
        {
            NativeTermination.Cancelled => CheckStatus.Cancelled,
            NativeTermination.TimedOut => CheckStatus.TimedOut,
            _ => CheckStatus.Failed,
        }, message + " " + NativeDiagnostic.Describe(result, includeStdout: true));

    private static void WriteOracleRows(string stdout, string[] expectedCases, string? prefix,
        string path)
    {
        var rows = new SortedDictionary<string, string>(StringComparer.Ordinal);
        foreach (string line in Lines(stdout))
        {
            if (!line.StartsWith('"') || !line.EndsWith('"')) continue;
            string value = JsonSerializer.Deserialize(line, TransferJson.Default.String) ?? "";
            string[] fields = value.Split('|', 3);
            if (fields is not [var marker, var name, var evidence] || evidence.Length == 0)
                continue;
            prefix ??= marker;
            if (prefix.Length == 0 || prefix != marker)
                throw new InvalidDataException("TLC emitted an unexpected oracle prefix.");
            if (value.Contains('\n') || value.Contains('\r') ||
                !rows.TryAdd(name, name + "|" + evidence))
                throw new InvalidDataException("TLC emitted malformed or repeated oracle rows.");
        }
        RequireCases(rows.Keys, expectedCases);
        File.WriteAllLines(path, rows.Values, StrictJson.Utf8);
    }

    internal static void ReadAlloyCases(string path, string[] expectedCases)
    {
        JsonElement report = CiCallerTransfer.Read(path, TransferJson.Default.JsonElement);
        if (report.ValueKind != JsonValueKind.Object ||
            !report.TryGetProperty("commands", out JsonElement commands) ||
            commands.ValueKind != JsonValueKind.Object)
            throw new InvalidDataException("Alloy supplied no command results.");
        var qualified = new List<string>();
        foreach (JsonProperty command in commands.EnumerateObject())
        {
            if (command.Value.ValueKind != JsonValueKind.Object)
                throw new InvalidDataException("Invalid Alloy command result: " + command.Name);
            // Alloy 6's native serializer omits zero. An unspecified expectation is -1.
            int expectation = command.Value.TryGetProperty("expects", out JsonElement value)
                ? value.ValueKind == JsonValueKind.Number && value.TryGetInt32(out var parsed)
                    ? parsed : -1
                : 0;
            bool hasSolution = command.Value.TryGetProperty("solution", out JsonElement solution);
            bool solved = hasSolution && solution.ValueKind == JsonValueKind.Array &&
                solution.GetArrayLength() > 0;
            if (expectation is not (0 or 1) || solved != (expectation == 1) ||
                (hasSolution && solution.ValueKind != JsonValueKind.Array) ||
                !command.Value.TryGetProperty("name", out JsonElement name) ||
                name.ValueKind != JsonValueKind.String || name.GetString() != command.Name)
                throw new InvalidDataException(
                    $"Alloy command {command.Name} did not meet its SAT/UNSAT expectation.");
            qualified.Add(command.Name);
        }
        RequireCases(qualified, expectedCases);
    }

    internal static void ReadDriverCases(string path, string[] expected, int minimum)
    {
        VerificationCaseResult[] cases = CiCallerTransfer.Read(path,
            TransferJson.Default.VerificationCaseResultArray);
        if (cases.Length < minimum || cases.Any(item => item is null || item.Status != "passed"))
            throw new InvalidDataException("The verification driver did not pass its cases.");
        RequireCases(cases.Select(item => item.Id), expected);
    }

    private static void CheckTrx(string path, int expected, bool exact = false)
    {
        using var reader = XmlReader.Create(path, new() { DtdProcessing = DtdProcessing.Prohibit });
        XElement report = XDocument.Load(reader).Root ??
            throw new InvalidDataException("Missing native test report.");
        XNamespace ns = report.Name.Namespace;
        XElement[] tests = report.Element(ns + "Results")?.Elements(ns + "UnitTestResult")
            .ToArray() ?? [];
        XElement? summary = report.Element(ns + "ResultSummary");
        XElement? counters = summary?.Element(ns + "Counters");
        string actual = tests.Length.ToString(CultureInfo.InvariantCulture);
        if (report.Name.LocalName != "TestRun" || tests.Length < expected ||
            summary?.Attribute("outcome")?.Value != "Completed" ||
            tests.Any(test => test.Attribute("outcome")?.Value != "Passed") ||
            (string?)counters?.Attribute("total") != actual)
            throw new InvalidDataException("The test report is missing passing subset results.");
        if (exact && (tests.Length != expected ||
                (string?)counters?.Attribute("executed") != actual ||
                (string?)counters?.Attribute("passed") != actual ||
                !DistinctIds("testId") || !DistinctIds("executionId")))
            throw new InvalidDataException($"The test report must contain {expected} distinct " +
                $"passing rows. It reported {actual} rows.");

        bool DistinctIds(string attribute)
        {
            var ids = new HashSet<Guid>();
            return tests.All(test => Guid.TryParse((string?)test.Attribute(attribute), out var id)
                && id != Guid.Empty && ids.Add(id));
        }
    }

    private static void RequireCases(IEnumerable<string> cases, string[] expected)
    {
        var known = expected.ToHashSet(StringComparer.Ordinal);
        if (cases.Any(name => !known.Remove(name)) || known.Count != 0)
            throw new InvalidDataException("Verification case identities differ from the plan.");
    }

    private static IEnumerable<string> Lines(string value) =>
        value.Split('\n').Select(line => line.TrimEnd('\r'));

    private sealed class VerificationCommandException(CheckStatus status, string message)
        : IOException(message)
    {
        internal CheckStatus Status { get; } = status;
    }
}

internal sealed record VerificationCaseResult(string Id, string Status);
