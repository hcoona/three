using System.Text.Json;
using WorkflowDelivery.CI.Callers;
using WorkflowDelivery.Platform;

namespace WorkflowDelivery.Repository;

internal sealed record PythonQueryTools(string Uv, string Interpreter, string Dotnet);
internal sealed record PythonGroupPreparationRequest(MaterializedEndpoint Basis,
    MaterializedEndpoint Candidate, bool Full, string ScopePath, string ControlSources,
    string Scratch, PythonQueryTools Tools, PythonPytestOperation Operation, int DeadlineSeconds);
internal sealed record PythonPreparationCommand(NativeCommand Command, NativeCommandResult Result);
internal sealed record PythonGroupPreparationResult(PythonGroupRequest Request,
    PythonPreparationCommand[] Commands);

internal sealed class PythonGroupPreparationException(string scratch,
    PythonPreparationCommand[] commands, string? missingOutput = null) : IOException(
        missingOutput is not null ? $"Python query preparation failed: {missingOutput}." :
            "Python query preparation failed: " +
            $"{Path.GetFileName(commands[^1].Command.Executable)} " +
            $"{commands[^1].Command.Arguments[0]}, " +
            NativeDiagnostic.Describe(commands[^1].Result))
{
    internal string DiagnosticsPath { get; } = Path.Combine(scratch, "preparation-failure.json");
    internal PythonPreparationCommand[] Commands { get; } = commands;

    internal void WriteDiagnostics(TextWriter error)
    {
        RunnerLog.Write(error, Message, CiCallerTransfer.MessagePrefix);
        try
        {
            using var diagnostics = new FileStream(DiagnosticsPath,
                FileMode.CreateNew, FileAccess.Write, FileShare.None);
            JsonSerializer.Serialize(diagnostics, Commands,
                TransferJson.Default.PythonPreparationCommandArray);
            RunnerLog.Write(error, $"Original diagnostics: {DiagnosticsPath}",
                CiCallerTransfer.MessagePrefix);
        }
        catch (Exception failure) when (failure is IOException or UnauthorizedAccessException)
        {
            RunnerLog.Write(error, "Original preparation diagnostics could not be retained.",
                CiCallerTransfer.MessagePrefix);
        }
    }
}

// Prepare native tools only. The existing group reader selects work and the executor runs it.
internal static class PythonGroupPreparation
{
    internal static Task<PythonGroupPreparationResult> PrepareAsync(
        PythonGroupPreparationRequest request, CancellationToken token) =>
        PrepareAsync(request, NativeProcess.ExecuteAsync, token);

