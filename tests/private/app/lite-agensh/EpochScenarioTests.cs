using System.Text.Json.Nodes;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Time.Testing;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace LiteAgensh.Tests;

[TestClass]
public sealed class EpochScenarioTests
{
    private static readonly string[] ExpectedPeerOrder = ["worker1", "worker2"];

    private static readonly TimeSpan TestTimeout = TimeSpan.FromSeconds(20);

    [TestMethod]
    public async Task AllowanceCrossingCommitsOnlyCompletingPeerCursorsAndFencesBoth()
    {
        using var fixture = new V2RunFixture();
        await fixture.PrepareAsync("runAiCreditAllowance: 30\n").ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        var first = new ControlledPeer("first");
        var second = new ControlledPeer("second", aborted: 12);
        var peers = new ControlledPeers((name, _) => name == "worker1" ? first : second);
        var controller = new EpochController(run, peers, new NoChecks());
        using var cancellation = new CancellationTokenSource();
        var epoch = controller.RunAsync(cancellation.Token);
        try
        {
            await Task.WhenAll(first.Started.Task, second.Started.Task)
                .WaitAsync(TestTimeout)
                .ConfigureAwait(false);
            var firstToken = await first.Bound.Task.ConfigureAwait(false);
            var secondToken = await second.Bound.Task.ConfigureAwait(false);
            var posted = await fixture
                .ToolAsync(
                    "message_post",
                    new
                    {
                        to = "worker1",
                        body = "Read before completing",
                        urgent = true,
                    }
                )
                .ConfigureAwait(false);
            Assert.IsTrue(posted.Ok, posted.Message);
            var deliverySeq = (long)
                fixture.Scalar("SELECT seq FROM causal_log WHERE kind = 'message'")!;
            var collaboration = new Collaboration(run);
            var reply = collaboration.Call("worker1", firstToken, "org_status", new JsonObject());
            Assert.IsTrue(
                reply["immediate"]!
                    .AsArray()
                    .Any(row => row!["seq"]!.GetValue<long>() == deliverySeq)
            );
            var secondBaseBefore = fixture.Scalar(
                "SELECT base_cursor FROM peers WHERE peer = 'worker2'"
            );
            var secondImmediateBefore = fixture.Scalar(
                "SELECT imm_cursor FROM peers WHERE peer = 'worker2'"
            );

            var firstSnapshot = (long)
                fixture.Scalar("SELECT turn_snap FROM peers WHERE peer = 'worker1'")!;
            Assert.IsGreaterThan(0L, firstSnapshot);
            Assert.IsLessThan(deliverySeq, firstSnapshot);

            first.Completion.SetResult(30_000_000_000L);
            await epoch.WaitAsync(TestTimeout).ConfigureAwait(false);

            Assert.AreEqual(
                "30000000012",
                fixture.Scalar("SELECT value FROM meta WHERE key = 'meter'")
            );
            Assert.AreEqual(
                firstSnapshot,
                fixture.Scalar("SELECT base_cursor FROM peers WHERE peer = 'worker1'")
            );
            Assert.AreEqual(
                deliverySeq,
                fixture.Scalar("SELECT imm_cursor FROM peers WHERE peer = 'worker1'")
            );
            Assert.AreEqual(
                0L,
                fixture.Scalar("SELECT needs_bootstrap FROM peers WHERE peer = 'worker1'")
            );
            Assert.AreEqual(
                secondBaseBefore,
                fixture.Scalar("SELECT base_cursor FROM peers WHERE peer = 'worker2'")
            );
            Assert.AreEqual(
                secondImmediateBefore,
                fixture.Scalar("SELECT imm_cursor FROM peers WHERE peer = 'worker2'")
            );
            Assert.AreEqual(
                1L,
                fixture.Scalar("SELECT needs_bootstrap FROM peers WHERE peer = 'worker2'")
            );
            Assert.AreEqual(
                -firstToken,
                fixture.Scalar("SELECT chan_token FROM peers WHERE peer = 'worker1'")
            );
            Assert.AreEqual(
                -secondToken,
                fixture.Scalar("SELECT chan_token FROM peers WHERE peer = 'worker2'")
            );
            Assert.AreEqual(
                "Quiescent",
                fixture.Scalar("SELECT phase FROM epochs ORDER BY epoch DESC LIMIT 1")
            );
            Assert.AreEqual(
                0L,
                fixture.Scalar("SELECT COUNT(*) FROM effect_scopes WHERE state <> 'Stopped'")
            );
        }
        finally
        {
            await cancellation.CancelAsync().ConfigureAwait(false);
            await epoch.WaitAsync(TestTimeout).ConfigureAwait(false);
        }
    }

