using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace LiteAgensh.Tests;

[TestClass]
public sealed class RunAdmissionTests
{
    [TestMethod]
    [DataRow("durationSeconds: 0\n", DisplayName = "Nonpositive duration")]
    [DataRow("workerCount: 1\nworkerCount: 2\n", DisplayName = "Duplicate key")]
    [DataRow("goal: inline text\n", DisplayName = "Inline goal")]
    [DataRow("nativePermissionPolicy: unrestricted\n", DisplayName = "Invalid permission policy")]
    [DataRow("---\nworkerCount: 1\n", DisplayName = "Multiple documents")]
    [DataRow("finalChecks: [null]\n", DisplayName = "Null check")]
    public async Task InvalidYamlLeavesNoRunState(string yaml)
    {
        using var run = new V2RunFixture();
        await run.PrepareAsync(yaml).ConfigureAwait(false);
        var refs = await run.GitAsync("show-ref").ConfigureAwait(false);

        var reply = await run.InitAsync().ConfigureAwait(false);

        Assert.IsFalse(reply.Ok, reply.Message);
        Assert.AreEqual("invalid_config", reply.Code);
        Assert.IsFalse(Directory.Exists(run.State));
        Assert.AreEqual(refs, await run.GitAsync("show-ref").ConfigureAwait(false));
    }

    [TestMethod]
    public async Task ExistingPartialStateIsNeverAdopted()
    {
        using var run = new V2RunFixture();
        await run.PrepareAsync().ConfigureAwait(false);
        Directory.CreateDirectory(run.State);
        var sentinel = Path.Combine(run.State, "unrelated.txt");
        await File.WriteAllTextAsync(sentinel, "keep").ConfigureAwait(false);

        var initialize = await run.InitAsync().ConfigureAwait(false);
        var activate = await run.CommandAsync("run").ConfigureAwait(false);
        var cleanup = await run.CommandAsync("cleanup").ConfigureAwait(false);
        Assert.IsFalse(initialize.Ok);
        Assert.AreEqual("already_exists", initialize.Code);
        Assert.IsFalse(activate.Ok);
        Assert.AreEqual("incomplete", activate.Code);
        Assert.IsFalse(cleanup.Ok);
        Assert.AreEqual("incomplete", cleanup.Code);
        Assert.IsFalse(File.Exists(Path.Combine(run.State, "run.sqlite")));
        Assert.AreEqual("keep", await File.ReadAllTextAsync(sentinel).ConfigureAwait(false));
    }

    [TestMethod]
    public async Task MissingStateIsNeverCreatedByStatus()
    {
        using var run = new V2RunFixture();
        await run.PrepareAsync().ConfigureAwait(false);

        var reply = await run.CommandAsync("status").ConfigureAwait(false);

        Assert.IsFalse(reply.Ok, reply.Message);
        Assert.AreEqual("incomplete", reply.Code);
        Assert.IsFalse(Directory.Exists(run.State));
    }

    [TestMethod]
    public async Task InitializationSnapshotsInputsAndLeavesUserCheckoutUntouched()
    {
        using var run = new V2RunFixture();
        await run.PrepareAsync("workerCount: 3\n").ConfigureAwait(false);
        var baseCommit = await run.GitAsync("rev-parse", "HEAD").ConfigureAwait(false);
        var goal = await File.ReadAllTextAsync(run.Goal).ConfigureAwait(false);
        var seed = Path.Combine(run.Repository, "seed.txt");
        await File.WriteAllTextAsync(seed, "operator's uncommitted edits\n").ConfigureAwait(false);
        await File.WriteAllTextAsync(
                Path.Combine(run.Repository, "AGENTS.md"),
                "Operator instructions\n"
            )
            .ConfigureAwait(false);

        var reply = await run.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(reply.Ok, reply.Message);
        await File.WriteAllTextAsync(run.Goal, "Changed external file").ConfigureAwait(false);
        await File.WriteAllTextAsync(run.Configuration, "workerCount: 0").ConfigureAwait(false);

        var status = await run.CommandAsync("status").ConfigureAwait(false);
        Assert.IsTrue(status.Ok, status.Message);
        Assert.AreEqual("Idle", status.Data!["phase"]!.GetValue<string>());
        Assert.AreEqual(baseCommit, run.Scalar("SELECT value FROM meta WHERE key = 'base_commit'"));
        Assert.AreEqual("0", run.Scalar("SELECT value FROM meta WHERE key = 'meter'"));
        Assert.AreEqual(
            3L,
            run.Scalar("SELECT COUNT(*) FROM peers WHERE base_cursor = 0 AND imm_cursor = 0")
        );
        Assert.AreEqual(goal, run.Scalar("SELECT value FROM meta WHERE key = 'goal'"));
        var targetRef = status.Data["targetRef"]!.GetValue<string>();
        Assert.AreEqual(
            baseCommit,
            await run.GitAsync("rev-parse", targetRef).ConfigureAwait(false)
        );
        Assert.AreEqual(
            "refs/heads/main",
            await run.GitAsync("symbolic-ref", "HEAD").ConfigureAwait(false)
        );
        Assert.AreEqual(baseCommit, await run.GitAsync("rev-parse", "HEAD").ConfigureAwait(false));
        Assert.AreEqual(
            "operator's uncommitted edits\n",
            await File.ReadAllTextAsync(seed).ConfigureAwait(false)
        );
        Assert.AreEqual(
            "Operator instructions\n",
            await File.ReadAllTextAsync(Path.Combine(run.Repository, "AGENTS.md"))
                .ConfigureAwait(false)
        );
    }
}
