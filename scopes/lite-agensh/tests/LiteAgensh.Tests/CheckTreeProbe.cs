using System.Diagnostics;
using System.Globalization;
using System.Text.Json;
using Microsoft.Data.Sqlite;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace LiteAgensh.Tests;

public sealed partial class CheckTreeTests
{
    private const string Probe = "LITE_V2_TEST_PIPE_PROBE";
    private const string Capture = "LITE_V2_TEST_CHECK_CAPTURE";

    private static bool TrySave(string method, Func<object> observe)
    {
        if (Environment.GetEnvironmentVariable(Capture) is not { } folder)
        {
            return true; // Only the supplemental launcher collects observations.
        }

        try
        {
            var sample = observe();
            using var stream = File.Open(Path.Combine(folder, method + ".json"), FileMode.CreateNew);
            JsonSerializer.Serialize(stream, sample);
            return true;
        }
        catch (Exception error) when (
            error is IOException or UnauthorizedAccessException or SqliteException
                or InvalidOperationException or KeyNotFoundException or JsonException
        )
        {
            // Run the original assertions first. Missing evidence also fails reconciliation.
            return false;
        }
    }

    private static bool Released(string directory)
    {
        var lease = Path.Combine(directory, "lease");
        try
        {
            using var file = File.Open(lease, FileMode.Open);
            return true;
        }
        catch (IOException) when (File.Exists(lease))
        {
            return false;
        }
    }

    private static object Observe(V2RunFixture fixture, string method, JsonElement result)
    {
        using var db = fixture.OpenDatabase();
        using var query = db.CreateCommand();
        query.CommandText =
            "SELECT status, exit_code FROM verification_runs WHERE stage='final' ORDER BY id LIMIT 3";
        using var reader = query.ExecuteReader();
        var commands = new List<object>();
        while (reader.Read())
        {
            commands.Add(new
            {
                status = reader.GetString(0),
                exit = reader.IsDBNull(1) ? (long?)null : reader.GetInt64(1),
            });
        }

        return new
        {
            method,
            ready = File.Exists(Path.Combine(fixture.State, "ready")),
            continued = File.Exists(Path.Combine(fixture.State, "continued")),
            released = File.Exists(Path.Combine(fixture.State, "lease")) && Released(fixture.State),
            verdict = result.GetProperty("verdict").GetString(),
            scope = fixture.Scalar("SELECT state FROM effect_scopes WHERE scope_id='verify'"),
            commands,
        };
    }

    [TestMethod]
    public async Task OutputOwnershipIsIndependentOfTheChildLease()
    {
        const string method = nameof(OutputOwnershipIsIndependentOfTheChildLease);
        if (Environment.GetEnvironmentVariable(Work) is { } directory)
        {
            await ProbeCommandAsync(directory, method).ConfigureAwait(false);
            return;
        }

        var ordinary = await SampleAsync(method, "default").ConfigureAwait(false);
        var isolated = await SampleAsync(method, "isolated").ConfigureAwait(false);
        var connected = await SampleAsync(method, "connected").ConfigureAwait(false);
        var saved = TrySave(method, () => new { method, @default = ordinary, isolated, connected });
        // Redirection alone is an observation, not an assumption about the OS.
        Assert.IsTrue(isolated[0] && isolated[1]);
        Assert.IsFalse(connected[0] || connected[1]);
        Assert.IsTrue(saved);
    }

    [TestMethod]
    public async Task ReleaseFailureStillWaitsForOwnedWork()
    {
        using var fixture = new V2RunFixture();
        Directory.CreateDirectory(fixture.State); // Cannot write the signal over a directory.
        var interrupted = new InvalidOperationException("Interrupted probe");
        var waitFailure = new IOException("Join failed");
        var gate = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var called = false;
        Task Join()
        {
            called = true;
            return gate.Task;
        }

        var stopping = ReleaseAndJoinAsync(fixture.State, Join, 10, interrupted);
        var waiting = called && !stopping.IsCompleted;
        if (called)
        {
            gate.SetException(waitFailure);
        }
        Assert.IsTrue(waiting, "Release failure bypassed the wait.");
        var error = await Assert.ThrowsExactlyAsync<AggregateException>(() => stopping)
            .ConfigureAwait(false);
        Assert.HasCount(3, error.InnerExceptions);
        Assert.AreSame(interrupted, error.InnerExceptions[0]);
        Assert.IsTrue(error.InnerExceptions[1] is IOException or UnauthorizedAccessException);
        Assert.AreSame(waitFailure, error.InnerExceptions[2]);
    }

