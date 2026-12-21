using System.Text.Json.Nodes;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace LiteAgensh.Tests;

[TestClass]
public sealed class PrecommitCancellationTests
{
    [TestMethod]
    public Task CancellationAtTheWriteCannotStrandPublishedWork() => ExerciseAsync(false);

    [TestMethod]
    public Task SettlingAtPublicationCannotSuppressTheGitCall() => ExerciseAsync(true);

    private static async Task ExerciseAsync(bool phaseOnly)
    {
        using var fixture = new V2RunFixture();
        await fixture.PrepareAsync("requirePeerReview: false\n").ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        var head = await ProposalRecoveryTests
            .CommitFileAsync(fixture, run.PeerPath("worker1"), "peer.txt")
            .ConfigureAwait(false);
        var epoch = run.Store.Write(db =>
        {
            var current = db.Number("SELECT MAX(epoch) FROM epochs");
            db.Execute("UPDATE epochs SET phase='Open' WHERE epoch=$1", current);
            db.Execute("UPDATE peers SET chan_token=1, turn_snap=0");
            return current;
        });
        var tools = new Collaboration(run);
        tools.Call(
            "worker1",
            1,
            "proposal_mutate",
            new JsonObject { ["action"] = "open", ["title"] = "Race cancellation" }
        );
        tools.Call(
            "worker2",
            1,
            "proposal_mutate",
            new JsonObject { ["action"] = "request_integrate", ["id"] = 1, ["head"] = head }
        );

        using var lifetime = new CancellationTokenSource();
        if (phaseOnly)
        {
            // Expose the stopped phase as the writer returns. Unlike the wire
            // schedule, this fixture isolates a phase check before Commit().
            run.Store.Write(db =>
                db.Execute(
                    """
                    CREATE TRIGGER stop_on_precommit AFTER INSERT ON causal_log
                    WHEN NEW.author='coordinator' AND NEW.kind='proposal'
                      AND json_extract(NEW.meta_json,'$.status')='committing'
                    BEGIN
                        UPDATE epochs SET phase='Settling', stop_reason='Paused'
                          WHERE epoch=(SELECT MAX(epoch) FROM epochs);
                        UPDATE peers SET chan_token=-ABS(chan_token), turn_snap=-1,
                          inflight_imm=MAX(imm_cursor,-1);
                    END
                    """
                )
            );
        }
        else
        {
            run = run with { Clock = new CancelAtWrite(fixture, run.TargetRef, lifetime) };
        }

        var git = new GitWorkspace(fixture.Repository);
        var evaluator = new WorkspaceIntegrator(run, git, new NoChecks());
        try
        {
            await evaluator
                .EvaluateAsync(epoch, 1, lifetime.Token)
                .WaitAsync(TimeSpan.FromSeconds(20))
                .ConfigureAwait(false);
        }
        catch (OperationCanceledException) when (lifetime.IsCancellationRequested)
        {
            // Cancellation before the write may leave the request open.
        }

        if (phaseOnly)
        {
            Assert.IsFalse(lifetime.IsCancellationRequested);
            Assert.AreEqual("Settling", fixture.Scalar("SELECT phase FROM epochs"));
            Assert.AreEqual(
                2L,
                fixture.Scalar("SELECT COUNT(*) FROM peers WHERE chan_token=-1 AND turn_snap=-1")
            );
        }
        else
        {
            Assert.IsTrue(lifetime.IsCancellationRequested);
        }

        var commits = (long)fixture.Scalar(
            "SELECT COUNT(*) FROM causal_log WHERE author='coordinator' AND kind='proposal' "
                + "AND dedup_key='proposal:1' AND json_extract(meta_json,'$.status')='committing'"
        )!;
        if (!phaseOnly && commits == 0)
        {
            Assert.AreEqual("open", fixture.Scalar("SELECT status FROM proposals"));
            Assert.AreEqual(run.BaseCommit, git.ResolveTarget(run));
            return;
        }

        Assert.AreEqual(1L, commits);
        Assert.AreEqual("integrated", fixture.Scalar("SELECT status FROM proposals"));
        Assert.AreEqual(0L, fixture.Scalar("SELECT requested FROM proposals"));
        Assert.AreEqual(head, git.ResolveTarget(run));
    }

    // Only arm the clock for evaluation. At the conditional write's
    // timestamp the files backend holds the target lock, while an
    // independent WAL reader must still see the original open row.
    private sealed class CancelAtWrite(
        V2RunFixture fixture,
        string target,
        CancellationTokenSource lifetime
    ) : TimeProvider
    {
        public override DateTimeOffset GetUtcNow()
        {
            if (
                !lifetime.IsCancellationRequested
                && File.Exists(Path.Combine(fixture.Repository, ".git", target + ".lock"))
            )
            {
                Assert.AreEqual("open", fixture.Scalar("SELECT status FROM proposals"));
                Assert.AreEqual(1L, fixture.Scalar("SELECT requested FROM proposals"));
                lifetime.Cancel();
            }

            return DateTimeOffset.UtcNow;
        }
    }
}
