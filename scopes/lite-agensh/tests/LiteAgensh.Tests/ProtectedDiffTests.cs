using System.Text.Json.Nodes;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace LiteAgensh.Tests;

[TestClass]
public sealed class ProtectedDiffTests
{
    [TestMethod]
    [DataRow("enter", DisplayName = "Rename into a protected directory")]
    [DataRow("leave", DisplayName = "Rename out of a protected directory")]
    [DataRow("withdraw", DisplayName = "Withdraw a protected edit but keep a public change")]
    public async Task ReviewFollowsTheNetChangeAtBothEndpoints(string change)
    {
        using var fixture = new V2RunFixture();
        await fixture
            .PrepareAsync("requirePeerReview: false\nprotectedPaths: [protected/**]\n")
            .ConfigureAwait(false);
        const string guarded = "protected/original.txt";
        Directory.CreateDirectory(Path.Combine(fixture.Repository, "protected"));
        var original = await ProposalRecoveryTests
            .CommitFileAsync(fixture, fixture.Repository, guarded)
            .ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        var peer = run.PeerPath("worker1");
        if (change == "withdraw")
        {
            await File.WriteAllTextAsync(Path.Combine(peer, guarded), "temporary\n")
                .ConfigureAwait(false);
            await fixture.GitInAsync(peer, "commit", "-am", "Edit").ConfigureAwait(false);
            await fixture.GitInAsync(peer, "revert", "--no-edit", "HEAD").ConfigureAwait(false);
            await ProposalRecoveryTests
                .CommitFileAsync(fixture, peer, "public.txt")
                .ConfigureAwait(false);
        }
        else
        {
            var (from, to) = change == "enter"
                ? ("seed.txt", "protected/renamed.txt")
                : (guarded, "public.txt");
            await fixture.GitInAsync(peer, "mv", from, to).ConfigureAwait(false);
            await fixture.GitInAsync(peer, "commit", "-m", "Move").ConfigureAwait(false);
        }

        var head = await fixture.GitInAsync(peer, "rev-parse", "HEAD").ConfigureAwait(false);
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
            new JsonObject { ["action"] = "open", ["title"] = change }
        );
        tools.Call(
            "worker2",
            1,
            "proposal_mutate",
            new JsonObject { ["action"] = "request_integrate", ["id"] = 1, ["head"] = head }
        );

        var git = new GitWorkspace(fixture.Repository);
        var integrator = new WorkspaceIntegrator(run, git, new NoChecks());
        await integrator
            .EvaluateAsync(epoch, 1, default)
            .WaitAsync(TimeSpan.FromSeconds(20))
            .ConfigureAwait(false);

        var withdrawn = change == "withdraw";
        Assert.AreEqual(
            withdrawn ? "integrated" : "approval_required",
            fixture.Scalar("SELECT last_outcome FROM proposals")
        );
        Assert.AreEqual(0L, fixture.Scalar("SELECT requested FROM proposals"));
        Assert.AreEqual(withdrawn ? head : original, git.ResolveTarget(run));
        Assert.AreEqual(original, await fixture.GitAsync("rev-parse", "HEAD").ConfigureAwait(false));
    }
}
