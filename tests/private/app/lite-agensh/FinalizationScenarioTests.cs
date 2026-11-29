using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace LiteAgensh.Tests;

[TestClass]
public sealed class FinalizationScenarioTests
{
    private static readonly string[] ExpectedCheckOrder =
    [
        "first-check",
        "second-check",
        "first-check",
        "second-check",
    ];

    [TestMethod]
    public async Task FinalizeRerunsInterruptedChecksAndCleanupContinuesOwnedIntent()
    {
        using var fixture = new V2RunFixture();
        await fixture
            .PrepareAsync(
                """
                finalChecks:
                  - executable: first-check
                  - executable: second-check

                """
            )
            .ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        var git = new GitWorkspace(fixture.Repository);
        var epoch = run.Store.Write(db =>
        {
            var current = db.Number("SELECT MAX(epoch) FROM epochs");
            db.Execute(
                "UPDATE epochs SET phase = 'Quiescent', stop_reason = 'Paused' WHERE epoch = $1",
                current
            );
            return current;
        });

        var executions = new List<string>();
        var interrupt = true;
        var runners = new DelegateChecks(
            async (directory, check, _) =>
            {
                Assert.AreEqual(
                    run.BaseCommit,
                    await fixture.GitInAsync(directory, "rev-parse", "HEAD").ConfigureAwait(false)
                );
                executions.Add(check.Executable);
                if (interrupt && check.Executable == "second-check")
                {
                    throw new OperationCanceledException(
                        "Fixture interruption before final verdict."
                    );
                }

                return new VerificationResult("Passed", 0);
            }
        );
        var integrator = new WorkspaceIntegrator(run, git, runners);
        await Assert
            .ThrowsExactlyAsync<OperationCanceledException>(() =>
                integrator.FinalizeAsync(epoch, default)
            )
            .ConfigureAwait(false);
        Assert.AreEqual(
            "Unverified",
            fixture.Scalar("SELECT value FROM meta WHERE key = 'final_verdict'")
        );

        interrupt = false;
        var published = await integrator.FinalizeAsync(epoch, default).ConfigureAwait(false);
        Assert.AreEqual("Passed", published["verdict"]!.GetValue<string>());
        Assert.AreEqual(run.BaseCommit, published["targetOid"]!.GetValue<string>());
        var repeated = await fixture.CommandAsync("finalize").ConfigureAwait(false);
        Assert.IsTrue(repeated.Ok, repeated.Message);
        Assert.AreEqual(
            published["attemptId"]!.GetValue<string>(),
            repeated.Data!["attemptId"]!.GetValue<string>()
        );
        CollectionAssert.AreEqual(ExpectedCheckOrder, executions);
        Assert.AreEqual(
            "Paused",
            fixture.Scalar("SELECT stop_reason FROM epochs ORDER BY epoch DESC LIMIT 1")
        );

        var intent = git.CaptureCleanup(run, run.Config.PeerIds, run.BaseCommit);
        run.Store.Write(db => db.SetMeta("cleanup_intent", intent.ToJsonString()));
        await fixture.GitAsync("worktree", "remove", run.PeerPath("worker1")).ConfigureAwait(false);
        await fixture.GitAsync("branch", "operator-note", run.BaseCommit).ConfigureAwait(false);

        var lateFinalize = await fixture.CommandAsync("finalize").ConfigureAwait(false);
        Assert.IsFalse(lateFinalize.Ok, lateFinalize.Message);
        Assert.AreEqual("unavailable", lateFinalize.Code);

        var cleaned = await fixture.CommandAsync("cleanup").ConfigureAwait(false);

        Assert.IsTrue(cleaned.Ok, cleaned.Message);
        Assert.IsFalse(Directory.Exists(fixture.State));
        Assert.AreEqual(
            "refs/heads/main",
            await fixture.GitAsync("symbolic-ref", "HEAD").ConfigureAwait(false)
        );
        Assert.AreEqual(
            run.BaseCommit,
            await fixture.GitAsync("rev-parse", "refs/heads/operator-note").ConfigureAwait(false)
        );
        Assert.AreEqual(
            "",
            await fixture
                .GitAsync("for-each-ref", "refs/lite-agensh", "refs/heads/lite-agensh")
                .ConfigureAwait(false)
        );

        var reinitialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(reinitialized.Ok, reinitialized.Message);
        var staleWrite = Assert.ThrowsExactly<RunError>(() =>
            run.Store.Write(db => db.SetMeta("meter", "99"))
        );
        Assert.AreEqual("ownership", staleWrite.Code);
        Assert.ThrowsExactly<RunError>(() => run.Store.Read(db => db.Meta("meter")));
        Assert.AreEqual("0", fixture.Scalar("SELECT value FROM meta WHERE key = 'meter'"));
    }

    [TestMethod]
    public async Task PreflightRejectsMissingRegisteredWorktree()
    {
        using var fixture = new V2RunFixture();
        await fixture.PrepareAsync().ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        Directory.Move(run.PeerPath("worker1"), run.PeerPath("relocated"));

        var reply = await fixture.CommandAsync("preflight").ConfigureAwait(false);

        Assert.IsFalse(reply.Ok, reply.Message);
        Assert.AreEqual("git", reply.Code);
        Assert.AreEqual(0L, fixture.Scalar("SELECT COUNT(*) FROM session_meters"));
    }

    [TestMethod]
    public async Task PrePidAmbiguityBlocksControllerAndPreservesInterruptedState()
    {
        using var fixture = new V2RunFixture();
        await fixture.PrepareAsync().ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        run.Store.Write(db =>
            db.Execute("UPDATE effect_scopes SET state = 'Ambiguous' WHERE scope_id = 'runtime'")
        );

        var reply = await fixture.CommandAsync("run").ConfigureAwait(false);

        Assert.IsFalse(reply.Ok, reply.Message);
        Assert.AreEqual(
            "Ambiguous",
            fixture.Scalar("SELECT state FROM effect_scopes WHERE scope_id = 'runtime'")
        );
        Assert.AreEqual(
            "Idle",
            fixture.Scalar("SELECT phase FROM epochs ORDER BY epoch DESC LIMIT 1")
        );
        Assert.AreEqual(0L, fixture.Scalar("SELECT COUNT(*) FROM session_meters"));
        Assert.AreEqual("0", fixture.Scalar("SELECT value FROM meta WHERE key = 'meter'"));
    }
}