    [TestMethod]
    [DataRow(4L, 14L, DisplayName = "Regressing base cursor")]
    [DataRow(8L, 9L, DisplayName = "Regressing immediate cursor")]
    public async Task RegressingCursorRollsBackCompletedTurnAndCharge(long snapshot, long delivered)
    {
        using var fixture = new V2RunFixture();
        await fixture.PrepareAsync("workerCount: 1\n").ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        var state = new EpochState(run);
        state.Activate();
        const string session = "fixture-session";
        const long channel = 4;
        run.Store.Write(db =>
        {
            db.Execute(
                """
                UPDATE peers SET chan_token=$1,saved_session_id=$2,base_cursor=5,imm_cursor=10,
                    turn_snap=$3,inflight_imm=$4 WHERE peer='worker1'
                """,
                channel,
                session,
                snapshot,
                delivered
            );
            db.Execute(
                """
                INSERT INTO session_meters
                    (session_id,peer,sdk_identity,cumulative_nano_aiu,exec_state)
                VALUES($1,'worker1','fixture-sdk',10,'Running')
                """,
                session
            );
            db.SetMeta("meter", "10");
        });

        var turn = new EpochState.Turn(session, channel, "");
        var failure = Assert.ThrowsExactly<SqliteException>(() =>
            state.Complete("worker1", turn, 25, acknowledged: true)
        );
        const int sqliteConstraintCheck = 275;
        Assert.AreEqual(sqliteConstraintCheck, failure.SqliteExtendedErrorCode);
        Assert.AreEqual("10", fixture.Scalar("SELECT value FROM meta WHERE key='meter'"));
        Assert.AreEqual(10L, fixture.Scalar("SELECT cumulative_nano_aiu FROM session_meters"));
        Assert.AreEqual("Running", fixture.Scalar("SELECT exec_state FROM session_meters"));
        Assert.AreEqual(5L, fixture.Scalar("SELECT base_cursor FROM peers"));
        Assert.AreEqual(10L, fixture.Scalar("SELECT imm_cursor FROM peers"));
        Assert.AreEqual(snapshot, fixture.Scalar("SELECT turn_snap FROM peers"));
        Assert.AreEqual(delivered, fixture.Scalar("SELECT inflight_imm FROM peers"));
        Assert.AreEqual(1L, fixture.Scalar("SELECT needs_bootstrap FROM peers"));
    }

    [TestMethod]
    [DataRow(true, DisplayName = "Qualified original session reading")]
    [DataRow(false, DisplayName = "Unknown original session reading")]
    public async Task InterruptedTurnCanOnlyBeAccountedFromQualifiedOriginalSession(bool available)
    {
        using var fixture = new V2RunFixture();
        await fixture.PrepareAsync("workerCount: 1\n").ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        var now = DateTimeOffset.UtcNow;
        run.Store.Write(db =>
        {
            db.Execute(
                """
                UPDATE epochs SET phase = 'Open', started_at = $1, deadline_at = $2
                WHERE epoch = (SELECT MAX(epoch) FROM epochs)
                """,
                now.ToUnixTimeMilliseconds(),
                now.AddMinutes(30).ToUnixTimeMilliseconds()
            );
            db.Execute(
                """
                UPDATE peers SET chan_token = 4, turn_snap = 6, inflight_imm = 8,
                    saved_session_id = 'original' WHERE peer = 'worker1'
                """
            );
            db.Execute(
                """
                INSERT INTO session_meters(session_id, peer, sdk_identity,
                cumulative_nano_aiu, exec_state)
                VALUES('original', 'worker1', 'fixture-sdk', 10, 'Running')
                """
            );
            db.SetMeta("meter", "10");
        });
        var recoveredPeer = new ControlledPeer(
            "original",
            settled: available ? 25 : null,
            aborted: 25
        );
        var peers = new ControlledPeers((_, _) => recoveredPeer);
        var controller = new EpochController(run, peers, new NoChecks());
        using var cancellation = new CancellationTokenSource();
        var epoch = controller.RunAsync(cancellation.Token);
        try
        {
            if (available)
            {
                await recoveredPeer.Started.Task.WaitAsync(TestTimeout).ConfigureAwait(false);
                Assert.AreEqual(5L, await recoveredPeer.Bound.Task.ConfigureAwait(false));
                Assert.AreEqual("25", fixture.Scalar("SELECT value FROM meta WHERE key = 'meter'"));
                var pause = await fixture.CommandAsync("pause").ConfigureAwait(false);
                Assert.IsTrue(pause.Ok, pause.Message);
            }

            await epoch.WaitAsync(TestTimeout).ConfigureAwait(false);
            Assert.AreEqual(("worker1", "original"), peers.Opened.Single());
            Assert.AreEqual(
                0L,
                fixture.Scalar("SELECT base_cursor FROM peers WHERE peer = 'worker1'")
            );
            Assert.AreEqual(
                0L,
                fixture.Scalar("SELECT imm_cursor FROM peers WHERE peer = 'worker1'")
            );
            Assert.AreEqual(
                1L,
                fixture.Scalar("SELECT needs_bootstrap FROM peers WHERE peer = 'worker1'")
            );
            Assert.AreEqual(
                available ? "25" : "-1",
                fixture.Scalar("SELECT value FROM meta WHERE key = 'meter'")
            );
            Assert.AreEqual(
                available ? "Idle" : "Unmeasured",
                fixture.Scalar(
                    "SELECT exec_state FROM session_meters WHERE session_id = 'original'"
                )
            );
            Assert.AreEqual(
                available ? "Paused" : "FaultedClosed",
                fixture.Scalar("SELECT stop_reason FROM epochs ORDER BY epoch DESC LIMIT 1")
            );
            if (!available)
            {
                Assert.IsFalse(recoveredPeer.Bound.Task.IsCompleted);
                Assert.IsFalse(recoveredPeer.Started.Task.IsCompleted);
            }
        }
        finally
        {
            await cancellation.CancelAsync().ConfigureAwait(false);
            await epoch.WaitAsync(TestTimeout).ConfigureAwait(false);
        }
    }

