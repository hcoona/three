using System.Diagnostics;
using System.Text.Json;

namespace Eng;

internal sealed record PytestRuntime(string Directory, string Executable, string Prefix, string Python,
    string Pytest, string Plugin, string? EnrollmentHash = null);
internal sealed record PytestOrder(string Checkout, string Project, string Candidate, string Attempt,
    string Invocation, string Tool, string AssemblyHash, PytestRuntime Runtime, Dictionary<string, string[]> Assignments);
internal sealed record PytestDiscovery(string Invocation, PytestRuntime Runtime, string[][] Cases, string[] Modules,
    string[] Gaps, int Finish, int Returned);
internal sealed record PytestBatch(PytestOrder Order, WorkerObservation[] Workers);

// The order, not the workers that happened to reply, selects a layout.
internal static class PytestSlots
{
    internal static IReadOnlyList<string> First { get; } = ["repository", "independent"];
    internal static IReadOnlyList<string> Second { get; } = ["models", "companion"];

    internal static bool Peer(string slot) => slot is "independent" or "companion";

    internal static bool Valid(bool shared, HashSet<string> slots) => shared
        ? slots.SetEquals(["repository", "models"])
            || slots.SetEquals(["repository", "independent", "models"])
            || slots.SetEquals(First.Concat(Second))
        : slots.SetEquals(["isolated"]);
}

internal static class PytestExecution
{
    internal static async Task<Result> RunAsync(Stream input)
    {
        try
        {
            using var bytes = new MemoryStream();
            await input.CopyToAsync(bytes);
            var order = SnapshotJson.Decode<PytestOrder>(bytes.ToArray());
            var work = Environment.GetEnvironmentVariable("CI_PYTEST_WORK");
            if (work == null || !Path.IsPathFullyQualified(work) || !Directory.Exists(work))
            {
                throw new IOException("Missing private pytest work directory.");
            }
            await ValidateAsync(order, work);
            return await ExecuteAsync(order, work, ProcessRunner.SuperviseAsync);
        }
        catch (Exception ex) when (ex is JsonException or InvalidDataException)
        {
            return Result.Error(new("invalid-execution", ex.Message));
        }
        catch (Exception ex) when (Paths.IsAccessError(ex))
        {
            return Result.Error(new("execution-unavailable", ex.Message));
        }
    }

    internal static async Task ValidateAsync(PytestOrder order, string work)
    {
        var shared = order.Project == ".";
        var slots = order.Assignments.Keys.ToHashSet();

        var tool = typeof(PytestExecution).Assembly.Location;
        if (string.IsNullOrWhiteSpace(order.Attempt) || !Guid.TryParseExact(order.Invocation, "N", out _)
            || !PytestSlots.Valid(shared, slots) || tool != order.Tool
            || WorkerObservation.Hash(File.ReadAllBytes(tool)) != order.AssemblyHash)
        {
            throw new InvalidDataException("Invalid pytest subject, assignments or tool.");
        }

        var runtime = order.Runtime;
        if (!Path.IsPathFullyQualified(order.Checkout)
            || (!shared && (!order.Project.EndsWith("/tests", StringComparison.Ordinal)
                || order.Project.Split('/').Any(p => p is "" or ".." or "." || p.Contains('\\') || Path.IsPathRooted(p))))
            || Path.GetFullPath(order.Project, order.Checkout) != Environment.CurrentDirectory
            || runtime.Directory != Environment.CurrentDirectory || !Path.IsPathFullyQualified(runtime.Executable)
            || !Path.IsPathFullyQualified(runtime.Prefix) || !Path.IsPathFullyQualified(runtime.Plugin)
            || string.IsNullOrWhiteSpace(runtime.Python) || string.IsNullOrWhiteSpace(runtime.Pytest)
            || (shared ? runtime.Executable != Environment.GetEnvironmentVariable("CI_PYTEST_PYTHON")
                : runtime.Prefix != Environment.GetEnvironmentVariable("UV_PROJECT_ENVIRONMENT")
                    || !File.Exists("uv.lock") || Environment.GetEnvironmentVariable("VIRTUAL_ENV") != null))
        {
            throw new InvalidDataException("Different pytest project or environment.");
        }

        // Local test-python can run with pending edits. A merge request must
        // refer to this exact object, even if another commit has the same tree.
        if (order.Candidate != "local")
        {
            var git = await ProcessRunner.RunAsync(order.Checkout, "git", "--no-replace-objects",
                "rev-parse", "--verify", "HEAD");
            if (git.ExitCode != 0 || git.Error != "")
            {
                throw new IOException("Cannot observe the pytest candidate.");
            }
            if (order.Candidate.Length is not (40 or 64)
                || System.Text.Encoding.ASCII.GetString(git.Output).TrimEnd() != order.Candidate)
            {
                throw new InvalidDataException("Different pytest candidate.");
            }
        }

        // Read the native unfiltered inventory, not another discovery run.
        var inventory = SnapshotJson.Decode<PytestDiscovery>(File.ReadAllBytes(Path.Combine(work, "selection.json")));
        var assigned = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (var (slot, nodes) in order.Assignments)
        {
            if (nodes == null || nodes.Length == 0
                || nodes.Any(n => string.IsNullOrEmpty(n) || !assigned.TryAdd(n, slot)))
            {
                throw new InvalidDataException($"Empty or overlapping pytest assignment: {slot}.");
            }
        }
        ModelEnrollment.Verify(order);
        if (inventory.Invocation != order.Invocation || inventory.Runtime != runtime
            || inventory.Finish != 0 || inventory.Returned != 0
            || inventory.Cases.Any(row => row is not [string node, string slot]
                || !assigned.Remove(node, out var actual) || actual != slot)
            || assigned.Count != 0)
        {
            throw new InvalidDataException("Assignments differ from pytest discovery.");
        }
    }

