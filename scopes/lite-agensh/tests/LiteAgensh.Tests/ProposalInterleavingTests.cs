using System.Diagnostics;
using System.Globalization;
using System.IO.Pipes;
using System.Text;
using System.Text.Json.Nodes;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace LiteAgensh.Tests;

[TestClass]
public sealed class ProposalInterleavingTests
{
    private const string ChildState = "LITE_V2_TEST_CHILD_STATE";
    private const string ChildMode = "LITE_V2_TEST_CHILD_MODE";
    private static readonly TimeSpan Deadline = TimeSpan.FromSeconds(30);

    [TestMethod]
    [OSCondition(OperatingSystems.Linux)]
    [DataRow(true, DisplayName = "Proposal head moves during diff")]
    [DataRow(false, DisplayName = "Target ref moves during diff")]
    public async Task ProposalDetailKeepsImmutableLabelsOrRejectsWithoutDelivery(bool replaceHead)
    {
        if (Environment.GetEnvironmentVariable(ChildMode) == "diff")
        {
            if (replaceHead)
            {
                await RunDiffReaderAsync().ConfigureAwait(false);
            }
            return;
        }

        using var fixture = new V2RunFixture();
        var run = await InitializeAsync(fixture).ConfigureAwait(false);
        var peer = run.PeerPath("worker1");
        var firstHead = await ProposalRecoveryTests
            .CommitFileAsync(fixture, peer, "first.txt")
            .ConfigureAwait(false);
        var tools = new Collaboration(run);
        tools.Call(
            "worker1",
            1,
            "proposal_mutate",
            new JsonObject { ["action"] = "open", ["title"] = "First version" }
        );
        var immediate = run.Store.Write(db =>
            CausalLog.Append(
                db,
                "owner",
                "message",
                "Pending delivery",
                target: "worker2",
                immediate: true
            )
        );
        var realGit = ResolveGit();
        var shim = Path.Combine(fixture.State, "fixture-path");
        Directory.CreateDirectory(shim);
        var script = Path.Combine(shim, "git");
        await File.WriteAllTextAsync(
                script,
                """
                #!/bin/sh
                if [ "$3" = diff ]; then
                  touch "$LITE_V2_TEST_CHILD_STATE/diff-entered"
                  while [ ! -f "$LITE_V2_TEST_CHILD_STATE/diff-release" ]; do sleep 0.01; done
                fi
                exec "$LITE_V2_TEST_REAL_GIT" "$@"
                """
            )
            .ConfigureAwait(false);
        if (!OperatingSystem.IsWindows())
        {
            File.SetUnixFileMode(
                script,
                UnixFileMode.UserRead | UnixFileMode.UserWrite | UnixFileMode.UserExecute
            );
        }

        var childStart = StartInfo(
            fixture,
            nameof(ProposalDetailKeepsImmutableLabelsOrRejectsWithoutDelivery),
            "diff"
        );
        childStart.Environment["PATH"] = shim + Path.PathSeparator + childStart.Environment["PATH"];
        childStart.Environment["LITE_V2_TEST_REAL_GIT"] = realGit;
        using var child = Process.Start(childStart)
            ?? throw new InvalidOperationException("Could not start diff fixture.");
        var output = child.StandardOutput.ReadToEndAsync();
        var error = child.StandardError.ReadToEndAsync();
        using var timeout = new CancellationTokenSource(Deadline);
        var entered = Path.Combine(fixture.State, "diff-entered");
        var release = Path.Combine(fixture.State, "diff-release");
        try
        {
            await WaitForPathAsync(entered, expected: true, timeout.Token).ConfigureAwait(false);
            if (replaceHead)
            {
                var secondHead = await ProposalRecoveryTests
                    .CommitFileAsync(fixture, peer, "second.txt")
                    .ConfigureAwait(false);
                tools.Call(
                    "worker1",
                    1,
                    "proposal_mutate",
                    new JsonObject
                    {
                        ["action"] = "update",
                        ["id"] = 1,
                        ["head"] = secondHead,
                    }
                );
            }
            else
            {
                await fixture.GitAsync("switch", "--create", "operator").ConfigureAwait(false);
                var nextTarget = await ProposalRecoveryTests
                    .CommitFileAsync(fixture, fixture.Repository, "operator.txt")
                    .ConfigureAwait(false);
                await fixture
                    .GitAsync("update-ref", run.TargetRef, nextTarget, run.BaseCommit)
                    .ConfigureAwait(false);
            }

            await File.WriteAllTextAsync(release, "", timeout.Token).ConfigureAwait(false);
            await child.WaitForExitAsync(timeout.Token).ConfigureAwait(false);
            var diagnostic = await output.ConfigureAwait(false) + await error.ConfigureAwait(false);
            Assert.AreEqual(0, child.ExitCode, diagnostic);
            var returned = JsonNode.Parse(
                await File.ReadAllTextAsync(
                        Path.Combine(fixture.State, "diff-result.json"),
                        timeout.Token
                    )
                    .ConfigureAwait(false)
            )!;
            if (replaceHead)
            {
                Assert.AreEqual("stale", returned["code"]!.GetValue<string>());
                Assert.AreEqual(
                    0L,
                    fixture.Scalar("SELECT inflight_imm FROM peers WHERE peer = 'worker2'")
                );
            }
            else
            {
                var payload = returned["payload"]!;
                var proposal = payload["result"]!;
                var diff = proposal["diff"]!;
                Assert.AreEqual(firstHead, proposal["headOid"]!.GetValue<string>());
                Assert.AreEqual(firstHead, diff["headOid"]!.GetValue<string>());
                Assert.AreEqual(run.BaseCommit, diff["targetOid"]!.GetValue<string>());
                Assert.AreEqual(run.BaseCommit, diff["baseOid"]!.GetValue<string>());
                var expected = await fixture
                    .GitAsync(
                        "diff",
                        "--no-ext-diff",
                        "--no-textconv",
                        run.BaseCommit,
                        firstHead,
                        "--"
                    )
                    .ConfigureAwait(false);
                Assert.AreEqual(expected, diff["patch"]!.GetValue<string>().Trim());
                Assert.AreEqual(
                    immediate,
                    payload["immediate"]!.AsArray().Single()!["seq"]!.GetValue<long>()
                );
                Assert.AreEqual(
                    immediate,
                    fixture.Scalar("SELECT inflight_imm FROM peers WHERE peer = 'worker2'")
                );
            }
        }
        finally
        {
            await KillAsync(child, entireTree: true).ConfigureAwait(false);
        }
    }

