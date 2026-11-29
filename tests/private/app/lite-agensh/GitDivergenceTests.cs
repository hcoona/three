using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace LiteAgensh.Tests;

[TestClass]
public sealed class GitDivergenceTests
{
    [TestMethod]
    [DataRow(false, DisplayName = "Conflicting merge leaves a clean LF worktree")]
    [DataRow(true, DisplayName = "Conflicting merge leaves a clean CRLF worktree")]
    public async Task DivergentConflictsLeaveTargetAndCheckTreeUsable(bool autoCrlf)
    {
        using var fixture = new V2RunFixture();
        await fixture.PrepareAsync(autoCrlf: autoCrlf).ConfigureAwait(false);
        // The scenario requires an actual conflict even if the user selects a union merge driver.
        var info = Directory.CreateDirectory(Path.Combine(fixture.Repository, ".git", "info"));
        var attributes = Path.Combine(info.FullName, "attributes");
        await File.WriteAllTextAsync(attributes, "seed.txt merge=text\n")
            .ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        await fixture.GitAsync("switch", "--create", "operator").ConfigureAwait(false);
        var target = await ReplaceSeedAsync(fixture, fixture.Repository, "operator contribution")
            .ConfigureAwait(false);
        var head = await ReplaceSeedAsync(fixture, run.PeerPath("worker1"), "peer contribution")
            .ConfigureAwait(false);
        await fixture
            .GitAsync("update-ref", run.TargetRef, target, run.BaseCommit)
            .ConfigureAwait(false);
        var git = new GitWorkspace(fixture.Repository);

        var error = Assert.ThrowsExactly<RunError>(() => git.PrepareCandidate(run, target, head));

        Assert.AreEqual("conflict", error.Code);
        Assert.AreEqual(target, git.ResolveTarget(run));
        Assert.AreEqual(
            target,
            await fixture.GitInAsync(run.CheckPath, "rev-parse", "HEAD").ConfigureAwait(false)
        );
        Assert.AreEqual(
            "",
            await fixture.GitInAsync(run.CheckPath, "status", "--porcelain").ConfigureAwait(false)
        );
        Assert.AreEqual(
            "operator contribution",
            (
                await File.ReadAllTextAsync(Path.Combine(fixture.Repository, "seed.txt"))
                    .ConfigureAwait(false)
            ).Trim()
        );
        Assert.AreEqual(
            run.BaseCommit,
            await fixture.GitAsync("rev-parse", "refs/heads/main").ConfigureAwait(false)
        );
    }

    [TestMethod]
    public async Task CrissCrossHistoryCannotChooseAnArbitraryMergeBase()
    {
        using var fixture = new V2RunFixture();
        await fixture.PrepareAsync().ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        var tree = await fixture.GitAsync("rev-parse", "HEAD^{tree}").ConfigureAwait(false);
        var first = await fixture
            .GitAsync("commit-tree", tree, "-p", run.BaseCommit, "-m", "Side one")
            .ConfigureAwait(false);
        var second = await fixture
            .GitAsync("commit-tree", tree, "-p", run.BaseCommit, "-m", "Side two")
            .ConfigureAwait(false);
        var head = await fixture
            .GitAsync("commit-tree", tree, "-p", first, "-p", second, "-m", "Merge one")
            .ConfigureAwait(false);
        var target = await fixture
            .GitAsync("commit-tree", tree, "-p", second, "-p", first, "-m", "Merge two")
            .ConfigureAwait(false);
        await fixture
            .GitAsync("update-ref", run.TargetRef, target, run.BaseCommit)
            .ConfigureAwait(false);
        var git = new GitWorkspace(fixture.Repository);

        var proposalRead = Assert.ThrowsExactly<RunError>(() => git.ProposalDiff(run, head));
        var integration = Assert.ThrowsExactly<RunError>(() =>
            git.PrepareCandidate(run, target, head)
        );

        Assert.AreEqual("ambiguous_base", proposalRead.Code);
        Assert.AreEqual("ambiguous_base", integration.Code);
        Assert.AreEqual(target, git.ResolveTarget(run));
        Assert.AreEqual(
            run.BaseCommit,
            await fixture.GitInAsync(run.CheckPath, "rev-parse", "HEAD").ConfigureAwait(false)
        );
    }

    private static async Task<string> ReplaceSeedAsync(
        V2RunFixture fixture,
        string directory,
        string content
    )
    {
        await File.WriteAllTextAsync(Path.Combine(directory, "seed.txt"), content + "\n")
            .ConfigureAwait(false);
        await fixture.GitInAsync(directory, "add", "seed.txt").ConfigureAwait(false);
        await fixture.GitInAsync(directory, "commit", "-m", content).ConfigureAwait(false);
        return await fixture.GitInAsync(directory, "rev-parse", "HEAD").ConfigureAwait(false);
    }
}
