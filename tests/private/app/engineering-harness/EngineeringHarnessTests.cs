using System.ComponentModel;
using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.VisualStudio.TestTools.UnitTesting;

[assembly: Parallelize(Workers = 2, Scope = ExecutionScope.MethodLevel)]

namespace EngineeringHarness.Tests;

[TestClass]
public sealed class EngineeringHarnessTests : IDisposable
{
    private const string Ring = "src/public/lib/CircularList/";
    private const string Source = Ring + "CircularList.cs";
    private const string Contract = Ring + "README.md";
    private const string Model = Ring + "docs/models/CircularList";
    private const string RingTests = "tests/public/lib/CircularList.UnitTest/";
    private const string Witness = RingTests + "TestCircularList.cs";
    private const string Archived = "FormerCallback.cs";
    private const string Replay = "src/private/app/lite-agensh/verification/workspace/verify.sh";
    private const string Oracle = "src/public/lib/nbgv-python/tests/projection_oracle.py";
    private const string OracleTest = Oracle + "::test_default_projection_agrees_with_tlc";
    private const string OptionsLibrary =
        "src/public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/";
    private const string OptionsSource = OptionsLibrary + "OptionsDedupChangeExtensions.cs";
    private const string Histories = """
        <<"Secondary", <<"default:B2", "B2", "B1">>, "shared", <<>>, FALSE, TRUE>>
        <<"Secondary", <<"default:B2", "B2", "B1">>, "snapshot", <<2>>, TRUE, TRUE>>
        <<"default", <<"A2", "B2", "A1">>, "snapshot", <<2, 3>>, TRUE, TRUE>>
        <<"default", <<"A2", "B2", "A1">>, "identity", <<1, 3>>, FALSE, TRUE>>
        <<"default", <<"A2", "B2", "A1">>, "overlap", <<2, 3>>, TRUE, TRUE>>
        <<"default", <<"A2", "B2", "A1">>, "overlap", <<3, 2>>, TRUE, FALSE>>
        """;
    private readonly DirectoryInfo root = Directory.CreateTempSubdirectory("harness-tests-");

    [TestMethod]
    public void ContextLinksPilotCodeAndRequirementToGoverningEvidence()
    {
        var recovery = Lookup("LA-REQ-011");
        Assert.AreEqual("recovery", recovery.Id);
        Assert.Contains(new Input("contract", "src/private/app/lite-agensh/docs/requirements.md" +
            "#la-req-011-two-phase-cross-store-cas-and-emergent-peer-integration"),
            recovery.Inputs);
        Assert.Contains(new Input("model", "src/private/app/lite-agensh/specs/WorkspaceTrace.tla"),
            recovery.Inputs);
        Assert.Contains(Replay, Assert.ContainsSingle(recovery.Checks));

        var overflow = Lookup(Source);
        Assert.AreEqual("overflow", overflow.Id);
        Assert.Contains(new Input("contract", Contract + "#main-api"), overflow.Inputs);
        Assert.Contains(new Input("model", Model + ".tla"), overflow.Inputs);
        Assert.Contains(new Input("implementation", Source), overflow.Inputs);
        Assert.Contains(new Input("evidence", Witness), overflow.Inputs);

        var projection = Lookup("projection");
        Assert.AreEqual("projection", projection.Id);
        Assert.Contains(new Input("model",
            "src/public/lib/nbgv-python/docs/design/models/VersionProjectionV3.tla"),
            projection.Inputs);
        Assert.Contains(new Input("evidence", Oracle), projection.Inputs);
        Assert.Contains(OracleTest, Assert.ContainsSingle(projection.Checks));
    }

    [TestMethod]
    public void UnmappedSelectorsAndMissingArgumentsCannotStartChecks()
    {
        foreach (var verb in new[] { "context", "verify" })
        {
            var result = Run([verb, Ring + "Unmapped.cs"]);
            Assert.AreEqual(2, result.Exit);
            Assert.IsEmpty(result.Output);
            Assert.IsNotEmpty(result.Error);
        }

        Assert.AreEqual(2, Run(["verify"]).Exit);
        Assert.AreEqual(2, Run(["verify", "overflow", "--state", root.FullName]).Exit);
        Assert.AreEqual(2, Run(["impact", " "]).Exit);
    }

