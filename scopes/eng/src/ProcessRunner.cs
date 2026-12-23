using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;

namespace Eng;

internal sealed record ProcessOutput(int? ExitCode, byte[] Output, string Error);

internal delegate Task<ProcessOutput> RunProcess(string cwd, string executable, params string[] arguments);

internal static class ProcessRunner
{
    // Match shutil.which on Linux. A regular file may be ineligible for
    // this account even if another permission class has an execute bit.
    [DllImport("libc", EntryPoint = "access", ExactSpelling = true)]
    private static extern int Access([MarshalAs(UnmanagedType.LPUTF8Str)] string path, int mode);

    private static bool Executable(string path)
    {
        const int execute = 1; // POSIX X_OK
        return File.Exists(path) && (!OperatingSystem.IsLinux() || Access(path, execute) == 0);
    }

    internal static string? ActiveProgram(string name)
    {
        var paths = (Environment.GetEnvironmentVariable("PATH") ?? "").Split(Path.PathSeparator);
        return paths.Select(dir => Path.Combine(dir, name)).FirstOrDefault(Executable);
    }

    public static Task<ProcessOutput> RunAsync(string cwd, string executable, params string[] arguments) =>
        ExchangeAsync(cwd, executable, null, arguments);

    internal static async Task<ProcessOutput> ExchangeAsync(string cwd, string executable, byte[]? input,
        params string[] arguments)
    {
        var start = new ProcessStartInfo(executable)
        {
            WorkingDirectory = cwd,
            UseShellExecute = false,
            RedirectStandardInput = input != null,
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

        async Task SendAsync(byte[] bytes)
        {
            using var writer = child.StandardInput;
            await writer.BaseStream.WriteAsync(bytes);
        }

        // Start both drains before writing a potentially large inventory.
        var output = CollectAsync(executable, child.StandardOutput.BaseStream, child.StandardError, ExitAsync());
        if (input != null)
        {
            try
            {
                await SendAsync(input);
            }
            catch (IOException ex)
            {
                await output;
                return new(null, [], $"Cannot send input to {executable}. {ex.Message}");
            }
        }
        return await output;
    }

    // Reserve once. If the response is lost, an empty or previous marker
    // must not associate an old report with this order.
    internal static void Reserve(string marker, byte[] order)
    {
        using var file = File.Open(marker, FileMode.CreateNew);
        file.Write(Encoding.ASCII.GetBytes(EvidenceJson.Digest(order)));
    }

    // Long-running native tests stream logs to the host, not to the JSON
    // channel. Keep draining after a log write failure and retain the exit.
    internal static Task<NativeCompletion> SuperviseAsync(ProcessStartInfo start) => SuperviseAsync(start, null);

    internal static async Task<NativeCompletion> SuperviseAsync(ProcessStartInfo start, Stream? transcript)
    {
        using var child = Process.Start(start) ?? throw new IOException("Worker was not started.");
        using var outputLog = Console.OpenStandardError();
        using var errorLog = Console.OpenStandardError();
        var stdout = DrainAsync(child.StandardOutput.BaseStream, transcript ?? outputLog);
        var stderr = DrainAsync(child.StandardError.BaseStream, errorLog);
        await child.WaitForExitAsync();
        var drained = await Task.WhenAll(stdout, stderr);
        return new(child.ExitCode, drained.All(success => success));
    }

    internal static async Task<bool> DrainAsync(Stream source, Stream destination)
    {
        try
        {
            await source.CopyToAsync(destination);
            return true;
        }
        catch (IOException)
        {
            try
            {
                await source.CopyToAsync(Stream.Null);
            }
            catch (IOException)
            {
                source.Close();
            }
            return false;
        }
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
