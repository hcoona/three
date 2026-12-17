using System.ComponentModel;
using System.Diagnostics;

namespace Eng;

internal sealed record ProcessOutput(int? ExitCode, byte[] Output, string Error);

internal delegate Task<ProcessOutput> RunProcess(string cwd, string executable, params string[] arguments);

internal static class ProcessRunner
{
    public static async Task<ProcessOutput> RunAsync(string cwd, string executable, params string[] arguments)
    {
        var start = new ProcessStartInfo(executable)
        {
            WorkingDirectory = cwd,
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
        };
        foreach (var argument in arguments)
        {
            start.ArgumentList.Add(argument);
        }

        using var child = new Process { StartInfo = start };
        try
        {
            child.Start();
        }
        catch (Exception ex) when (ex is Win32Exception or IOException or UnauthorizedAccessException)
        {
            return new(null, [], $"Could not start {executable}. {ex.Message}");
        }

        async Task<int> ExitAsync()
        {
            await child.WaitForExitAsync();
            return child.ExitCode;
        }

        return await CollectAsync(executable, child.StandardOutput.BaseStream, child.StandardError, ExitAsync());
    }

    // Never wait for exit with a full pipe, or trust bytes before exit.
    internal static async Task<ProcessOutput> CollectAsync(string executable, Stream standardOutput,
        TextReader standardError, Task<int> exit)
    {
        using var output = new MemoryStream();
        try
        {
            var stdout = standardOutput.CopyToAsync(output);
            var stderr = standardError.ReadToEndAsync();
            await Task.WhenAll(stdout, stderr, exit);
            return new(await exit, output.ToArray(), (await stderr).TrimEnd());
        }
        catch (IOException ex)
        {
            return new(null, output.ToArray(), $"Cannot read {executable} output. {ex.Message}");
        }
    }
}