    [TestMethod]
    [DoNotParallelize]
    public void ImpactSeparatesWeakenedContractAndMovedEvidenceFromCode()
    {
        using var git = new IsolatedGit(root.FullName);
        Seed(git);
        var accepted = git.Run("rev-parse", "HEAD");
        git.Run("branch", "accepted");
        git.Run("mv", "--", Witness, Archived);
        git.Run("commit", "-qm", "Move the callback witness");

        Write(Contract, "May notify before overwrite.\n");
        Write(Source, "Notify(); Overwrite();\n");
        Write(Model + ".cfg");
        Write("eng/scripts/tla.py");
        Write("notes/new risk.md");
        Write(".git/info/exclude", "notes/generated.md\n");
        Write("notes/generated.md");

        var result = Run(["impact", "accepted"]);
        Assert.AreEqual(0, result.Exit, result.Error);
        var report = JsonElement.Parse(result.Output);
        Assert.AreEqual(accepted, report.GetProperty("baseline").GetString());
        Change[] Group(string name) =>
            report.GetProperty(name).Deserialize<Change[]>(JsonSerializerOptions.Web)!;

        CollectionAssert.AreEquivalent(new[]
        {
            new Change("M", Contract, "overflow", "contract"),
            new Change("D", Witness, "overflow", "evidence"),
            new Change("?", Model + ".cfg", "overflow", "model"),
            new Change("?", "eng/scripts/tla.py", null, "control"),
        }, Group("review"));
        Assert.AreEqual(new Change("M", Source, "overflow", "implementation"),
            Assert.ContainsSingle(Group("implementation")));
        CollectionAssert.AreEquivalent(new[]
        {
            new Change("A", Archived, null, "unmapped"),
            new Change("?", "notes/new risk.md", null, "unmapped"),
        }, Group("unmapped"));
    }

    [TestMethod]
    [DoNotParallelize]
    public void SharedOptionsInputLinksBothJourneysWithoutDuplicatingTheChange()
    {
        const string history = OptionsLibrary + "docs/models/NotificationHistory.tla";
        const string config = OptionsLibrary + "docs/models/SerialOracle.cfg";
        using var git = new IsolatedGit(root.FullName);
        Seed(git);
        Write(OptionsSource);
        Write(history);
        Write(config);

        var result = Run(["impact", "HEAD"]);
        Assert.AreEqual(0, result.Exit, result.Error);
        var impact = JsonElement.Parse(result.Output);
        var code = Assert.ContainsSingle(impact.GetProperty("implementation").EnumerateArray());
        var review = impact.GetProperty("review").EnumerateArray()
            .ToDictionary(change => change.GetProperty("path").GetString()!);
        Assert.HasCount(2, review);
        Assert.IsEmpty(impact.GetProperty("unmapped").EnumerateArray());

        CheckShared(OptionsSource, code);
        CheckShared(history, review[history]);
        var oracle = review[config];
        Assert.AreEqual("options-serial", oracle.GetProperty("journey").GetString());
        Assert.IsFalse(oracle.TryGetProperty("additionalJourneys", out _));

        void CheckShared(string path, JsonElement change)
        {
            var lookup = Run(["context", path]);
            Assert.AreEqual(0, lookup.Exit, lookup.Error);
            var context = JsonElement.Parse(lookup.Output);
            var journey = context.GetProperty("journey");
            Assert.AreEqual("options", journey.GetProperty("id").GetString());
            Assert.AreEqual(path, change.GetProperty("path").GetString());
            Assert.AreEqual("options", change.GetProperty("journey").GetString());
            foreach (var mapping in new[] { context, change })
            {
                Assert.IsTrue(mapping.TryGetProperty("additionalJourneys", out var others), path);
                var other = Assert.ContainsSingle(others.EnumerateArray());
                Assert.AreEqual("options-serial", other.GetString());
            }
        }
    }