    [TestMethod]
    [DataRow(false, DisplayName = "Fenced caller disconnects during coordinator guard")]
    [DataRow(true, DisplayName = "Coordinator exits after Git prepare")]
    public async Task PreparedGuardReleasesAndFencedForwardDoesNotCommit(bool terminateCoordinator)
    {
        if (Environment.GetEnvironmentVariable(ChildMode) == "coordinator")
        {
            var state = Environment.GetEnvironmentVariable(ChildState)!;
            await using var server = new CoordinatorPipe(RunContext.Open(state));
            var serving = server.Start();
            if (serving.IsCompleted)
                await serving.ConfigureAwait(false);
            await File.WriteAllTextAsync(Path.Combine(state, "coordinator-ready"), "")
                .ConfigureAwait(false);
            await serving.ConfigureAwait(false);
            return;
        }

        using var fixture = new V2RunFixture();
        var run = await InitializeAsync(fixture).ConfigureAwait(false);
        var peerRef = $"refs/heads/{run.PeerBranch("worker1")}";
        var head = await ProposalRecoveryTests
            .CommitFileAsync(fixture, run.PeerPath("worker1"), "new.txt")
            .ConfigureAwait(false);
        var baseline = fixture.Scalar("SELECT COUNT(*) FROM causal_log");
        var git = new GitWorkspace(fixture.Repository);
        using var child = Process.Start(
            StartInfo(
                fixture,
                nameof(PreparedGuardReleasesAndFencedForwardDoesNotCommit),
                "coordinator"
            )
        ) ?? throw new InvalidOperationException("Could not start coordinator fixture.");
        var output = child.StandardOutput.ReadToEndAsync();
        var error = child.StandardError.ReadToEndAsync();
        using var timeout = new CancellationTokenSource(Deadline);
        try
        {
            await WaitForPathAsync(
                    Path.Combine(fixture.State, "coordinator-ready"),
                    expected: true,
                    timeout.Token,
                    child
                )
                .ConfigureAwait(false);
            using var database = fixture.OpenDatabase(
                Microsoft.Data.Sqlite.SqliteOpenMode.ReadWrite
            );
            using var barrier = database.BeginTransaction(deferred: false);
            using var address = LocalPipeName.Coordinator(run);
            await using var pipe = new NamedPipeClientStream(
                ".",
                OperatingSystem.IsWindows() ? "lite-agensh-" + run.Id : address.Name,
                PipeDirection.InOut,
                PipeOptions.Asynchronous | PipeOptions.CurrentUserOnly
            );
            await pipe.ConnectAsync(timeout.Token).ConfigureAwait(false);
            await using (
                var writer = new StreamWriter(pipe, new UTF8Encoding(false), leaveOpen: true)
                {
                    AutoFlush = true,
                }
            )
            {
                await writer
                    .WriteLineAsync(
                        ("{\"actor\":\"worker1\",\"channel\":1,\"name\":\"propos"
                            + "al_mutate\",\"input\":{\"action\":\"open\",\"title\":\""
                            + "Fenced proposal\"}}").AsMemory(),
                        timeout.Token
                    )
                    .ConfigureAwait(false);
            }
            var preparedLock = Path.Combine(fixture.Repository, ".git", peerRef + ".lock");
            await WaitForPathAsync(preparedLock, expected: true, timeout.Token)
                .ConfigureAwait(false);

            if (terminateCoordinator)
            {
                await KillAsync(child, entireTree: false).ConfigureAwait(false);
                barrier.Rollback();
            }
            else
            {
                using var fence = database.CreateCommand();
                fence.Transaction = barrier;
                fence.CommandText =
                    "UPDATE peers SET chan_token = -1, turn_snap = -1 WHERE peer = 'worker1'";
                fence.ExecuteNonQuery();
                pipe.Close();
                barrier.Commit();
            }

            await WaitForPathAsync(preparedLock, expected: false, timeout.Token)
                .ConfigureAwait(false);
            using var reacquired = git.Guard((peerRef, head), (run.TargetRef, run.BaseCommit));
            Assert.AreEqual(0L, fixture.Scalar("SELECT COUNT(*) FROM proposals"));
            Assert.AreEqual(baseline, fixture.Scalar("SELECT COUNT(*) FROM causal_log"));
            Assert.AreEqual(head, git.ResolvePeer(run, "worker1"));
            Assert.AreEqual(run.BaseCommit, git.ResolveTarget(run));
        }
        finally
        {
            await KillAsync(child, entireTree: true).ConfigureAwait(false);
            await Task.WhenAll(output, error).ConfigureAwait(false);
        }
    }

