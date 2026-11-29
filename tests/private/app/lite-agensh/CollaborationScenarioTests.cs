using System.Text.Json.Nodes;
using Microsoft.Extensions.Time.Testing;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace LiteAgensh.Tests;

[TestClass]
public sealed class CollaborationScenarioTests
{
    private static readonly string[] ExpectedExpandedDetails = ["blue channel", "green channel"];
    private static readonly long[] ExpectedReplacementFlags = [1L, 0L];

    private static readonly TimeSpan TestTimeout = TimeSpan.FromSeconds(20);

    [TestMethod]
    public async Task CompetingClaimsAndDirectedNotificationsSurviveAbortWithoutAcknowledgment()
    {
        using var fixture = new V2RunFixture();
        await fixture.PrepareAsync().ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var clock = new FakeTimeProvider(DateTimeOffset.UtcNow);
        var run = RunContext.Open(fixture.State);
        var first = new ControlledPeer("session-1", aborted: 8);
        var second = new ControlledPeer("session-2", aborted: 13);
        var peers = new ControlledPeers((peer, _) => peer == "worker1" ? first : second);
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
            var collaboration = new Collaboration(RunContext.Open(fixture.State, clock));
            var initialBaseCursor = (long)
                fixture.Scalar("SELECT base_cursor FROM peers WHERE peer = 'worker1'")!;
            var initialImmediateCursor = (long)
                fixture.Scalar("SELECT imm_cursor FROM peers WHERE peer = 'worker1'")!;

            var task = await fixture
                .ToolAsync("task_mutate", new { action = "create", title = "Publish results" })
                .ConfigureAwait(false);
            Assert.IsTrue(task.Ok, task.Message);
            var taskId = (long)
                fixture.Scalar("SELECT id FROM tasks WHERE title = 'Publish results'")!;
            var label = $"task:{taskId}";
            await Task.WhenAll(
                    Task.Run(() =>
                        collaboration.Call(
                            "worker1",
                            firstToken,
                            "context_publish",
                            Claim(label, 1)
                        )
                    ),
                    Task.Run(() =>
                        collaboration.Call(
                            "worker2",
                            secondToken,
                            "context_publish",
                            Claim(label, 60)
                        )
                    )
                )
                .ConfigureAwait(false);

            Assert.AreEqual(
                2L,
                fixture.Scalar(
                    "SELECT COUNT(*) FROM causal_log WHERE kind = 'CLAIM' AND dedup_key IS NULL"
                )
            );
            var selector = new JsonObject { ["id"] = taskId };
            var query = collaboration.Call("owner", null, "task_query", selector);
            Assert.AreEqual(2, query["result"]!["claimants"]!.AsArray().Count);

            clock.Advance(TimeSpan.FromSeconds(1));
            query = collaboration.Call("owner", null, "task_query", selector);
            var remaining = query["result"]!["claimants"]!.AsArray().Single();
            Assert.AreEqual("worker2", remaining!["author"]!.GetValue<string>());
            Assert.AreEqual(
                2L,
                fixture.Scalar("SELECT COUNT(*) FROM causal_log WHERE kind = 'CLAIM'")
            );

            collaboration.Call(
                "worker2",
                secondToken,
                "message_post",
                new JsonObject
                {
                    ["to"] = "worker1",
                    ["body"] = "urgent and private",
                    ["urgent"] = true,
                }
            );
            var directSeq = (long)
                fixture.Scalar(
                    "SELECT seq FROM causal_log WHERE kind = 'message' AND target = 'worker1'"
                )!;
            var toRecipient = collaboration.Call(
                "worker1",
                firstToken,
                "org_status",
                new JsonObject()
            );
            var toSender = collaboration.Call(
                "worker2",
                secondToken,
                "org_status",
                new JsonObject()
            );
            Assert.IsTrue(ContainsSequence(toRecipient, directSeq));
            Assert.IsFalse(ContainsSequence(toSender, directSeq));
            Assert.IsFalse(
                ContainsSequence(
                    collaboration.Call("worker1", firstToken, "org_status", new JsonObject()),
                    directSeq
                )
            );

            var race = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
            var update = Task.Run(async () =>
            {
                await race.Task.ConfigureAwait(false);
                try
                {
                    collaboration.Call(
                        "worker1",
                        firstToken,
                        "task_mutate",
                        new JsonObject
                        {
                            ["action"] = "update",
                            ["id"] = taskId,
                            ["title"] = "Publish updated results",
                        }
                    );
                    return true;
                }
                catch (RunError error) when (error.Code is "stale" or "fenced")
                {
                    return false;
                }
            });
            var pauseRequest = Task.Run(async () =>
            {
                await race.Task.ConfigureAwait(false);
                return await fixture.CommandAsync("pause").ConfigureAwait(false);
            });
            race.SetResult();
            var pause = await pauseRequest.ConfigureAwait(false);
            Assert.IsTrue(pause.Ok, pause.Message);
            var updateCommitted = await update.ConfigureAwait(false);
            await epoch.WaitAsync(TestTimeout).ConfigureAwait(false);

            Assert.AreEqual(
                "Paused",
                fixture.Scalar("SELECT stop_reason FROM epochs ORDER BY epoch DESC LIMIT 1")
            );
            Assert.AreEqual("21", fixture.Scalar("SELECT value FROM meta WHERE key = 'meter'"));
            Assert.AreEqual(
                initialBaseCursor,
                fixture.Scalar("SELECT base_cursor FROM peers WHERE peer = 'worker1'")
            );
            Assert.AreEqual(
                initialImmediateCursor,
                fixture.Scalar("SELECT imm_cursor FROM peers WHERE peer = 'worker1'")
            );
            Assert.AreEqual(
                1L,
                fixture.Scalar("SELECT needs_bootstrap FROM peers WHERE peer = 'worker1'")
            );
            Assert.AreEqual(
                -firstToken,
                fixture.Scalar("SELECT chan_token FROM peers WHERE peer = 'worker1'")
            );
            Assert.AreEqual(
                1L,
                fixture.Scalar(
                    "SELECT COUNT(*) FROM causal_log WHERE kind = 'message' AND target = 'worker1'"
                )
            );
            using var connection = fixture.OpenDatabase();
            using var command = connection.CreateCommand();
            command.CommandText = "SELECT COUNT(*) FROM causal_log WHERE dedup_key = $key";
            command.Parameters.AddWithValue("$key", label);
            Assert.AreEqual(updateCommitted ? 2L : 1L, command.ExecuteScalar());
            Assert.AreEqual(
                updateCommitted ? 1L : 0L,
                fixture.Scalar("SELECT COUNT(*) FROM tasks WHERE title = 'Publish updated results'")
            );

            var stale = Assert.ThrowsExactly<RunError>(() =>
                collaboration.Call(
                    "worker1",
                    firstToken,
                    "task_mutate",
                    new JsonObject { ["action"] = "create", ["title"] = "Stale helper" }
                )
            );
            Assert.AreEqual("stale", stale.Code);
            Assert.AreEqual(
                0L,
                fixture.Scalar("SELECT COUNT(*) FROM tasks WHERE title = 'Stale helper'")
            );
        }
        finally
        {
            await cancellation.CancelAsync().ConfigureAwait(false);
            await epoch.WaitAsync(TestTimeout).ConfigureAwait(false);
        }
    }

    [TestMethod]
    public async Task ContextReplacementPreservesSearchableHistoryAndFullDetail()
    {
        using var fixture = new V2RunFixture();
        await fixture.PrepareAsync().ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        run.Store.Write(db =>
            db.Execute(
                "UPDATE epochs SET phase = 'Open' WHERE epoch = (SELECT MAX(epoch) FROM epochs)"
            )
        );
        var collaboration = new Collaboration(run);
        var oldEntry = collaboration.Call(
            "owner",
            null,
            "context_publish",
            new JsonObject
            {
                ["type"] = "FACT",
                ["summary"] = "Compare routing",
                ["detail"] = "blue channel",
            }
        );
        var replaced = oldEntry["result"]!["seq"]!.GetValue<long>();
        var replacement = collaboration.Call(
            "owner",
            null,
            "context_publish",
            new JsonObject
            {
                ["type"] = "FACT",
                ["summary"] = "Compare routing",
                ["detail"] = "green channel",
                ["replacesSeq"] = replaced,
            }
        );
        var current = replacement["result"]!["seq"]!.GetValue<long>();

        var recent = collaboration.Call(
            "owner",
            null,
            "context_query",
            new JsonObject { ["mode"] = "recent" }
        );
        Assert.AreEqual(
            current,
            recent["result"]!["items"]!.AsArray().Single()!["seq"]!.GetValue<long>()
        );
        var search = collaboration.Call(
            "owner",
            null,
            "context_query",
            new JsonObject { ["mode"] = "search", ["query"] = "\"blue channel\" AND routing" }
        );
        Assert.AreEqual(
            replaced,
            search["result"]!["items"]!.AsArray().Single()!["seq"]!.GetValue<long>()
        );
        var expanded = collaboration.Call(
            "owner",
            null,
            "context_query",
            new JsonObject { ["mode"] = "expand", ["seqs"] = new JsonArray(replaced, current) }
        );
        CollectionAssert.AreEqual(
            ExpectedExpandedDetails,
            expanded["result"]!["items"]!
                .AsArray()
                .Select(row => row!["detail"]!.GetValue<string>())
                .ToArray()
        );
        CollectionAssert.AreEqual(
            ExpectedReplacementFlags,
            expanded["result"]!["items"]!
                .AsArray()
                .Select(row => row!["replaced"]!.GetValue<long>())
                .ToArray()
        );
        var invalidSearch = Assert.ThrowsExactly<RunError>(() =>
            collaboration.Call(
                "owner",
                null,
                "context_query",
                new JsonObject { ["mode"] = "search", ["query"] = "(" }
            )
        );
        Assert.AreEqual("invalid", invalidSearch.Code);
    }

    private static bool ContainsSequence(JsonObject reply, long seq) =>
        reply["immediate"]!.AsArray().Any(row => row!["seq"]!.GetValue<long>() == seq);

    private static JsonObject Claim(string label, int ttl) =>
        new()
        {
            ["type"] = "CLAIM",
            ["summary"] = "Working on validation",
            ["workLabel"] = label,
            ["ttlSeconds"] = ttl,
        };
}