    [TestMethod]
    [DoNotParallelize]
    public void ImpactNeverSubstitutesHeadForAnUnavailableRef()
    {
        using var git = new IsolatedGit(root.FullName);
        Seed(git);
        var result = Run(["impact", "unavailable"]);
        Assert.AreEqual(1, result.Exit);
        Assert.IsEmpty(result.Output);
        Assert.IsNotEmpty(result.Error);
    }

    [TestMethod]
    public void VerifyOverflowRunsOnlyTheModelAndFocusedCallback()
    {
        SupplyInputs("overflow");
        var commands = Verify(Source);
        Assert.AreSequenceEqual(["python", "dotnet"], commands.Select(c => c[0]));
        Assert.Contains("tlc", commands[0]);
        Assert.Contains(Model + ".cfg", commands[0]);
        Assert.Contains(Model + ".tla", commands[0]);
        Assert.Contains("test", commands[1]);
        var options = commands[1].Zip(commands[1].Skip(1)).ToArray();
        Assert.Contains(("--project", RingTests + "CircularList.UnitTest.csproj"), options);
        Assert.Contains(("--filter",
            "Name=Add_WhenOnOverflowMutatesOrThrows_CommitsTriggerStateBeforeCallback"), options);
        Assert.Contains(("--minimum-expected-tests", "1"), options);
    }

    [TestMethod]
    public void VerifyProjectionExplicitlySelectsTheOracle()
    {
        SupplyInputs("projection");
        var command = Assert.ContainsSingle(Verify("projection"));
        Assert.AreEqual("uv", command[0]);
        Assert.Contains("pytest", command);
        Assert.Contains(("--package", "nbgv-python"), command.Zip(command.Skip(1)));
        Assert.Contains(OracleTest, command);
    }

    [TestMethod]
    public void VerifyCannotPassWhenTheRunnerIsUnavailable()
    {
        SupplyInputs("projection");
        var result = Run(["verify", Oracle], _ => throw new Win32Exception("uv unavailable"));
        Assert.AreEqual(1, result.Exit);
        Assert.IsEmpty(result.Output);
        Assert.Contains("uv unavailable", result.Error);
    }

    [TestMethod]
    public void VerifyRequiresEvidenceBeforeStartingChecks()
    {
        SupplyInputs("overflow", omit: Witness);
        var result = Run(["verify", Contract]);
        Assert.AreEqual(1, result.Exit);
        Assert.Contains(Witness, result.Error);
    }

    [TestMethod]
    public void VerifyStopsAtTheFirstFailedCheck()
    {
        SupplyInputs("overflow");
        var result = Run(["verify", "overflow"], command =>
        {
            Assert.Contains(Model + ".tla", command);
            return 12;
        });
        Assert.AreEqual(1, result.Exit);
        Assert.Contains("12", result.Error);
    }

    [TestMethod]
    public void VerifyOptionsRequiresFreshDistinguishingHistories()
    {
        const string model = OptionsLibrary + "docs/models/NotificationHistory.tla";
        SupplyInputs("options", omit: model);
        var missing = Run(["verify", OptionsSource]);
        Assert.AreEqual(1, missing.Exit);
        Assert.Contains(model, missing.Error);
        Write(model);

        const string complete = Histories;
        Check(complete);
        Check(null, "Incomplete:");
        Check(complete[(complete.IndexOf('\n') + 1)..], "Incomplete:");
        Check(complete[..^1], "Incomplete:");
        Check(complete.Replace("<<3, 2>>, TRUE, FALSE", "<<2, 3>>, TRUE, TRUE",
            StringComparison.Ordinal), "Incomplete:");
        Check(complete.Replace("<<1, 3>>", "<<2, 3>>", StringComparison.Ordinal), "Unexpected:");
        Check(complete.Replace("TRUE, FALSE", "TRUE, TRUE", StringComparison.Ordinal),
            "Unexpected:");
        Check(complete, "python exited with 12.", exit: 12);
        Check(complete, "Stale:", edit: true);

        void Check(string? rows, string? problem = null, int exit = 0, bool edit = false)
        {
            string? report = null;
            var result = Run(["verify", OptionsSource], command =>
            {
                Assert.Contains(model, command);
                report = command.Zip(command.Skip(1))
                    .Single(pair => pair.First == "-userFile").Second;
                Assert.IsTrue(Path.IsPathFullyQualified(report));
                Assert.IsFalse(File.Exists(report));
                if (rows != null)
                    File.WriteAllText(report, rows);
                if (edit)
                    Write(model, "Changed while TLC was running.");
                return exit;
            });
            Assert.IsNotNull(report);
            Assert.IsFalse(Directory.Exists(Path.GetDirectoryName(report)));
            if (problem == null)
            {
                Assert.AreEqual(0, result.Exit, result.Error);
                Assert.StartsWith("Model only:", result.Output);
                Assert.Contains(complete.ReplaceLineEndings(), result.Output);
            }
            else
            {
                Assert.AreEqual(1, result.Exit);
                Assert.Contains(problem, result.Error);
                Assert.IsEmpty(result.Output);
            }
        }
    }