    private static async Task<RunContext> InitializeAsync(V2RunFixture fixture)
    {
        await fixture.PrepareAsync().ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        run.Store.Write(db =>
        {
            db.Execute("UPDATE epochs SET phase = 'Open'");
            db.Execute("UPDATE peers SET chan_token = 1, turn_snap = 0");
        });
        return run;
    }

    private static async Task RunDiffReaderAsync()
    {
        var state = Environment.GetEnvironmentVariable(ChildState)!;
        var tools = new Collaboration(RunContext.Open(state));
        JsonObject result;
        try
        {
            var payload = tools.Call("worker2", 1, "proposal_query", new JsonObject { ["id"] = 1 });
            result = new() { ["payload"] = payload };
        }
        catch (RunError error)
        {
            result = new() { ["code"] = error.Code };
        }

        await File.WriteAllTextAsync(Path.Combine(state, "diff-result.json"), result.ToJsonString())
            .ConfigureAwait(false);
    }

    private static ProcessStartInfo StartInfo(V2RunFixture fixture, string method, string mode)
    {
        var start = new ProcessStartInfo("dotnet")
        {
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            UseShellExecute = false,
        };
        start.ArgumentList.Add(typeof(ProposalInterleavingTests).Assembly.Location);
        start.ArgumentList.Add("--filter");
        start.ArgumentList.Add(
            $"FullyQualifiedName={typeof(ProposalInterleavingTests).FullName}.{method}"
        );
        start.ArgumentList.Add("--exit-on-process-exit");
        start.ArgumentList.Add(Environment.ProcessId.ToString(CultureInfo.InvariantCulture));
        start.ArgumentList.Add("--results-directory");
        start.ArgumentList.Add(Path.Combine(fixture.State, "child-results"));
        start.Environment[ChildMode] = mode;
        start.Environment[ChildState] = fixture.State;
        return start;
    }

    private static string ResolveGit()
    {
        var paths = Environment.GetEnvironmentVariable("PATH")!.Split(Path.PathSeparator);
        return paths.Select(path => Path.Combine(path, "git")).First(File.Exists);
    }

    private static async Task WaitForPathAsync(
        string path,
        bool expected,
        CancellationToken token,
        Process? producer = null
    )
    {
        while (File.Exists(path) != expected)
        {
            if (producer is { HasExited: true })
                throw new InvalidOperationException("The coordinator exited before readiness.");
            await Task.Delay(10, token).ConfigureAwait(false);
        }
    }

    private static async Task KillAsync(Process process, bool entireTree)
    {
        if (!process.HasExited)
        {
            process.Kill(entireTree);
            await process.WaitForExitAsync().WaitAsync(Deadline).ConfigureAwait(false);
        }
    }
}
