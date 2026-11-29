using System.Text.Json.Nodes;
using Microsoft.Extensions.Time.Testing;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace LiteAgensh.Tests;

[TestClass]
public sealed class ProposalEvaluationTests
{
    private static readonly TimeSpan TestTimeout = TimeSpan.FromSeconds(20);

    [TestMethod]
    [DataRow("pass", DisplayName = "Approved head lands after two checks")]
    [DataRow("revoke", DisplayName = "Revocation during evaluation prevents precommit")]
    [DataRow("replace", DisplayName = "Earlier check failure preserves later request")]
    [DataRow("drain", DisplayName = "Existing evaluation keeps its runner in drain")]
    public async Task EvaluationRechecksHeadAndApprovalBeforeLanding(string interveningAction)
    {
        using var fixture = new V2RunFixture();
        await fixture
            .PrepareAsync(
                """
                candidateChecks:
                  - executable: candidate
                integrationChecks:
                  - executable: integration

                """
            )
            .ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var clock = new FakeTimeProvider(DateTimeOffset.UtcNow);
        var run = RunContext.Open(fixture.State, clock);
        var git = new GitWorkspace(fixture.Repository);
        var path = run.PeerPath("worker1");
        var firstHead = await ProposalRecoveryTests
            .CommitFileAsync(fixture, path, "peer.txt")
            .ConfigureAwait(false);
        await fixture.GitAsync("switch", "--create", "operator").ConfigureAwait(false);
        var target = await ProposalRecoveryTests
            .CommitFileAsync(fixture, fixture.Repository, "operator.txt")
            .ConfigureAwait(false);
        await fixture
            .GitAsync("update-ref", run.TargetRef, target, run.BaseCommit)
            .ConfigureAwait(false);

        var epoch = run.Store.Write(db =>
        {
            var current = db.Number("SELECT MAX(epoch) FROM epochs");
            db.Execute(
                "UPDATE epochs SET phase = 'Open', deadline_at = $2 WHERE epoch = $1",
                current,
                run.Now + 1000
            );
            db.Execute("UPDATE peers SET chan_token = 1, turn_snap = 0");
            return current;
        });
        var tools = new Collaboration(run);
        tools.Call(
            "worker1",
            1,
            "proposal_mutate",
            new JsonObject { ["action"] = "open", ["title"] = "Peer contribution" }
        );
        var id = (long)fixture.Scalar("SELECT id FROM proposals")!;
        var detail = tools.Call("worker2", 1, "proposal_query", new JsonObject { ["id"] = id })[
            "result"
        ]!;
        var diff = detail["diff"]!;
        Assert.AreEqual(firstHead, detail["headOid"]!.GetValue<string>());
        Assert.AreEqual(firstHead, diff["headOid"]!.GetValue<string>());
        Assert.AreEqual(target, diff["targetOid"]!.GetValue<string>());
        Assert.AreEqual(run.BaseCommit, diff["baseOid"]!.GetValue<string>());
        Assert.AreEqual(
            await fixture
                .GitAsync("diff", "--no-ext-diff", "--no-textconv", run.BaseCommit, firstHead)
                .ConfigureAwait(false),
            diff["patch"]!.GetValue<string>().Trim()
        );
        tools.Call("worker2", 1, "proposal_mutate", Proposal("review", id, firstHead, "approve"));
        tools.Call("worker2", 1, "proposal_mutate", Proposal("request_integrate", id, firstHead));

        var candidateStarted = new TaskCompletionSource<string>(
            TaskCreationOptions.RunContinuationsAsynchronously
        );
        var candidateResult = new TaskCompletionSource<VerificationResult>(
            TaskCreationOptions.RunContinuationsAsynchronously
        );
        var integrationHead = new TaskCompletionSource<string>(
            TaskCreationOptions.RunContinuationsAsynchronously
        );
        var runners = new DelegateChecks(
            async (directory, command, token) =>
            {
                var oid = await fixture
                    .GitInAsync(directory, "rev-parse", "HEAD")
                    .ConfigureAwait(false);
                if (command.Executable == "candidate")
                {
                    candidateStarted.SetResult(oid);
                    return await candidateResult.Task.WaitAsync(token).ConfigureAwait(false);
                }

                Assert.AreEqual("integration", command.Executable);
                integrationHead.SetResult(oid);
                return new VerificationResult("Passed", 0);
            }
        );
        using var cancellation = new CancellationTokenSource();
        var evaluation = new WorkspaceIntegrator(run, git, runners).EvaluateAsync(
            epoch,
            id,
            cancellation.Token
        );
        try
        {
            Assert.AreEqual(
                firstHead,
                await candidateStarted.Task.WaitAsync(TestTimeout).ConfigureAwait(false)
            );
            var expectedHead = firstHead;
            if (interveningAction == "revoke")
            {
                tools.Call(
                    "worker2",
                    1,
                    "proposal_mutate",
                    Proposal("review", id, firstHead, "revoke")
                );
            }
            else if (interveningAction == "replace")
            {
                expectedHead = await ProposalRecoveryTests
                    .CommitFileAsync(fixture, path, "second.txt")
                    .ConfigureAwait(false);
                tools.Call("worker1", 1, "proposal_mutate", Proposal("update", id, expectedHead));
                tools.Call(
                    "worker2",
                    1,
                    "proposal_mutate",
                    Proposal("review", id, expectedHead, "approve")
                );
                tools.Call(
                    "worker2",
                    1,
                    "proposal_mutate",
                    Proposal("request_integrate", id, expectedHead)
                );
            }

            if (interveningAction == "drain")
            {
                clock.Advance(TimeSpan.FromSeconds(1));
                var epochState = new EpochState(run).Observe(busy: true, cancelled: false);
                Assert.AreEqual("Draining", epochState.Phase);
                Assert.AreEqual("TimeLimit", epochState.Reason);
            }

            var superseded = interveningAction == "replace";
            var shouldLand = interveningAction is "pass" or "drain";
            candidateResult.SetResult(
                superseded
                    ? new VerificationResult("Failed", 9)
                    : new VerificationResult("Passed", 0)
            );
            await evaluation.WaitAsync(TestTimeout).ConfigureAwait(false);

            Assert.AreEqual(expectedHead, fixture.Scalar("SELECT head_oid FROM proposals"));
            Assert.AreEqual(
                firstHead,
                fixture.Scalar("SELECT commit_oid FROM verification_runs WHERE stage = 'candidate'")
            );
            Assert.AreEqual(
                superseded ? 1L : 0L,
                fixture.Scalar("SELECT requested FROM proposals")
            );
            Assert.AreEqual(
                shouldLand ? "integrated" : "open",
                fixture.Scalar("SELECT status FROM proposals")
            );
            Assert.AreEqual(1, runners.StartCount);
            if (superseded)
            {
                Assert.AreEqual(
                    9L,
                    fixture.Scalar(
                        "SELECT exit_code FROM verification_runs WHERE stage = 'candidate'"
                    )
                );
                Assert.IsFalse(integrationHead.Task.IsCompleted);
            }
            else
            {
                var checkedMerge = await integrationHead
                    .Task.WaitAsync(TestTimeout)
                    .ConfigureAwait(false);
                Assert.AreNotEqual(firstHead, checkedMerge);
                Assert.IsTrue(git.IsAncestor(firstHead, checkedMerge));
                Assert.IsTrue(git.IsAncestor(target, checkedMerge));
                Assert.AreEqual(
                    checkedMerge,
                    fixture.Scalar(
                        "SELECT commit_oid FROM verification_runs WHERE stage = 'integration'"
                    )
                );
                Assert.AreEqual(shouldLand ? checkedMerge : target, git.ResolveTarget(run));
            }

            if (interveningAction == "revoke")
            {
                Assert.AreEqual(
                    "approval_required",
                    fixture.Scalar("SELECT last_outcome FROM proposals")
                );
            }
        }
        finally
        {
            await cancellation.CancelAsync().ConfigureAwait(false);
            await evaluation.WaitAsync(TestTimeout).ConfigureAwait(false);
        }
    }

