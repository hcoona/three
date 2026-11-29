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
