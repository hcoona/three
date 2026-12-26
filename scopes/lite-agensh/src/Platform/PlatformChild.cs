using System.Diagnostics;
using System.IO.Pipes;
using System.Reflection;
using System.Text;
using System.Text.Json;

namespace LiteAgensh;

internal static class PlatformChild
{
    internal const string BootstrapArgument = "__lite-platform-child";
    internal const string VerificationArgument = "__lite-verification-runner";
    internal static readonly UTF8Encoding Utf8 = new(false);

    internal static ProcessStartInfo Self(params string[] arguments)
    {
        var executable = Environment.ProcessPath
            ?? throw new RunError("scope_unavailable", "The executable path is unavailable.");
        var start = new ProcessStartInfo(executable) { UseShellExecute = false };
        if (
            Path.GetFileNameWithoutExtension(executable)
                .Equals("dotnet", StringComparison.OrdinalIgnoreCase)
        )
        {
            start.ArgumentList.Add(Assembly.GetExecutingAssembly().Location);
        }

        foreach (var argument in arguments)
        {
            start.ArgumentList.Add(argument);
        }

        return start;
    }

    internal static async Task<int> RunAsync(string[] arguments)
    {
        if (
            arguments is not [BootstrapArgument, var endpoint]
            || !Guid.TryParseExact(endpoint, "N", out _)
        )
        {
            return 1;
        }

        if (!OperatingSystem.IsWindows())
        {
            PosixScope.CreateSession();
            if (OperatingSystem.IsLinux())
            {
                PosixScope.SetChildSubreaper();
            }
        }

        using var connect = new CancellationTokenSource(TimeSpan.FromSeconds(15));
        using var pipes = LocalPipeName.Child(endpoint);
        await using var input = Client(pipes.Name + "-i", PipeDirection.In);
        await using var output = Client(pipes.Name + "-o", PipeDirection.Out);
        await using var error = Client(pipes.Name + "-e", PipeDirection.Out);
        await Task.WhenAll(
                input.ConnectAsync(connect.Token),
                output.ConnectAsync(connect.Token),
                error.ConnectAsync(connect.Token)
            )
            .ConfigureAwait(false);
        await output.WriteAsync(new byte[] { 1 }, connect.Token).ConfigureAwait(false);
        await output.FlushAsync(connect.Token).ConfigureAwait(false);
        using var stdin = new StreamReader(input, Utf8, leaveOpen: true);
        using var stdout = new StreamWriter(output, Utf8, leaveOpen: true) { AutoFlush = true };
        using var stderr = new StreamWriter(error, Utf8, leaveOpen: true) { AutoFlush = true };

        try
        {
            var line = await stdin.ReadLineAsync(connect.Token).ConfigureAwait(false);
            if (line is null)
            {
                return 1;
            }

            var command = JsonSerializer.Deserialize<LaunchRequest>(line)
                ?? throw new InvalidDataException("Missing child launch request.");
            if (command.Executable == VerificationArgument)
            {
                await output.WriteAsync(new byte[] { 1 }).ConfigureAwait(false);
                return await VerificationRunnerFactory
                    .ServeAsync(stdin, stdout, command)
                    .ConfigureAwait(false);
            }

            Process started;
            try
            {
                started = Process.Start(command.ToStartInfo())
                    ?? throw new InvalidOperationException("Process creation returned no child.");
            }
            catch (System.ComponentModel.Win32Exception exception)
            {
                await stderr.WriteLineAsync(exception.Message).ConfigureAwait(false);
                await output.WriteAsync(new byte[] { 0 }).ConfigureAwait(false);
                return 125;
            }

            using var process = started;
            await output.WriteAsync(new byte[] { 1 }).ConfigureAwait(false);
            using var forward = new CancellationTokenSource();
            var inTask = ForwardInputAsync(stdin, process.StandardInput, forward.Token);
            var outTask = PumpAsync(process.StandardOutput, stdout, CancellationToken.None);
            var errorTask = PumpAsync(process.StandardError, stderr, CancellationToken.None);

            await process.WaitForExitAsync().ConfigureAwait(false);
            if (!OperatingSystem.IsWindows())
            {
                using var cleanup = new CancellationTokenSource(TimeSpan.FromSeconds(5));
                await PosixScope
                    .ClearDescendantsAsync(Environment.ProcessId, cleanup.Token)
                    .ConfigureAwait(false);
            }

            await forward.CancelAsync().ConfigureAwait(false);
            await inTask.ConfigureAwait(false);
            await Task.WhenAll(outTask, errorTask).ConfigureAwait(false);
            return process.ExitCode;
        }
        catch (Exception exception) when (exception is not OperationCanceledException)
        {
            await stderr.WriteLineAsync(exception.Message).ConfigureAwait(false);
            return 125;
        }
    }

    private static NamedPipeClientStream Client(string name, PipeDirection direction) =>
        new(".", name, direction, PipeOptions.Asynchronous | PipeOptions.CurrentUserOnly);

    private static async Task ForwardInputAsync(
        StreamReader source,
        StreamWriter destination,
        CancellationToken token
    )
    {
        try
        {
            await PumpAsync(source, destination, token).ConfigureAwait(false);
        }
        catch (IOException)
        {
            // A child can close stdin while the owner is still writing.
        }
        catch (OperationCanceledException) when (token.IsCancellationRequested) { }
        finally
        {
            destination.Close();
        }
    }

    private static async Task PumpAsync(
        TextReader source,
        TextWriter destination,
        CancellationToken token
    )
    {
        var buffer = new char[4096];
        int count;
        while ((count = await source.ReadAsync(buffer.AsMemory(), token).ConfigureAwait(false)) > 0)
        {
            await destination.WriteAsync(buffer.AsMemory(0, count), token).ConfigureAwait(false);
            await destination.FlushAsync(token).ConfigureAwait(false);
        }
    }
}

internal sealed record LaunchRequest(
    string Executable,
    string[] Arguments,
    string Directory,
    Dictionary<string, string?> Environment
)
{
    internal static LaunchRequest From(ProcessStartInfo start) =>
        new(
            start.FileName,
            [.. start.ArgumentList],
            start.WorkingDirectory,
            new(start.Environment)
        );

    internal ProcessStartInfo ToStartInfo()
    {
        var start = new ProcessStartInfo(Executable)
        {
            WorkingDirectory = Directory,
            UseShellExecute = false,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            CreateNoWindow = true,
        };
        foreach (string argument in Arguments)
        {
            start.ArgumentList.Add(argument);
        }

        start.Environment.Clear();
        foreach (var item in Environment)
        {
            start.Environment.Add(item.Key, item.Value);
        }

        return start;
    }
}