    private static async Task ReleaseAndJoinAsync(
        string path,
        Func<Task> join,
        int seconds,
        Exception? interrupted
    )
    {
        // Even if the file cannot be created, the controlled child has
        // its own deadline. Still wait, without hiding earlier failures.
        var errors = new List<Exception>();
        try
        {
            File.WriteAllText(path, "stop");
        }
        catch (Exception error)
        {
            errors.Add(error);
        }

        try
        {
            await join().WaitAsync(TimeSpan.FromSeconds(seconds)).ConfigureAwait(false);
        }
        catch (Exception error)
        {
            errors.Add(error);
        }

        if (errors.Count != 0)
        {
            if (interrupted is not null)
            {
                errors.Insert(0, interrupted);
            }
            throw new AggregateException(errors);
        }
    }

    private static async Task SignalAsync(string path)
    {
        using var limit = new CancellationTokenSource(TimeSpan.FromSeconds(10));
        while (!File.Exists(path))
        {
            await Task.Delay(20, limit.Token).ConfigureAwait(false);
        }
    }

    private static async Task ProbeCommandAsync(string directory, string method)
    {
        var release = Path.Combine(directory, "release");
        if (Environment.GetEnvironmentVariable(Child) == "yes")
        {
            using (File.Create(Path.Combine(directory, "lease")))
            {
                File.WriteAllText(Path.Combine(directory, "ready"), "held");
                await SignalAsync(release).ConfigureAwait(false);
            }
            File.WriteAllText(Path.Combine(directory, "ack"), "released");
            return;
        }

        var mode = Environment.GetEnvironmentVariable(Probe);
        var start = Descendant(directory, method, mode == "isolated", mode == "connected");
        using var child = Process.Start(start)
            ?? throw new InvalidOperationException("Could not launch probe descendant.");
        try
        {
            File.WriteAllText(
                Path.Combine(directory, "pid"),
                child.Id.ToString(CultureInfo.InvariantCulture)
            );
            File.WriteAllText(Path.Combine(directory, "started"), "started");
            await SignalAsync(Path.Combine(directory, "joined")).ConfigureAwait(false);
        }
        catch (Exception error)
        {
            await ReleaseAndJoinAsync(release, () => child.WaitForExitAsync(), 10, error)
                .ConfigureAwait(false);
            throw;
        }
    }

    private static async Task<bool[]> SampleAsync(string method, string mode)
    {
        using var fixture = new V2RunFixture();
        var directory = fixture.State;
        Directory.CreateDirectory(directory);
        var start = new ProcessStartInfo("dotnet")
        {
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
        };
        foreach (var arg in Arguments(method, Path.Combine(directory, "parent")))
        {
            start.ArgumentList.Add(arg);
        }
        start.Environment[Work] = directory;
        start.Environment[Probe] = mode;
        using var parent = Process.Start(start)
            ?? throw new InvalidOperationException("Could not launch probe parent.");
        Process? child = null;
        Task drained = Task.CompletedTask;
        bool[] sample;
        Exception? interrupted = null;
        try
        {
            parent.StandardInput.Close();
            // Read the streams directly, not with Process.Begin*ReadLine:
            // WaitForExitAsync must not wait for the output pumps here.
            var output = parent.StandardOutput.BaseStream.CopyToAsync(Stream.Null);
            var error = parent.StandardError.BaseStream.CopyToAsync(Stream.Null);
            drained = Task.WhenAll(output, error);
            await Task.WhenAll(
                SignalAsync(Path.Combine(directory, "started")),
                SignalAsync(Path.Combine(directory, "ready"))
            ).ConfigureAwait(false);
            // Take the wait handle while the launching parent still owns the child.
            var pid = int.Parse(
                File.ReadAllText(Path.Combine(directory, "pid")),
                CultureInfo.InvariantCulture
            );
            child = Process.GetProcessById(pid);
            _ = child.Handle;
            Assert.IsFalse(child.HasExited);
            Assert.IsFalse(Released(directory));
            File.WriteAllText(Path.Combine(directory, "joined"), "joined");
            await parent.WaitForExitAsync().WaitAsync(TimeSpan.FromSeconds(10)).ConfigureAwait(false);
            Assert.AreEqual(0, parent.ExitCode);
            try
            {
                await drained.WaitAsync(TimeSpan.FromSeconds(2)).ConfigureAwait(false);
            }
            catch (TimeoutException)
            {
                // Sample pending reads; both must still finish after release.
            }
            sample = [output.IsCompletedSuccessfully, error.IsCompletedSuccessfully];
            Assert.IsFalse(Released(directory));
            Assert.IsFalse(child.HasExited);
        }
        catch (Exception error)
        {
            interrupted = error;
            throw;
        }
        finally
        {
            using (child)
            {
                Task Join() => Task.WhenAll(
                    parent.WaitForExitAsync(),
                    child?.WaitForExitAsync() ?? Task.CompletedTask,
                    drained
                );
                await ReleaseAndJoinAsync(Path.Combine(directory, "release"), Join, 15, interrupted)
                    .ConfigureAwait(false);
            }
        }
        Assert.IsTrue(File.Exists(Path.Combine(directory, "ack")));
        using var released = File.Open(Path.Combine(directory, "lease"), FileMode.Open);
        return sample;
    }
}