    [TestMethod]
    public void VerifySerialOptionsPassesFreshExpectationsToASeparateSubscriber()
    {
        const string oracle = OptionsLibrary + "docs/models/SerialOracle.tla";
        var serial = Lookup(oracle);
        Assert.AreEqual("options-serial", serial.Id);
        SupplyInputs(serial.Id);
        string? report = null;
        var result = Run(["verify", oracle], command =>
        {
            if (command[0] == "python")
            {
                Assert.Contains(oracle, command);
                report = command.Zip(command.Skip(1))
                    .Single(pair => pair.First == "-userFile").Second;
                Assert.IsTrue(Path.IsPathFullyQualified(report));
                Assert.IsFalse(File.Exists(report));
                return 0;
            }

            Assert.IsNotNull(report);
            Assert.Contains(("--", report), command.Zip(command.Skip(1)));
            return 1;
        });
        Assert.AreEqual(1, result.Exit);
        Assert.Contains("dotnet exited with 1", result.Error);
        Assert.IsFalse(Directory.Exists(Path.GetDirectoryName(report)));
        Assert.AreEqual(2, Run(["verify", serial.Id, "--state", root.FullName]).Exit);
    }

    [TestMethod]
    public void AdviceFollowsTheLatestOptionsAttempt()
    {
        const string model = "src/public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/" +
            "docs/models/NotificationHistory.tla";
        SupplyInputs("options");
        SupplyInputs("notifier");
        Write("eng/scripts/tla.py");
        AssertAdvice("options", "Incomplete", "\u7ee7\u7eed");

        Check(Histories, 0);
        AssertAdvice("options", "Current", "[decision] Choose an equality rule");
        AssertAdvice("notifier", "Incomplete", "continue");
        Write(model, "Changed candidate");
        AssertAdvice("options", "Stale", "[implement] Change the default");

        Write(model);
        Check(null, 1);
        AssertAdvice("options", "Incomplete", "continue");
        Check(Histories.Replace("TRUE, FALSE", "TRUE, TRUE", StringComparison.Ordinal), 1);
        AssertAdvice("options", "Contrary", "[decision] Choose an ordering");

        void Check(string? rows, int exit)
        {
            var result = Run(["verify", model, "--state", root.FullName], command =>
            {
                if (rows != null)
                    File.WriteAllText(command[Array.IndexOf(command, "-userFile") + 1], rows);
                return 0;
            });
            Assert.AreEqual(exit, result.Exit, result.Error);
        }
    }

    [TestMethod]
    public void NotifierAdviceSeparatesModelViolationsFromFailedChecks()
    {
        SupplyInputs("notifier");
        Write("eng/scripts/tla.py");
        string[] verify = ["verify", "notifier", "--state", root.FullName];
        Assert.AreEqual(1, Run(verify, _ => 12).Exit);
        AssertAdvice("notifier", "Contrary", "[decision] Change upgrade behavior");
        Assert.AreEqual(1, Run(verify, command => command[0] == "dotnet" ? 12 : 0).Exit);
        AssertAdvice("notifier", "Incomplete", "[implement] Change cleanup");

        var drift = Run(verify, _ =>
        {
            Write("eng/scripts/tla.py", "Changed during the check");
            return 12;
        });
        Assert.AreEqual(1, drift.Exit);
        Assert.Contains("Stale:", drift.Error);
        AssertAdvice("notifier", "Incomplete", "continue");
    }