    [TestMethod]
    public async Task RampAdmitsPeersAtIntervalsAndIdlePeerWakesWithoutAnEvent()
    {
        using var fixture = new V2RunFixture();
        await fixture
            .PrepareAsync("workerStartIntervalSeconds: 30\nidleWakeSeconds: 60\n")
            .ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var clock = new FakeTimeProvider(DateTimeOffset.UtcNow);
        var run = RunContext.Open(fixture.State, clock);
        var first = new ControlledPeer("first", aborted: 5);
        var second = new ControlledPeer("second");
        var peers = new ControlledPeers((name, _) => name == "worker1" ? first : second);
        var controller = new EpochController(run, peers, new NoChecks());
        using var cancellation = new CancellationTokenSource();
        var epoch = controller.RunAsync(cancellation.Token);
        try
        {
            await first.Started.Task.WaitAsync(TestTimeout).ConfigureAwait(false);
            Assert.AreEqual(("worker1", (string?)null), peers.Opened.Single());
            Assert.IsFalse(second.Bound.Task.IsCompleted);
            first.Completion.SetResult(5);

            clock.Advance(TimeSpan.FromSeconds(30));
            await second.Started.Task.WaitAsync(TestTimeout).ConfigureAwait(false);

            Assert.IsFalse(first.FollowUp.Task.IsCompleted);
            Assert.AreEqual("5", fixture.Scalar("SELECT value FROM meta WHERE key = 'meter'"));
            Assert.AreEqual(
                1L,
                fixture.Scalar("SELECT base_cursor FROM peers WHERE peer = 'worker1'")
            );
            clock.Advance(TimeSpan.FromSeconds(60));

            var prompt = await first.FollowUp.Task.WaitAsync(TestTimeout).ConfigureAwait(false);
            StringAssert.Contains(prompt, "New events: []");
            Assert.AreEqual(
                await first.Bound.Task.ConfigureAwait(false),
                fixture.Scalar("SELECT chan_token FROM peers WHERE peer = 'worker1'")
            );
            CollectionAssert.AreEqual(
                ExpectedPeerOrder,
                peers.Opened.Select(row => row.Peer).ToArray()
            );

            var pause = await fixture.CommandAsync("pause").ConfigureAwait(false);
            Assert.IsTrue(pause.Ok, pause.Message);
            await epoch.WaitAsync(TestTimeout).ConfigureAwait(false);
            Assert.AreEqual("5", fixture.Scalar("SELECT value FROM meta WHERE key = 'meter'"));
        }
        finally
        {
            await cancellation.CancelAsync().ConfigureAwait(false);
            await epoch.WaitAsync(TestTimeout).ConfigureAwait(false);
        }
    }

