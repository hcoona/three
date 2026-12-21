namespace Eng.Tests;

[TestClass]
public sealed class ChangeTests
{
    [TestMethod]
    [DataRow("warning")]
    [DataRow("truncated")]
    [DataRow("unsupported")]
    [DataRow("omitted")]
    [DataRow("inconsistent")]
    [DataRow("traversal")]
    [DataRow("unmerged")]
    [DataRow("sparse")]
    [DataRow("mismatch")]
    [DataRow("invalid-utf8")]
    [DataRow("failed")]
    [DataRow("duplicate")]
    [DataRow("abbreviated")]
    [DataRow("pending")]
    public async Task PartialDiffCannotBecomeAnEmptyPlan(string fault)
    {
        var id = new string('c', 40);
        Task<ProcessOutput> Run(string cwd, string program, params string[] args)
        {
            Assert.AreEqual("git", program);
            Assert.AreEqual("--no-replace-objects", args[0]);
            Assert.AreEqual("--no-optional-locks", args[1]);
            ProcessOutput output = args[2] switch
            {
                "rev-parse" => Workspace.Output(fault == "abbreviated" ? "cafe\n" : id + "\n"),
                "cat-file" => Workspace.Output("commit\n"),
                "ls-tree" => Workspace.Output(fault == "omitted" ? "x\0old\0" : "x\0"),
                "ls-files" => Workspace.Output(fault switch
                {
                    "unmerged" => "M x\0",
                    "sparse" => "S x\0",
                    "mismatch" => "H y\0",
                    _ => "H x\0",
                }),
                "status" when fault == "pending" => Workspace.Output("MM x"),
                "diff" => fault switch
                {
                    "warning" => Workspace.Output("", stderr: "warning: incomplete"),
                    "truncated" => Workspace.Output("M\0x", 1),
                    "unsupported" => Workspace.Output("R100\0x\0y\0", 1),
                    "failed" => Workspace.Output("M\0x\0", 2),
                    "inconsistent" => Workspace.Output("", 1),
                    "traversal" => Workspace.Output("M\0a/../x\0", 1),
                    "duplicate" => Workspace.Output("M\0x\0M\0x\0", 1),
                    "invalid-utf8" => new(1, [77, 0, 0xff, 0], ""),
                    _ => Workspace.Output("M\0x\0", 1),
                },
                _ => throw new AssertFailedException(args[2]),
            };
            return Task.FromResult(output);
        }

        Result Unused(string _) => throw new AssertFailedException("Lookup after a failed scan.");
        var result = await Planning.ReadAsync(new("HEAD", true), ".", Run, new HashSet<RepoPath> { new("x") },
            Unused, new([], [], []), null);
        Assert.AreEqual("incomplete", result.Status);
        Assert.AreEqual("planning-unavailable", result.Diagnostics.Single().Code);
        Assert.IsNull(result.Plan);
        Assert.IsNull(result.Impact);
        Assert.IsNull(result.Trace);
        Assert.IsNull(result.Snapshot);
    }
}