    [TestMethod]
    public void CopilotPromptSkipsUnrelatedAndInvalidEvents()
    {
        foreach (var payload in new[]
        {
            """{"prompt":"Clarify what counts as a change."}""",
            """{"prompt":"May I change the contract?"}""",
            """{"prompt":"Edit the wording of [decision] in this example."}""",
            """{"toolName":"edit","toolArgs":{"prompt":"continue"}}""",
            """{"prompt":"\ud800"}""",
            """{"prompt":"continue""",
        })
        {
            var reply = Run(["copilot-prompt", "options", "--state", root.FullName],
                stdin: payload);
            Assert.AreEqual(0, reply.Exit);
            Assert.IsEmpty(reply.Error);
            Assert.IsEmpty(JsonElement.Parse(reply.Output).EnumerateObject());
        }
    }

    private void AssertAdvice(string journey, string status, string prompt)
    {
        var report = Run(["advise", journey, "--state", root.FullName]);
        Assert.AreEqual(0, report.Exit);
        Assert.StartsWith($"{status}: {journey}.", report.Output);
        var payload = JsonSerializer.Serialize(new { sessionId = "synthetic", cwd = ".", prompt });
        var reply = Run(["copilot-prompt", journey, "--state", root.FullName], stdin: payload);
        Assert.AreEqual(0, reply.Exit);
        Assert.IsEmpty(reply.Error);
        var properties = JsonElement.Parse(reply.Output).EnumerateObject();
        if (status == "Current")
        {
            Assert.IsEmpty(properties);
            return;
        }

        var context = Assert.ContainsSingle(properties);
        Assert.AreEqual("additionalContext", context.Name);
        Assert.AreEqual(report.Output.TrimEnd(), context.Value.GetString());
        Assert.Contains($"verify {journey}", report.Output);
    }

