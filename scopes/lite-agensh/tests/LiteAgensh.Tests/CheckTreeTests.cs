using System.Diagnostics;
using System.Text.Json;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace LiteAgensh.Tests;

[TestClass]
public sealed partial class CheckTreeTests
{
    private const string Work = "LITE_V2_TEST_CHECK_DIR";
    private const string Child = "LITE_V2_TEST_CHECK_DESCENDANT";
    private static readonly string[] Stages = ["first", "next"];

    [TestMethod]
    public Task DeadlineStopsTheTreeAndTheAttempt() =>
        ExerciseAsync(nameof(DeadlineStopsTheTreeAndTheAttempt), true);

    [TestMethod]
    public Task ParentExitAloneCannotAdmitTheNextCommand() =>
        ExerciseAsync(nameof(ParentExitAloneCannotAdmitTheNextCommand), false);

    [TestMethod]
    public Task ExplicitIsolationSettlesBeforeTheNextCommand() =>
        ExerciseAsync(nameof(ExplicitIsolationSettlesBeforeTheNextCommand), false);

    private static string[] Arguments(string method, string results) =>
        [
            typeof(CheckTreeTests).Assembly.Location,
            "--filter",
            $"FullyQualifiedName={typeof(CheckTreeTests).FullName}.{method}",
            "--results-directory",
            results,
        ];

    private static async Task ExerciseAsync(string method, bool timeout)
    {
        // Like the proposal interleaving fixture, launch this test assembly
        // as a controlled child. Only the outer invocation starts finalize.
        if (Environment.GetEnvironmentVariable(Work) is { } directory)
        {
            await CommandAsync(directory, method, timeout).ConfigureAwait(false);
            return;
        }

        using var fixture = new V2RunFixture();
        var commands = Stages.Select(name => new
        {
            executable = "dotnet",
            arguments = Arguments(method, Path.Combine(fixture.State, name)),
            timeoutSeconds = 10,
        });
        await fixture
            .PrepareAsync($"finalChecks: {JsonSerializer.Serialize(commands)}\n")
            .ConfigureAwait(false);
        var initialized = await fixture.InitAsync().ConfigureAwait(false);
        Assert.IsTrue(initialized.Ok, initialized.Message);
        var run = RunContext.Open(fixture.State);
        run.Store.Write(db =>
            db.Execute(
                "UPDATE epochs SET phase='Quiescent', stop_reason='Paused' "
                    + "WHERE epoch=(SELECT MAX(epoch) FROM epochs)"
            )
        );
        var start = new ProcessStartInfo("dotnet")
        {
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            ArgumentList = { typeof(Application).Assembly.Location, "finalize", "--state", fixture.State },
        };
        start.Environment[Work] = fixture.State;
        using var process = Process.Start(start)
            ?? throw new InvalidOperationException("Could not launch finalize.");
        var output = process.StandardOutput.ReadToEndAsync();
        var error = process.StandardError.ReadToEndAsync();
        try
        {
            await process
                .WaitForExitAsync()
                .WaitAsync(TimeSpan.FromSeconds(45))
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

        var raw = await output.ConfigureAwait(false);
        var detail = await error.ConfigureAwait(false);
        Assert.AreEqual(0, process.ExitCode, $"{raw} {detail}");
        using var response = JsonDocument.Parse(raw);
        var result = response.RootElement.GetProperty("data");
        var saved = TrySave(method, () => Observe(fixture, method, result));
        Assert.IsTrue(File.Exists(Path.Combine(fixture.State, "ready")));
        Assert.AreEqual(timeout ? "Failed" : "Passed", result.GetProperty("verdict").GetString());
        Assert.AreEqual(run.BaseCommit, result.GetProperty("targetOid").GetString());
        Assert.AreEqual(
            timeout ? 1L : 2L,
            fixture.Scalar("SELECT COUNT(*) FROM verification_runs WHERE stage='final'")
        );
        Assert.AreEqual(
            timeout ? "TimedOut" : "Passed",
            fixture.Scalar("SELECT status FROM verification_runs ORDER BY id LIMIT 1")
        );
        Assert.AreEqual(
            timeout ? 1L : 0L,
            fixture.Scalar("SELECT COUNT(*) FROM verification_runs WHERE exit_code IS NULL")
        );
        Assert.AreEqual(
            "Stopped",
            fixture.Scalar("SELECT state FROM effect_scopes WHERE scope_id='verify'")
        );
        Assert.AreEqual(!timeout, File.Exists(Path.Combine(fixture.State, "continued")));
        using var released = File.Open(Path.Combine(fixture.State, "lease"), FileMode.Open);
        Assert.AreEqual(
            timeout ? 0L : 2L,
            fixture.Scalar(
                "SELECT COUNT(*) FROM verification_runs WHERE stage='final' "
                    + "AND status='Passed' AND exit_code=0"
            )
        );
        Assert.IsTrue(saved);
    }

    private static ProcessStartInfo Descendant(
        string directory,
        string method,
        bool isolated,
        bool connected = false
    )
    {
        var start = new ProcessStartInfo("dotnet")
        {
            UseShellExecute = false,
            RedirectStandardOutput = !connected,
            RedirectStandardError = !connected,
        };
        if (isolated)
        {
            start.InheritedHandles = [];
        }
        foreach (var arg in Arguments(method, Path.Combine(directory, "descendant")))
        {
            start.ArgumentList.Add(arg);
        }
        start.Environment[Child] = "yes";
        return start;
    }

    private static async Task CommandAsync(string directory, string method, bool timeout)
    {
        var lease = Path.Combine(directory, "lease");
        var ready = Path.Combine(directory, "ready");
        if (Environment.GetEnvironmentVariable(Child) == "yes")
        {
            // Signal only after taking an exclusive lease. Outlive both
            // command deadlines unless the runner settles its descendants.
            using var held = File.Create(lease);
            File.WriteAllText(ready, "held");
            await Task.Delay(TimeSpan.FromMinutes(1)).ConfigureAwait(false);
            return;
        }
        if (File.Exists(ready))
        {
            using var released = File.Open(lease, FileMode.Open);
            File.WriteAllText(Path.Combine(directory, "continued"), "released");
            return;
        }

        // The lease must outlive the parent, not the parent's pipe writers.
        // On Windows, redirecting the standard streams alone does not
        // exclude additional inheritable handles from the child.
        var isolated = method == nameof(ExplicitIsolationSettlesBeforeTheNextCommand)
            || (OperatingSystem.IsWindows() && !timeout);
        var start = Descendant(directory, method, isolated);
        using var child = Process.Start(start)
            ?? throw new InvalidOperationException("Could not launch check descendant.");
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(9));
        while (!File.Exists(ready))
        {
            Assert.IsFalse(child.HasExited, "Check descendant exited before taking its lease.");
            await Task.Delay(20, deadline.Token).ConfigureAwait(false);
        }
        if (timeout)
        {
            await child.WaitForExitAsync().ConfigureAwait(false);
        }
    }
}
