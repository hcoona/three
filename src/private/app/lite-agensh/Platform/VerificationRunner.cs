using System.ComponentModel;
using System.Diagnostics;
using System.Text.Json;

namespace LiteAgensh;

internal sealed class VerificationRunnerFactory(RunContext run) : IVerificationRunnerFactory
{
    public async Task<IVerificationRunner> StartAsync(
        long epoch,
        string workingDirectory,
        CancellationToken cancellationToken
    )
    {
        var start = new ProcessStartInfo(PlatformChild.VerificationArgument)
        {
            WorkingDirectory = workingDirectory,
        };

        var scope = await EffectScopes
            .LaunchAsync(run, "verify", start, cancellationToken)
            .ConfigureAwait(false);
        return new Client(scope);
    }

    internal static async Task<int> ServeAsync(
        StreamReader requests,
        StreamWriter responses,
        string directory
    )
    {
        while (await requests.ReadLineAsync().ConfigureAwait(false) is { } line)
        {
            var request = JsonSerializer.Deserialize<Request>(line)
                ?? throw new InvalidDataException("Missing verification request.");
            var result = await ExecuteAsync(directory, request).ConfigureAwait(false);
            await responses.WriteLineAsync(JsonSerializer.Serialize(result)).ConfigureAwait(false);
        }

        return 0;
    }

    private static async Task<VerificationResult> ExecuteAsync(string directory, Request request)
    {
        var start = new LaunchRequest(
            request.Command.Executable,
            request.Command.Arguments,
            directory,
            new ProcessStartInfo().Environment.ToDictionary()
        ).ToStartInfo();
        using var deadline = new CancellationTokenSource(
            TimeSpan.FromSeconds(request.Command.TimeoutSeconds)
        );
        await using var file = new FileStream(
            request.LogPath,
            FileMode.CreateNew,
            FileAccess.Write,
            FileShare.Read,
            4096,
            FileOptions.Asynchronous
        );
        await using var writer = new StreamWriter(file, PlatformChild.Utf8);
        var log = TextWriter.Synchronized(writer);

        try
        {
            if (OperatingSystem.IsWindows())
            {
                await using var command = new ScopedProcess();
                await command
                    .StartAsync(LaunchRequest.From(start), (_, _) => { }, deadline.Token)
                    .ConfigureAwait(false);
                command.StandardInput.Close();
                var capture = Task.WhenAll(
                    CaptureAsync(command.StandardOutput, log),
                    CaptureAsync(command.StandardError, log)
                );
                try
                {
                    await command.WaitForExitAsync(deadline.Token).ConfigureAwait(false);
                    return Completed(command.ExitCode);
                }
                finally
                {
                    await command.StopAsync().ConfigureAwait(false);
                    await capture.WaitAsync(TimeSpan.FromSeconds(5)).ConfigureAwait(false);
                }
            }

            return await ExecutePosixAsync(start, log, deadline.Token).ConfigureAwait(false);
        }
        catch (OperationCanceledException) when (deadline.IsCancellationRequested)
        {
            return new VerificationResult("TimedOut", null);
        }
        catch (CommandLaunchException exception)
        {
            await log.WriteLineAsync(exception.Message).ConfigureAwait(false);
            return new VerificationResult("LaunchFailed", null);
        }
    }

    private static async Task<VerificationResult> ExecutePosixAsync(
        ProcessStartInfo start,
        TextWriter log,
        CancellationToken token
    )
    {
        Process process;
        try
        {
            process = Process.Start(start)
                ?? throw new InvalidOperationException("Process creation returned no command.");
        }
        catch (Win32Exception exception)
        {
            throw new CommandLaunchException(exception.Message);
        }

        using (process)
        {
            process.StandardInput.Close();
            var capture = Task.WhenAll(
                CaptureAsync(process.StandardOutput, log),
                CaptureAsync(process.StandardError, log)
            );
            int exitCode;
            try
            {
                await process.WaitForExitAsync(token).ConfigureAwait(false);
                exitCode = process.ExitCode;
            }
            catch
            {
                await StopPosixCommandAsync(process, capture).ConfigureAwait(false);
                throw;
            }

            await StopPosixCommandAsync(process, capture).ConfigureAwait(false);
            return Completed(exitCode);
        }
    }

    private static async Task StopPosixCommandAsync(Process process, Task capture)
    {
        using var stop = new CancellationTokenSource(TimeSpan.FromSeconds(5));
        try
        {
            if (!process.HasExited)
            {
                try
                {
                    process.Kill();
                }
                catch (InvalidOperationException) when (process.HasExited) { }
            }

            await process.WaitForExitAsync(stop.Token).ConfigureAwait(false);
            await PosixScope
                .ClearDescendantsAsync(Environment.ProcessId, stop.Token)
                .ConfigureAwait(false);
            await capture.WaitAsync(stop.Token).ConfigureAwait(false);
        }
        catch (OperationCanceledException) when (stop.IsCancellationRequested)
        {
            throw EffectScopes.Unsettled("verify command");
        }
    }

    private static VerificationResult Completed(int exitCode) =>
        new(exitCode == 0 ? "Passed" : "Failed", exitCode);

    private static async Task CaptureAsync(TextReader source, TextWriter destination)
    {
        var buffer = new char[4096];
        int count;
        while ((count = await source.ReadAsync(buffer.AsMemory()).ConfigureAwait(false)) > 0)
        {
            await destination.WriteAsync(buffer.AsMemory(0, count)).ConfigureAwait(false);
        }
    }

    private sealed record Request(CheckSpec Command, string LogPath);

    private sealed class Client(ScopedProcess scope) : IVerificationRunner
    {
        private readonly Task<string> diagnostics = scope.StandardError.ReadToEndAsync();
        private bool failed;

        public async Task<VerificationResult> RunAsync(
            CheckSpec command,
            string logPath,
            CancellationToken cancellationToken
        )
        {
            if (failed)
            {
                throw EffectScopes.Unsettled("verify");
            }

            try
            {
                await scope
                    .StandardInput.WriteLineAsync(
                        JsonSerializer.Serialize(new Request(command, logPath)).AsMemory(),
                        cancellationToken
                    )
                    .ConfigureAwait(false);
                var line = await scope
                    .StandardOutput.ReadLineAsync(cancellationToken)
                    .ConfigureAwait(false);
                if (line is null)
                {
                    string detail = await diagnostics
                        .WaitAsync(TimeSpan.FromSeconds(5), cancellationToken)
                        .ConfigureAwait(false);
                    throw new RunError(
                        "scope_unsettled",
                        $"Verification runner stopped before reporting command settlement. {detail}"
                    );
                }

                return JsonSerializer.Deserialize<VerificationResult>(line)
                    ?? throw EffectScopes.Unsettled("verify");
            }
            catch
            {
                failed = true;
                throw;
            }
        }

        public async ValueTask DisposeAsync()
        {
            await scope.DisposeAsync().ConfigureAwait(false);
        }
    }
}

internal sealed class CommandLaunchException(string message) : Exception(message);