    internal static async Task<Result> ExecuteAsync(PytestOrder order, string work,
        Func<ProcessStartInfo, Task<NativeCompletion>> launch)
    {
        var clock = Stopwatch.StartNew();
        async Task<WorkerObservation> Observe(string slot)
        {
            var directory = Path.Combine(work, slot);
            var ticket = $"{order.Invocation}:{slot}";
            var start = clock.ElapsedMilliseconds;
            NativeCompletion process;
            try
            {
                var command = Prepare(order, work, slot, directory, ticket);
                process = await launch(command);
            }
            catch (Exception ex) when (Paths.IsAccessError(ex) || ex is System.ComponentModel.Win32Exception)
            {
                // A second failure writing stderr must not cancel the
                // ordered consumer or discard a completed neighbor.
                try
                {
                    Console.Error.WriteLine($"Cannot start {slot}: {ex.Message}");
                    process = new(null, false);
                }
                catch (IOException)
                {
                    process = new(null, false, LogFailed: true);
                }
            }
            return WorkerObservation.Read(directory, slot, ticket, order.Runtime, order.Assignments[slot],
                start, clock.ElapsedMilliseconds, process);
        }

        Task<WorkerObservation[]> Wave(IReadOnlyList<string> slots) =>
            Task.WhenAll(slots.Where(order.Assignments.ContainsKey).Select(Observe));

        // Join terminal observations, not successful exits. No worker in
        // the second wave may start while either first channel is draining.
        var workers = new List<WorkerObservation>();
        if (order.Project == ".")
        {
            workers.AddRange(await Wave(PytestSlots.First));
            workers.AddRange(await Wave(PytestSlots.Second));
        }
        else
        {
            workers.Add(await Observe("isolated"));
        }

        var diagnostics = new List<Diagnostic>();
        foreach (var worker in workers)
        {
            if (worker.Failed)
            {
                diagnostics.Add(new("pytest-failed", $"Failed pytest worker: {worker.Slot}."));
            }
            if (worker.Gaps.Length > 0)
            {
                diagnostics.Add(new("pytest-incomplete", $"{worker.Slot}: {string.Join(", ", worker.Gaps)}."));
            }
        }
        return new([.. diagnostics], Execution: new(order, [.. workers]));
    }

    private static ProcessStartInfo Prepare(PytestOrder order, string work, string slot, string directory, string ticket)
    {
        if (Path.Exists(directory))
        {
            throw new IOException($"Used worker directory: {directory}");
        }
        Directory.CreateDirectory(directory);
        using (var manifest = File.Open(Path.Combine(directory, "assigned.json"), FileMode.CreateNew))
        {
            JsonSerializer.Serialize(manifest, order.Assignments[slot]);
        }

        var isolated = slot == "isolated";
        var start = new ProcessStartInfo(isolated ? "uv" : Environment.GetEnvironmentVariable("CI_PYTEST_PYTHON")!)
        {
            UseShellExecute = false,
            WorkingDirectory = Environment.CurrentDirectory,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
        };
        if (isolated)
        {
            foreach (var arg in new[] { "run", "--locked", "--project", ".", "python" })
            {
                start.ArgumentList.Add(arg);
            }
        }
        foreach (var arg in new[] { "-m", "pytest", "-p", "repo.tests.ci_pytest", "-q",
            "-o", $"cache_dir={Path.Combine(directory, "cache")}", "--basetemp", Path.Combine(directory, "tmp") })
        {
            start.ArgumentList.Add(arg);
        }
        if (!isolated)
        {
            start.ArgumentList.Add("-m");
            start.ArgumentList.Add(slot == "repository" ? "not tlc" : "tlc");
        }

        var env = start.Environment;
        env.Remove("CI_PYTEST_WORK");
        env.Remove("CI_PYTEST_PYTHON");
        env.Remove("CI_ENG_LOG");
        env.Remove("CI_TLC_REPORT");
        env["PYTEST_ADDOPTS"] = "";
        env["CI_PYTEST_TICKET"] = ticket;
        env["CI_PYTEST_REPORT"] = Path.Combine(directory, "phases.jsonl");
        if (slot is "repository" or "models")
        {
            env["CI_ENG_LOG"] = Path.GetFullPath(Path.Combine(work, "..", $"eng-{slot}.log"));
        }
        if (slot != "repository")
        {
            env["CI_TLC_REPORT"] = Path.Combine(directory, "tlc.jsonl");
        }
        return start;
    }
}