    [TestMethod]
    public void VerifyNotifierReplaysOnlyCompleteInstallationTraces()
    {
        const string model = "src/public/app/coding-agent-notifier/docs/models/Installation";
        const string project = "tests/public/app/coding-agent-notifier/" +
            "Hcoona.CodingAgentNotifier.Tests.csproj";
        const string test = "Hcoona.CodingAgentNotifier.Tests.UserCommandServiceTests." +
            "UpgradeCleansLocalAndRetriesAfterSettingsFailure";
        const string filter = "-p:VSTestTestCaseFilter=FullyQualifiedName=" + test;
        const string results = "-p:ThreeTestResultsDirectory=";
        const string prefix = "InstallationTrace ";
        const string trx = "http://microsoft.com/schemas/VisualStudio/TeamTest/2010";
        SupplyInputs("notifier");
        var before = new
        {
            binary = true,
            legacy = true,
            hook = true,
            extension = true,
            desktop = true,
            server = true,
            edit = false,
            queue = true,
        };
        var failed = before with { desktop = false, edit = true };
        var upgraded = failed with { legacy = false, hook = false, server = false };
        var trace = new
        {
            BeforeUpgrade = before,
            UpgradeFailed = failed,
            Upgraded = upgraded,
            Uninstalled = upgraded with { binary = false, extension = false, queue = false },
        };
        string complete = prefix + JsonSerializer.Serialize(trace);
        Check(null);
        Check("");
        Check("X" + complete[1..]);
        Check(complete, outcome: "Failed");
        Check(complete, testName: test + "Other");
        Check(complete[..^1]);
        JsonObject incomplete = JsonSerializer.SerializeToNode(trace)!.AsObject();
        incomplete["Upgraded"]!["queue"] = "true";
        Check(prefix + incomplete.ToJsonString());
        incomplete["Upgraded"]!.AsObject().Remove("queue");
        Check(prefix + incomplete.ToJsonString());
        incomplete.Remove("Upgraded");
        Check(prefix + incomplete.ToJsonString());

        Check(complete, ["binary", "extension", "edit", "queue"]);
        var lostQueue = trace with { Upgraded = upgraded with { queue = false } };
        Check(prefix + JsonSerializer.Serialize(lostQueue),
            ["binary", "extension", "edit"], replayExit: 12);

        void Check(string? stdout, string[]? upgradedFlags = null, int replayExit = 0,
            string outcome = "Passed", string testName = test)
        {
            var tools = new List<string>();
            string? traces = null;
            var result = Run(["verify", "notifier"], command =>
            {
                tools.Add(command[0]);
                if (command[0] == "dotnet")
                {
                    traces = Assert.ContainsSingle(command.Where(arg =>
                        arg.StartsWith(results, StringComparison.Ordinal)))[results.Length..];
                    Assert.IsTrue(Path.IsPathFullyQualified(traces));
                    Assert.IsTrue(Directory.Exists(traces));
                    Assert.AreSequenceEqual(
                        ["dotnet", "build", project, "-c", "Release", "-t:VSTest",
                            "-p:RestoreLockedMode=true", filter, results + traces], command);
                    if (stdout is not null)
                    {
                        var dir = Directory.CreateDirectory(Path.Combine(traces, "notifier"));
                        File.WriteAllText(Path.Combine(dir.FullName, "result.trx"), $"""
                            <TestRun xmlns="{trx}">
                              <Results>
                                <UnitTestResult testName="{testName}" outcome="{outcome}">
                                  <Output><StdOut>{stdout}</StdOut></Output>
                                </UnitTestResult>
                              </Results>
                            </TestRun>
                            """);
                    }

                    return 0;
                }

                var config = traces is null ? model + ".cfg" : $"{traces}/InstallationReplay.cfg";
                Assert.AreSequenceEqual(
                    ["python", "eng/scripts/tla.py", "tlc", "--timeout-seconds", "90",
                        "-workers", "1", "-fp", "0", "-config", config,
                        model + (traces is null ? ".tla" : "Replay.tla")], command);
                if (traces is null)
                    return 0;

                Assert.IsNotNull(upgradedFlags, "Incomplete evidence reached replay.");
                var lines = File.ReadAllLines(config);
                Assert.HasCount(8, lines);
                Assert.Contains("CONSTANT Fault = \"none\"", lines);
                Assert.Contains("SPECIFICATION ReplaySpec", lines);
                Assert.Contains("PROPERTY Spec Complete", lines);
                Assert.Contains("INVARIANT Matches", lines);
                AssertFlags("BeforeUpgrade",
                    "binary", "legacy", "hook", "extension", "desktop", "server", "queue");
                AssertFlags("UpgradeFailed",
                    "binary", "legacy", "hook", "extension", "server", "edit", "queue");
                AssertFlags("Upgraded", upgradedFlags);
                AssertFlags("Uninstalled", "edit");
                return replayExit;

                void AssertFlags(string checkpoint, params string[] expected)
                {
                    string start = $"CONSTANT {checkpoint} = {{";
                    string line = Assert.ContainsSingle(lines.Where(text =>
                        text.StartsWith(start, StringComparison.Ordinal)));
                    Assert.EndsWith("}", line);
                    CollectionAssert.AreEquivalent(expected.Select(flag => $"\"{flag}\"").ToArray(),
                        line[start.Length..^1].Split(", "), checkpoint);
                }
            });

            Assert.AreSequenceEqual(upgradedFlags is null
                ? ["python", "dotnet"] : ["python", "dotnet", "python"], tools);
            int expectedExit = upgradedFlags is null || replayExit != 0 ? 1 : 0;
            Assert.AreEqual(expectedExit, result.Exit, result.Error);
            if (upgradedFlags is null)
                Assert.Contains("Incomplete:", result.Error);
            if (replayExit != 0)
                Assert.Contains("python exited with 12.", result.Error);
            Assert.IsFalse(Directory.Exists(traces));
        }
    }

