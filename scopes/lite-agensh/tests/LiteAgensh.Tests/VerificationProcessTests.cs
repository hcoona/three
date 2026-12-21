using System.Diagnostics;
using System.Text.Json.Nodes;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace LiteAgensh.Tests;

[TestClass]
public sealed class VerificationProcessTests
{
    [TestMethod]
    public async Task FinalizeRunsRealCheckAgainstLabeledHeadAndSettlesVerifyScope()
    {
        using var fixture = new V2RunFixture();
        await fixture
            .PrepareAsync(
                """
                finalChecks:
                  - executable: git
                    arguments: [rev-parse, HEAD]
                    timeoutSeconds: 10

                """
            )
            .ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        run.Store.Write(db =>
            db.Execute(
                "UPDATE epochs SET phase = 'Quiescent', stop_reason = 'Paused' WHERE epoch "
                    + "= (SELECT MAX(epoch) FROM epochs)"
            )
        );

        // Exercise the executable boundary so its spawned child enters LiteAgensh Main.
        var start = new ProcessStartInfo("dotnet")
        {
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            UseShellExecute = false,
        };
        start.Environment["GIT_DIR"] = Path.Combine(fixture.State, "unrelated.git");
        start.Environment["GIT_WORK_TREE"] = fixture.State;
        start.Environment["GIT_INDEX_FILE"] = Path.Combine(fixture.State, "unrelated.index");
        start.ArgumentList.Add(typeof(Application).Assembly.Location);
        start.ArgumentList.Add("finalize");
        start.ArgumentList.Add("--state");
        start.ArgumentList.Add(fixture.State);
        using var process = Process.Start(start)
            ?? throw new InvalidOperationException("Could not launch the CLI.");
        var output = process.StandardOutput.ReadToEndAsync();
        var error = process.StandardError.ReadToEndAsync();
        try
        {
            await process
                .WaitForExitAsync()
                .WaitAsync(TimeSpan.FromSeconds(30))
                .ConfigureAwait(false);
        }
        finally
        {
            if (!process.HasExited)
            {
                process.Kill(entireProcessTree: true);
                await process.WaitForExitAsync().ConfigureAwait(false);
            }
        }

        var rawReply = await output.ConfigureAwait(false);
        var diagnostic = await error.ConfigureAwait(false);
        Assert.AreEqual(0, process.ExitCode, $"Reply: {rawReply}. Error: {diagnostic}");
        var reply = JsonNode.Parse(rawReply);
        Assert.IsTrue(reply!["ok"]!.GetValue<bool>());
        Assert.AreEqual("Passed", reply["data"]!["verdict"]!.GetValue<string>());
        Assert.AreEqual(run.BaseCommit, reply["data"]!["targetOid"]!.GetValue<string>());
        Assert.AreEqual(
            "Stopped",
            fixture.Scalar("SELECT state FROM effect_scopes WHERE scope_id = 'verify'")
        );
        Assert.AreEqual(
            "Paused",
            fixture.Scalar(
                "SELECT stop_reason FROM epochs WHERE epoch = (SELECT MAX(epoch) FROM epochs)"
            )
        );
        Assert.AreEqual(
            0L,
            fixture.Scalar("SELECT exit_code FROM verification_runs WHERE stage = 'final'")
        );
        Assert.AreEqual(
            run.BaseCommit,
            fixture.Scalar("SELECT commit_oid FROM verification_runs WHERE stage = 'final'")
        );
        var log = (string)
            fixture.Scalar("SELECT log_path FROM verification_runs WHERE stage = 'final'")!;
        Assert.AreEqual(
            run.BaseCommit,
            (await File.ReadAllTextAsync(log).ConfigureAwait(false)).Trim()
        );
    }
}
