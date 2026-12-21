using System.Text;
using System.Text.Json;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace Eng.Tests;

[TestClass]
public class WorkerTests
{
    private static readonly JsonSerializerOptions Wire = new() { PropertyNamingPolicy = JsonNamingPolicy.CamelCase };
    private static readonly PytestRuntime Runtime = new("/project", "/env/python", "/env", "3.15", "9", "plugin");

    [TestMethod]
    [DataRow(0, false, false)]
    [DataRow(1, true, false)]
    [DataRow(2, true, true)]
    [DataRow(3, true, true)]
    [DataRow(4, true, true)]
    [DataRow(5, true, true)]
    public void NativeExitAfterCompletePhases(int exit, bool failed, bool gap)
    {
        var directory = Directory.CreateTempSubdirectory();
        try
        {
            var phases = Encoding.UTF8.GetBytes(string.Concat(new[] { "setup", "call", "teardown" }
                .Select(p => JsonSerializer.Serialize(new PhaseReport("run", "case", p, "passed", false), Wire) + "\n")));
            File.WriteAllBytes(Path.Combine(directory.FullName, "phases.jsonl"), phases);
            var session = new PytestSession("run", Runtime, ["case"], exit, exit, WorkerObservation.Hash(phases),
                [Path.Join(directory.FullName, "test_case.py")]);
            File.WriteAllText(Path.Combine(directory.FullName, "session.json"), JsonSerializer.Serialize(session, Wire));
            var observed = WorkerObservation.Read(directory.FullName, "models", "run", Runtime,
                ["case"], 0, 1, new(exit, true));
            Assert.AreEqual(exit, observed.Exit);
            Assert.AreEqual(failed, observed.Failed);
            Assert.AreEqual(gap, observed.Gaps.Length > 0);
        }
        finally
        {
            directory.Delete(true);
        }
    }

    [TestMethod]
    public async Task LockedProjectKeepsTheNativeLaunchContract()
    {
        var work = Directory.CreateTempSubdirectory();
        try
        {
            var order = new PytestOrder("/repo", "Store/tests", "local", "test", "batch", "tool", "hash",
                Runtime, new() { ["isolated"] = ["test.py::test_name[--option]"] });
            var calls = 0;
            var result = await PytestExecution.ExecuteAsync(order, work.FullName, start =>
            {
                calls++;
                Assert.IsFalse(start.UseShellExecute);
                Assert.AreEqual("uv", start.FileName);
                CollectionAssert.AreEqual(new[] { "run", "--locked", "--project", ".", "python", "-m", "pytest" },
                    start.ArgumentList.Take(7).ToArray());
                Assert.IsFalse(start.ArgumentList.Any(arg => arg.Contains("--option", StringComparison.Ordinal)));
                Assert.IsFalse(start.Environment.ContainsKey("CI_ENG_LOG"));
                Assert.AreEqual("batch:isolated", start.Environment["CI_PYTEST_TICKET"]);
                throw new FileNotFoundException("Missing uv");
            });
            Assert.AreEqual(1, calls);
            Assert.AreEqual("incomplete", result.Status);
            Assert.IsNull(result.Execution!.Workers.Single().Exit);
        }
        finally
        {
            work.Delete(true);
        }
    }

    [TestMethod]
    public async Task NoSuccessFromAnUnfinishedDrain()
    {
        using var log = new MemoryStream();
        using var source = new Delayed();
        var drain = ProcessRunner.DrainAsync(source, log);
        Assert.IsFalse(drain.IsCompleted);
        source.Release.SetResult();
        Assert.IsTrue(await drain);
        CollectionAssert.AreEqual("done"u8.ToArray(), log.ToArray());
    }

    private sealed class Delayed : MemoryStream
    {
        public TaskCompletionSource Release { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);

        public override async Task CopyToAsync(Stream destination, int bufferSize, CancellationToken cancellationToken)
        {
            await Release.Task;
            await destination.WriteAsync("done"u8.ToArray(), cancellationToken);
        }
    }
}