    [TestMethod]
    public async Task ProtectedPathRequiresPeerApprovalEvenWhenGlobalReviewIsDisabled()
    {
        using var fixture = new V2RunFixture();
        await fixture
            .PrepareAsync(
                """
                requirePeerReview: false
                protectedPaths: [protected/**]

                """
            )
            .ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        var git = new GitWorkspace(fixture.Repository);
        var path = run.PeerPath("worker1");
        Directory.CreateDirectory(Path.Combine(path, "protected"));
        var head = await ProposalRecoveryTests
            .CommitFileAsync(fixture, path, "protected/change.txt")
            .ConfigureAwait(false);
        var epoch = run.Store.Write(db =>
        {
            var current = db.Number("SELECT MAX(epoch) FROM epochs");
            db.Execute("UPDATE epochs SET phase = 'Open' WHERE epoch = $1", current);
            db.Execute("UPDATE peers SET chan_token = 1, turn_snap = 0");
            return current;
        });
        var tools = new Collaboration(run);
        tools.Call(
            "worker1",
            1,
            "proposal_mutate",
            new JsonObject { ["action"] = "open", ["title"] = "Protected contribution" }
        );
        var id = (long)fixture.Scalar("SELECT id FROM proposals")!;
        tools.Call("owner", null, "proposal_mutate", Proposal("review", id, head, "approve"));
        tools.Call("worker2", 1, "proposal_mutate", Proposal("request_integrate", id, head));
        var integrator = new WorkspaceIntegrator(run, git, new NoChecks());

        await integrator
            .EvaluateAsync(epoch, id, default)
            .WaitAsync(TestTimeout)
            .ConfigureAwait(false);

        Assert.AreEqual("approval_required", fixture.Scalar("SELECT last_outcome FROM proposals"));
        Assert.AreEqual(run.BaseCommit, git.ResolveTarget(run));

        tools.Call("worker2", 1, "proposal_mutate", Proposal("review", id, head, "approve"));
        tools.Call("worker2", 1, "proposal_mutate", Proposal("request_integrate", id, head));
        await integrator
            .EvaluateAsync(epoch, id, default)
            .WaitAsync(TestTimeout)
            .ConfigureAwait(false);

        Assert.AreEqual("integrated", fixture.Scalar("SELECT status FROM proposals"));
        Assert.AreEqual(head, git.ResolveTarget(run));
    }

    private static JsonObject Proposal(string action, long id, string head, string? decision = null)
    {
        var arguments = new JsonObject
        {
            ["action"] = action,
            ["id"] = id,
            ["head"] = head,
        };
        if (decision is not null)
        {
            arguments["decision"] = decision;
        }

        return arguments;
    }
}
