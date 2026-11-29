using System.Text.Json.Nodes;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace LiteAgensh.Tests;

[TestClass]
public sealed class ProposalRecoveryTests
{
    [TestMethod]
    [DataRow(false, false, DisplayName = "Crash after precommit before Git update")]
    [DataRow(true, false, DisplayName = "Crash after Git update before completion")]
    [DataRow(false, true, DisplayName = "Competing tip excludes proposal")]
    [DataRow(true, true, DisplayName = "Competing tip contains proposal")]
    public async Task ReconcileUsesObservedAncestryWithoutReplayingCas(
        bool applied,
        bool competingAdvance
    )
    {
        using var fixture = new V2RunFixture();
        await fixture.PrepareAsync().ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        var git = new GitWorkspace(fixture.Repository);
        var peerPath = run.PeerPath("worker1");
        var branch = run.PeerBranch("worker1");
        var head = await CommitFileAsync(fixture, peerPath, "peer.txt").ConfigureAwait(false);

        await fixture
            .GitAsync("switch", "--create", "operator", run.BaseCommit)
            .ConfigureAwait(false);
        var target = await CommitFileAsync(fixture, fixture.Repository, "operator.txt")
            .ConfigureAwait(false);
        await fixture
            .GitAsync("update-ref", run.TargetRef, target, run.BaseCommit)
            .ConfigureAwait(false);
        var merged = git.PrepareCandidate(run, target, head);
        Assert.AreNotEqual(head, merged);
        Assert.AreNotEqual(target, merged);
        Assert.IsTrue(git.IsAncestor(head, merged));
        Assert.IsTrue(git.IsAncestor(target, merged));

        // Persist the crash boundary without killing the test runner. The ref updates are real.
        run.Store.Write(db =>
            db.Execute(
                """
                INSERT INTO proposals(id, author, branch, head_oid, title, body, status,
                requested, updated_at)
                VALUES(1, 'worker1', $1, $2, 'Peer contribution', '', 'committing', 1, 0)
                """,
                branch,
                head
            )
        );
        var tip = applied ? merged : target;
        if (applied)
        {
            await fixture
                .GitAsync("update-ref", run.TargetRef, merged, target)
                .ConfigureAwait(false);
        }

        if (competingAdvance)
        {
            await fixture.GitAsync("switch", "--detach", tip).ConfigureAwait(false);
            var competingTip = await CommitFileAsync(fixture, fixture.Repository, "competing.txt")
                .ConfigureAwait(false);
            await fixture
                .GitAsync("update-ref", run.TargetRef, competingTip, tip)
                .ConfigureAwait(false);
            tip = competingTip;
        }

        var recovery = new WorkspaceIntegrator(run, git, new NoChecks());
        recovery.Reconcile();
        recovery.Reconcile();

        Assert.AreEqual(tip, git.ResolveTarget(run));
        Assert.AreEqual(
            applied ? "integrated" : "open",
            fixture.Scalar("SELECT status FROM proposals WHERE id = 1")
        );
        Assert.AreEqual(0L, fixture.Scalar("SELECT requested FROM proposals WHERE id = 1"));
        Assert.AreEqual(
            applied ? "integrated" : "cas_not_applied",
            fixture.Scalar("SELECT last_outcome FROM proposals WHERE id = 1")
        );
        Assert.AreEqual(
            1L,
            fixture.Scalar("SELECT COUNT(*) FROM causal_log WHERE dedup_key = 'proposal:1'")
        );
        Assert.AreEqual(
            run.BaseCommit,
            await fixture.GitAsync("rev-parse", "refs/heads/main").ConfigureAwait(false)
        );
    }

    [TestMethod]
    public async Task RevocationAfterPrecommitLeavesApprovalEventsAndImmediateCursorUntouched()
    {
        using var fixture = new V2RunFixture();
        await fixture.PrepareAsync().ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        var head = await CommitFileAsync(fixture, run.PeerPath("worker1"), "peer.txt")
            .ConfigureAwait(false);
        var branch = run.PeerBranch("worker1");
        run.Store.Write(db =>
        {
            db.Execute(
                "UPDATE epochs SET phase = 'Open' WHERE epoch = (SELECT MAX(epoch) FROM epochs)"
            );
            db.Execute("UPDATE peers SET chan_token = 1, turn_snap = 0 WHERE peer = 'worker2'");
            db.Execute(
                """
                INSERT INTO proposals(id, author, branch, head_oid, title, body, status,
                requested, updated_at)
                VALUES(1, 'worker1', $1, $2, 'Already precommitted', '', 'committing', 1, 0)
                """,
                branch,
                head
            );
            db.Execute(
                """
                INSERT INTO proposal_reviews(id, proposal_id, reviewer, head_oid, decision,
                body, created_at)
                VALUES(5, 1, 'worker2', $1, 'approve', '', 0)
                """,
                head
            );
            db.Execute("UPDATE proposals SET approval_review_id = 5 WHERE id = 1");
            CausalLog.Append(
                db,
                "owner",
                "message",
                "Private pending notice",
                target: "worker2",
                immediate: true
            );
        });
        var initialEvents = fixture.Scalar("SELECT COUNT(*) FROM causal_log");
        var tools = new Collaboration(run);

        var rejected = Assert.ThrowsExactly<RunError>(() =>
            tools.Call(
                "worker2",
                1,
                "proposal_mutate",
                new JsonObject
                {
                    ["id"] = 1,
                    ["head"] = head,
                    ["action"] = "review",
                    ["decision"] = "revoke",
                }
            )
        );

        Assert.AreEqual("stale", rejected.Code);
        Assert.AreEqual(
            5L,
            fixture.Scalar("SELECT approval_review_id FROM proposals WHERE id = 1")
        );
        Assert.AreEqual(
            1L,
            fixture.Scalar("SELECT COUNT(*) FROM proposal_reviews WHERE proposal_id = 1")
        );
        Assert.AreEqual(initialEvents, fixture.Scalar("SELECT COUNT(*) FROM causal_log"));
        Assert.AreEqual(
            0L,
            fixture.Scalar("SELECT inflight_imm FROM peers WHERE peer = 'worker2'")
        );
    }

    internal static async Task<string> CommitFileAsync(
        V2RunFixture fixture,
        string directory,
        string name
    )
    {
        await File.WriteAllTextAsync(Path.Combine(directory, name), "test change\n")
            .ConfigureAwait(false);
        await fixture.GitInAsync(directory, "add", name).ConfigureAwait(false);
        await fixture.GitInAsync(directory, "commit", "-m", $"Add {name}").ConfigureAwait(false);
        return await fixture.GitInAsync(directory, "rev-parse", "HEAD").ConfigureAwait(false);
    }
}
