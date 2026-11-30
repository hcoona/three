using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace LiteAgensh.Tests;

[TestClass]
public sealed class CausalLogTests
{
    private static readonly string[] ExpectedSummaries =
    [
        "Goal opened",
        "Unkeyed message",
        "Unkeyed message",
        "New visible message",
    ];

    [TestMethod]
    public async Task FenceAllRewindsProvisionalDeliveryAcrossSignedChannelTokens()
    {
        using var fixture = new V2RunFixture();
        await fixture.PrepareAsync("workerCount: 3\n").ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);

        run.Store.Write(db =>
        {
            db.Execute(
                """
                UPDATE peers SET chan_token=$1,base_cursor=2,imm_cursor=4,turn_snap=6,inflight_imm=8
                    WHERE peer='worker1'
                """,
                long.MaxValue
            );
            db.Execute(
                """
                UPDATE peers SET chan_token=$1,base_cursor=1,imm_cursor=3,turn_snap=7,inflight_imm=9
                    WHERE peer='worker2'
                """,
                long.MinValue
            );
            db.Execute("UPDATE peers SET turn_snap=5,inflight_imm=5 WHERE peer='worker3'");
            CausalLog.FenceAll(db);
        });

        var fenced = run.Store.Read(db =>
            db.Rows(
                    """
                    SELECT peer,chan_token,base_cursor,imm_cursor,turn_snap,inflight_imm
                    FROM peers ORDER BY peer
                    """
                )
                .Select(row =>
                    (
                        row.Require("peer"),
                        row.Num("chan_token")!.Value,
                        row.Num("base_cursor")!.Value,
                        row.Num("imm_cursor")!.Value,
                        row.Num("turn_snap")!.Value,
                        row.Num("inflight_imm")!.Value
                    )
                )
                .ToArray()
        );
        CollectionAssert.AreEqual(
            new[]
            {
                ("worker1", -long.MaxValue, 2L, 4L, -1L, 4L),
                ("worker2", long.MinValue, 1L, 3L, -1L, 3L),
                ("worker3", 0L, 0L, 0L, -1L, 0L),
            },
            fenced
        );
    }

    [TestMethod]
    public async Task UnreadFoldsAcrossImmediateCursorAndPreservesUnkeyedRows()
    {
        using var fixture = new V2RunFixture();
        await fixture.PrepareAsync().ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);

        var actual = run.Store.Write(db =>
        {
            CausalLog.Append(db, "owner", "task", "Superseded task", key: "task:2");
            CausalLog.Append(db, "owner", "message", "Unkeyed message");
            CausalLog.Append(db, "owner", "message", "Unkeyed message");
            var acknowledged = CausalLog.Append(
                db,
                "owner",
                "task",
                "Already delivered latest task",
                immediate: true,
                key: "task:2"
            );
            db.Execute("UPDATE peers SET imm_cursor = $1 WHERE peer = 'worker1'", acknowledged);
            CausalLog.Append(
                db,
                "worker2",
                "message",
                "Private message",
                immediate: true,
                target: "owner"
            );
            var high = CausalLog.Append(
                db,
                "worker2",
                "message",
                "New visible message",
                immediate: true,
                target: "worker1"
            );
            CausalLog.Append(db, "owner", "message", "Future message");
            return CausalLog.Unread(db, "worker1", high);
        });

        CollectionAssert.AreEqual(
            ExpectedSummaries,
            actual.Select(row => row!["summary"]!.GetValue<string>()).ToArray()
        );
    }
}