    internal static async Task<PythonGroupPreparationResult> PrepareAsync(
        PythonGroupPreparationRequest request,
        Func<NativeCommand, CancellationToken, Task<NativeCommandResult>> execute,
        CancellationToken token)
    {
        token.ThrowIfCancellationRequested();
        string scratch = Absolute(request.Scratch), sources = Absolute(request.ControlSources);
        string before = Absolute(request.Basis.Directory),
            after = Absolute(request.Candidate.Directory);
        _ = Absolute(request.ScopePath);
        PythonQueryTools tools = request.Tools;
        foreach (string path in new[] { tools.Uv, tools.Interpreter, tools.Dotnet })
            _ = Absolute(path);
        if (request.DeadlineSeconds <= 0 || !Directory.Exists(sources) ||
            !Directory.Exists(before) || !Directory.Exists(after) ||
            !Directory.Exists(scratch) || Directory.EnumerateFileSystemEntries(scratch).Any() ||
            OwnedPath.Overlap(scratch, before) || OwnedPath.Overlap(scratch, after) ||
            OwnedPath.Overlap(scratch, sources) ||
            request.Full && request.Basis.Reference != request.Candidate.Reference)
            throw new InvalidDataException(
                "Python preparation requires exact endpoints and fresh external state.");
        foreach (MaterializedEndpoint endpoint in new[] { request.Basis, request.Candidate }
                     .Distinct())
        {
            await GitMaterialization.BindAsync(endpoint.Directory, endpoint.Reference, token);
        }
        var commands = new List<PythonPreparationCommand>();
        PythonGroupEndpoint basis = await EndpointAsync(request.Basis, "basis");
        PythonGroupEndpoint candidate = await EndpointAsync(request.Candidate, "candidate");
        token.ThrowIfCancellationRequested();
        return new(new(basis, candidate, request.Full, request.ScopePath), commands.ToArray());

        async Task<PythonGroupEndpoint> EndpointAsync(MaterializedEndpoint endpoint, string name)
        {
            string state = Path.Combine(scratch, name);
            Directory.CreateDirectory(state);
            Dictionary<string, string?> environment = EnvironmentFor(state);
            environment["UV_PROJECT_ENVIRONMENT"] = Path.Combine(state, "query-tools");
            // Keep this same owned tool/HOME context when native backend queries invoke NBGV.
            await RunAsync(tools.Dotnet, endpoint.Directory, ["tool", "restore"], environment);
            await RunAsync(tools.Uv, endpoint.Directory, ["sync", "--frozen", "--only-group",
                "dev", "--only-group", "workflow-delivery-python", "--no-editable", "--python",
                tools.Interpreter], environment);
            string helper = Path.Combine(state, "query-tools", OperatingSystem.IsWindows()
                ? "Scripts/python.exe" : "bin/python");
            if (!File.Exists(helper))
                throw new PythonGroupPreparationException(scratch, commands.ToArray(),
                    $"missing {name} helper interpreter");
            environment["UV_PROJECT_ENVIRONMENT"] = Path.Combine(state, "activity-environment");
            return new(endpoint, new(new(endpoint.Directory, tools.Uv, tools.Interpreter, helper,
                Path.Combine(sources, "passive.py")),
                Path.Combine(sources, "pytest_configuration.py"),
                Path.Combine(sources, "packages.py"), request.Operation), environment);
        }

        async Task RunAsync(string executable, string directory, string[] arguments,
            IReadOnlyDictionary<string, string?> environment)
        {
            token.ThrowIfCancellationRequested();
            var command = new NativeCommand(executable, directory, arguments,
                request.DeadlineSeconds, new Dictionary<string, string?>(environment,
                    StringComparer.Ordinal), InheritEnvironment: false);
            NativeCommandResult result = await execute(command, token);
            commands.Add(new(command, result));
            token.ThrowIfCancellationRequested();
            if (!result.Succeeded || result.Error is not null)
                throw new PythonGroupPreparationException(scratch, commands.ToArray());
        }

        Dictionary<string, string?> EnvironmentFor(string state)
        {
            var environment = new Dictionary<string, string?>(StringComparer.Ordinal);
            foreach (string name in new[] { "SystemRoot", "WINDIR", "PATHEXT" })
                environment[name] = System.Environment.GetEnvironmentVariable(name);
            string home = Path.Combine(state, "home"), temporary = Path.Combine(state, "temporary");
            Directory.CreateDirectory(home);
            Directory.CreateDirectory(temporary);
            string system = OperatingSystem.IsWindows()
                ? System.Environment.GetFolderPath(System.Environment.SpecialFolder.System)
                : "/usr/bin";
            environment["PATH"] = string.Join(Path.PathSeparator, new[] { tools.Dotnet,
                tools.Interpreter, tools.Uv }
                .Select(Path.GetDirectoryName).Append(system).Append(OperatingSystem.IsWindows()
                    ? system : "/bin").Distinct(StringComparer.Ordinal));
            environment["HOME"] = home;
            environment["USERPROFILE"] = home;
            environment["DOTNET_CLI_HOME"] = home;
            // First run under a fresh CLI home otherwise persists its tools path to the user PATH.
            environment["DOTNET_ADD_GLOBAL_TOOLS_TO_PATH"] = "false";
            environment["XDG_CONFIG_HOME"] = Path.Combine(home, "config");
            environment["XDG_CACHE_HOME"] = Path.Combine(home, "cache");
            environment["XDG_DATA_HOME"] = Path.Combine(home, "data");
            environment["TMPDIR"] = temporary;
            environment["TEMP"] = temporary;
            environment["TMP"] = temporary;
            environment["LANG"] = "C.UTF-8";
            environment["LC_ALL"] = "C.UTF-8";
            environment["UV_CACHE_DIR"] = Path.Combine(state, "uv-cache");
            environment["UV_PYTHON_DOWNLOADS"] = "never";
            // Ambient system settings are outside this default request; UV ignores them.
            environment["UV_NO_SYSTEM_CONFIG"] = "1";
            environment["UV_NO_PROGRESS"] = "1";
            environment["PYTHONNOUSERSITE"] = "1";
            environment["PYTHONSAFEPATH"] = "1";
            environment["PYTHONDONTWRITEBYTECODE"] = "1";
            return environment;
        }
    }

    private static string Absolute(string path) => Path.IsPathFullyQualified(path) &&
        Path.TrimEndingDirectorySeparator(Path.GetFullPath(path)) == path ? path :
        throw new InvalidDataException(
            "Python preparation paths must be canonical absolute paths.");
}