    [TestMethod]
    public async Task PreflightOpensSeparateUnboundSessionsWithoutDispatchOrMeterWrites()
    {
        using var fixture = new V2RunFixture();
        await fixture.PrepareAsync().ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        var first = new ControlledPeer("probe-first");
        var second = new ControlledPeer("probe-second");
        var peers = new ControlledPeers((name, _) => name == "worker1" ? first : second);
        var controller = new EpochController(run, peers, new NoChecks());

        var result = await controller
            .PreflightAsync(default)
            .WaitAsync(TestTimeout)
            .ConfigureAwait(false);

        Assert.AreEqual("fixture-runtime", result["runtimeVersion"]!.GetValue<string>());
        Assert.AreEqual(run.BaseCommit, result["targetOid"]!.GetValue<string>());
        CollectionAssert.AreEqual(
            ExpectedPeerOrder,
            peers.Opened.Select(row => row.Peer).ToArray()
        );
        Assert.IsFalse(first.Bound.Task.IsCompleted);
        Assert.IsFalse(second.Bound.Task.IsCompleted);
        Assert.IsFalse(first.Started.Task.IsCompleted);
        Assert.IsFalse(second.Started.Task.IsCompleted);
        Assert.AreEqual(
            0L,
            fixture.Scalar("SELECT COUNT(*) FROM peers WHERE saved_session_id IS NOT NULL")
        );
        Assert.AreEqual(0L, fixture.Scalar("SELECT COUNT(*) FROM session_meters"));
        Assert.AreEqual(
            "Idle",
            fixture.Scalar("SELECT phase FROM epochs ORDER BY epoch DESC LIMIT 1")
        );
        Assert.AreEqual("0", fixture.Scalar("SELECT value FROM meta WHERE key = 'meter'"));
        Assert.AreEqual(
            0L,
            fixture.Scalar("SELECT COUNT(*) FROM effect_scopes WHERE state <> 'Stopped'")
        );
    }

    [TestMethod]
    public async Task PausedContinuationRotatesChannelBootstrapsAndKeepsDeadline()
    {
        using var fixture = new V2RunFixture();
        await fixture.PrepareAsync("workerCount: 1\n").ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        var now = DateTimeOffset.UtcNow;
        var deadline = now.AddMinutes(5).ToUnixTimeMilliseconds();
        run.Store.Write(db =>
        {
            db.Execute(
                """
                UPDATE epochs SET phase = 'Quiescent', stop_reason = 'Paused', started_at =
                $1, deadline_at = $2, ended_at = $3
                """,
                now.AddMinutes(-1).ToUnixTimeMilliseconds(),
                deadline,
                now.ToUnixTimeMilliseconds()
            );
            db.Execute(
                """
                UPDATE peers SET chan_token = -7, needs_bootstrap = 0, saved_session_id =
                'paused-session'
                WHERE peer = 'worker1'
                """
            );
            db.Execute(
                """
                INSERT INTO session_meters(session_id, peer, sdk_identity,
                cumulative_nano_aiu, exec_state)
                VALUES('paused-session', 'worker1', 'fixture-sdk', 11, 'Idle')
                """
            );
            db.SetMeta("meter", "11");
        });
        var resumed = new ControlledPeer("paused-session", settled: 11, aborted: 11);
        var peers = new ControlledPeers((_, _) => resumed);
        var controller = new EpochController(run, peers, new NoChecks());
        using var cancellation = new CancellationTokenSource();
        var epoch = controller.RunAsync(cancellation.Token);
        try
        {
            var prompt = await resumed.Started.Task.WaitAsync(TestTimeout).ConfigureAwait(false);
            Assert.AreEqual(("worker1", "paused-session"), peers.Opened.Single());
            Assert.AreEqual(8L, await resumed.Bound.Task.ConfigureAwait(false));
            Assert.AreEqual(
                1L,
                fixture.Scalar("SELECT needs_bootstrap FROM peers WHERE peer = 'worker1'")
            );
            Assert.AreEqual(
                deadline,
                fixture.Scalar("SELECT deadline_at FROM epochs ORDER BY epoch DESC LIMIT 1")
            );
            StringAssert.Contains(prompt, "Preserve the operator checkout.");

            var closed = await fixture
                .ToolAsync("task_mutate", new { action = "close", id = 1 })
                .ConfigureAwait(false);
            Assert.IsTrue(closed.Ok, closed.Message);
            await epoch.WaitAsync(TestTimeout).ConfigureAwait(false);

            Assert.AreEqual(
                "GoalConverged",
                fixture.Scalar("SELECT stop_reason FROM epochs ORDER BY epoch DESC LIMIT 1")
            );
            Assert.AreEqual("closed", fixture.Scalar("SELECT state FROM tasks WHERE id = 1"));
            Assert.AreEqual(
                1L,
                fixture.Scalar(
                    "SELECT COUNT(*) FROM control_signals WHERE reason = 'GoalConverged' AND "
                        + "consumed_at IS NOT NULL"
                )
            );
            Assert.AreEqual("11", fixture.Scalar("SELECT value FROM meta WHERE key = 'meter'"));
        }
        finally
        {
            await cancellation.CancelAsync().ConfigureAwait(false);
            await epoch.WaitAsync(TestTimeout).ConfigureAwait(false);
        }
    }
}
