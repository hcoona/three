using System.IO.Pipes;
using System.Text.Json.Nodes;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace LiteAgensh.Tests;

[TestClass]
public sealed class CoordinatorPipeTests
{
    [TestMethod]
    public async Task ForwardingChecksTheTurnAndDrainsSilentClients()
    {
        using var fixture = new V2RunFixture();
        await fixture.PrepareAsync("workerCount: 1\n").ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        var oid = await ProposalRecoveryTests
            .CommitFileAsync(fixture, run.PeerPath("worker1"), "forwarded.txt")
            .ConfigureAwait(false);
        var peer = new ControlledPeer("session");
        var controller = new EpochController(
            run,
            new ControlledPeers((_, _) => peer),
            new NoChecks()
        );
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(20));
        using var lifetime = new CancellationTokenSource();
        using var address = LocalPipeName.Coordinator(run);
        var logical = "lite-agensh-" + run.Id;
        var path = Path.Combine(Path.GetTempPath(), "CoreFxPipe_" + logical);
        await using var silent = new NamedPipeClientStream(
            ".",
            OperatingSystem.IsWindows() ? logical : address.Name,
            PipeDirection.InOut,
            PipeOptions.Asynchronous | PipeOptions.CurrentUserOnly
        );
        var epoch = controller.RunAsync(lifetime.Token);
        try
        {
            await peer.Started.Task.WaitAsync(deadline.Token).ConfigureAwait(false);
            var channel = await peer.Bound.Task.WaitAsync(deadline.Token).ConfigureAwait(false);
            if (OperatingSystem.IsLinux() && path == Path.GetFullPath(path))
                Assert.AreEqual(
                    UnixFileMode.UserRead | UnixFileMode.UserWrite,
                    File.GetUnixFileMode(path)
                );
            await silent.ConnectAsync(deadline.Token).ConfigureAwait(false);

            var input = new JsonObject { ["action"] = "open", ["title"] = "Forwarded" };
            Task<JsonObject> OpenAsync(long token) =>
                CoordinatorPipe.ForwardAsync(
                    run,
                    "worker1",
                    token,
                    "proposal_mutate",
                    input,
                    deadline.Token
                );

            var pending = run.Store.Write(db =>
                CausalLog.Append(db, "owner", "message", "Check", immediate: true)
            );
            var cursor = fixture.Scalar("SELECT inflight_imm FROM peers");
            var stale = await Assert
                .ThrowsExactlyAsync<RunError>(() => OpenAsync(channel + 1))
                .ConfigureAwait(false);
            Assert.AreEqual("stale", stale.Code);
            Assert.AreEqual(cursor, fixture.Scalar("SELECT inflight_imm FROM peers"));
            Assert.AreEqual(0L, fixture.Scalar("SELECT count(*) FROM proposals"));
            Assert.AreEqual(pending, fixture.Scalar("SELECT max(seq) FROM causal_log"));

            var reply = await OpenAsync(channel).ConfigureAwait(false);
            Assert.AreEqual(oid, reply["result"]!["headOid"]!.GetValue<string>());
            Assert.AreEqual(
                pending,
                reply["immediate"]!.AsArray().Single()!["seq"]!.GetValue<long>()
            );
            Assert.AreEqual(
                1L,
                fixture.Scalar("SELECT count(*) FROM proposals WHERE author='worker1'")
            );
            Assert.AreEqual(oid, fixture.Scalar("SELECT head_oid FROM proposals"));
            Assert.AreEqual(
                1L,
                fixture.Scalar("SELECT count(*) FROM causal_log WHERE kind='proposal'")
            );
            Assert.AreEqual(pending + 1, fixture.Scalar("SELECT inflight_imm FROM peers"));
        }
        finally
        {
            await lifetime.CancelAsync().ConfigureAwait(false);
            await epoch.WaitAsync(TimeSpan.FromSeconds(20)).ConfigureAwait(false);
        }

        var remaining = await silent.ReadAsync(new byte[1], deadline.Token).ConfigureAwait(false);
        Assert.AreEqual(0, remaining);
        using var ownership = run.AcquireController();
        Assert.AreEqual("Paused", run.Status()["stopReason"]!.GetValue<string>());
        Assert.AreEqual(1L, fixture.Scalar("SELECT count(*) FROM proposals"));
        Assert.AreEqual(0L, fixture.Scalar("SELECT count(*) FROM peers WHERE chan_token>0"));
        if (OperatingSystem.IsLinux() && path == Path.GetFullPath(path))
            Assert.IsFalse(Path.Exists(path));
    }
}
