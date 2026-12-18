using System.Text;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace Eng.Tests;

[TestClass]
public class CompletionTests
{
    private const string Empty = """{"components":{},"groups":{},"jointContracts":{}}""";

    private sealed class DelayedStream(string suffix) : MemoryStream
    {
        public TaskCompletionSource Release { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);

        public override async Task CopyToAsync(Stream destination, int bufferSize, CancellationToken cancellationToken)
        {
            await destination.WriteAsync(Encoding.UTF8.GetBytes(Empty), cancellationToken);
            await Release.Task;
            await destination.WriteAsync(Encoding.UTF8.GetBytes(suffix), cancellationToken);
        }
    }

    [TestMethod]
    [DataRow(null)]
    [DataRow("Orders")]
    public async Task CompleteDocumentBeforeFailedExit(string? query)
    {
        using var stdout = new MemoryStream(Encoding.UTF8.GetBytes(Empty));
        using var stderr = new StringReader("failed");
        var exit = new TaskCompletionSource<int>(TaskCreationOptions.RunContinuationsAsynchronously);
        var ws = new Workspace { PendingExport = ProcessRunner.CollectAsync("pkl", stdout, stderr, exit.Task) };
        var result = ws.Run(query);
        Assert.AreEqual(1, ws.Exports);
        Assert.IsFalse(result.IsCompleted);
        Assert.IsEmpty(ws.Visits);
        exit.SetResult(23);
        var rejected = await result;
        Assert.AreEqual("incomplete", rejected.Status);
        Assert.Contains("23", rejected.Diagnostics.Single().Message);
        Assert.AreEqual(0, ws.Scans);
        Assert.IsEmpty(ws.Visits);
    }

    [TestMethod]
    [DataRow(null, "", "ok")]
    [DataRow(null, "{}", "incomplete")]
    [DataRow(null, "{", "incomplete")]
    [DataRow("package.json", "", "ok")]
    [DataRow("package.json", "{}", "incomplete")]
    [DataRow("package.json", "{", "incomplete")]
    public async Task SuccessfulExitBeforeLastBytes(string? query, string suffix, string status)
    {
        using var stdout = new DelayedStream(suffix);
        using var stderr = new StringReader("information");
        var ws = new Workspace { PendingExport = ProcessRunner.CollectAsync("pkl", stdout, stderr, Task.FromResult(0)) };
        ws.Add("package.json", """{"type":"module"}""");
        var result = ws.Run(query);
        Assert.AreEqual(1, ws.Exports);
        Assert.IsFalse(result.IsCompleted);
        Assert.AreEqual(0, ws.Scans);
        Assert.IsEmpty(ws.Visits);
        stdout.Release.SetResult();
        Assert.AreEqual(status, (await result).Status);
        Assert.AreEqual(status == "ok" && query == null ? 1 : 0, ws.Scans);
    }
}