    [TestMethod]
    public void VerifyRecoveryRequiresAllAdoptedCasesToPass()
    {
        SupplyInputs("recovery");
        Write(Journeys.Preset, """
            {"checks":[{"key":{"check":"WorkspaceTraceReplay"},
              "operation":{"expectedCases":["normal","missing_guard"]}}]}
            """);
        if (!OperatingSystem.IsLinux())
        {
            var unavailable = Run(["verify", "LA-REQ-011"]);
            Assert.AreEqual(1, unavailable.Exit);
            Assert.IsNotEmpty(unavailable.Error);
            return;
        }

        const string normal = """{"id":"normal","status":"passed"}""";
        const string guard = """{"id":"missing_guard","status":"passed"}""";
        const string failed = """{"id":"missing_guard","status":"failed"}""";
        Check($"[{guard},{normal}]", 0);
        Check($"[{normal}]", 1);
        Check($"[{normal},{normal}]", 1);
        Check($"[{normal},{failed}]", 1);

        void Check(string report, int expectedExit)
        {
            string? traces = null;
            var result = Run(["verify", "LA-REQ-011"], command =>
            {
                Assert.AreEqual("bash", command[0]);
                Assert.Contains(Replay, command);
                traces = command[^1];
                Assert.IsTrue(Path.IsPathFullyQualified(traces));
                File.WriteAllText(Path.Combine(traces, "verification-cases.json"), report);
                return 0;
            });
            Assert.AreEqual(expectedExit, result.Exit, result.Error);
            Assert.IsFalse(Directory.Exists(traces));
        }
    }

    private Journey Lookup(string selector)
    {
        var result = Run(["context", selector]);
        Assert.AreEqual(0, result.Exit, result.Error);
        var json = JsonElement.Parse(result.Output);
        Assert.Contains("docs/engineering/engineering-principles.md",
            json.GetProperty("shared").EnumerateArray().Select(path => path.GetString()));
        var journey = json.GetProperty("journey").Deserialize<Journey>(JsonSerializerOptions.Web)!;
        Assert.IsNotEmpty(journey.Question);
        Assert.IsNotEmpty(journey.Limit);
        return journey;
    }

    private void Seed(IsolatedGit git)
    {
        git.Run("init", "--quiet", "--template=", "--initial-branch=candidate");
        Write(Contract, "Overwrite before notifying.\n");
        Write(Source, "Overwrite(); Notify();\n");
        Write(Witness, "The callback observes [20, 30].\n");
        git.Run("add", "--", Contract, Source, Witness);
        git.Run("commit", "-qm", "Accepted overflow behavior");
    }

    private void SupplyInputs(string selector, string? omit = null)
    {
        foreach (var input in Lookup(selector).Inputs)
        {
            var file = input.Path.Split('#')[0];
            if (file != omit)
                Write(file);
        }
    }

    private void Write(string relative, string text = "")
    {
        var file = Path.Combine(root.FullName, relative);
        Directory.CreateDirectory(Path.GetDirectoryName(file)!);
        File.WriteAllText(file, text);
    }

    private List<string[]> Verify(string selector)
    {
        var checks = new List<string[]>();
        var result = Run(["verify", selector], command =>
        {
            checks.Add(command);
            return 0;
        });
        Assert.AreEqual(0, result.Exit, result.Error);
        Assert.IsEmpty(result.Output);
        return checks;
    }

    private (int Exit, string Output, string Error) Run(
        string[] args, Func<string[], int>? execute = null, string stdin = "")
    {
        using var input = new StringReader(stdin);
        using var output = new StringWriter();
        using var error = new StringWriter();
        var exit = Program.Run(args, root.FullName, output, error, command =>
        {
            if (execute is null)
                Assert.Fail($"Unexpected check: {string.Join(' ', command)}");
            return execute(command);
        }, input);
        return (exit, output.ToString(), error.ToString());
    }

    public void Dispose()
    {
        if (OperatingSystem.IsWindows())
        {
            foreach (var file in root.EnumerateFiles("*", SearchOption.AllDirectories))
                file.IsReadOnly = false;
        }
        root.Delete(recursive: true);
    }
}
