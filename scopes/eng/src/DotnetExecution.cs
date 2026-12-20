using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace Eng;

internal sealed record DotnetHost(string Path, string Digest, string Version);
internal sealed record DotnetOrder(string Checkout, string Candidate, string Attempt, string Invocation,
    string Project, string ProjectHash, string Framework, string Directory, DotnetHost Host,
    string Tool, string AssemblyHash, string RestoreHash, string BuildHash, string Assembly,
    string TargetHash, string PayloadHash, string Runner, string[] ListCommand, string[] MethodsCommand,
    string ListingHash, string MethodsHash, string[] Cases);
internal sealed record DotnetReceipt(DotnetOrder Order, string[] Command, int? NativeExit, bool Drained,
    string? OutputHash);

internal static class DotnetExecution
{
    public static async Task<Result> RunAsync(Stream input)
    {
        try
        {
            using var buffer = new MemoryStream();
            await input.CopyToAsync(buffer);
            var bytes = buffer.ToArray();
            var order = SnapshotJson.Decode<DotnetOrder>(bytes);
            await ValidateAsync(order, bytes);
            return await ExecuteAsync(order);
        }
        catch (Exception ex) when (ex is InvalidDataException or JsonException)
        {
            return Result.Error(new("invalid-execution", ex.Message));
        }
        catch (Exception ex) when (Paths.IsAccessError(ex))
        {
            return Result.Error(new("execution-unavailable", ex.Message));
        }
    }

    internal static void Require(bool condition, string observation)
    {
        if (!condition)
        {
            throw new InvalidDataException($"Missing or different .NET {observation}.");
        }
    }

    internal static string Hash(string file)
    {
        using var stream = File.OpenRead(file);
        return Convert.ToHexStringLower(SHA256.HashData(stream));
    }

    private static async Task<string> ReadAsync(string program, params string[] args)
    {
        var result = await ProcessRunner.RunAsync(Environment.CurrentDirectory, program, args);
        if (result.ExitCode != 0 || result.Error != "")
        {
            throw new IOException($"Cannot verify {Path.GetFileName(program)} {args[0]}.");
        }
        return new UTF8Encoding(false, true).GetString(result.Output).TrimEnd('\r', '\n');
    }

    // Match shutil.which on Linux. A regular file may be ineligible for
    // this account even if another permission class has an execute bit.
    [DllImport("libc", EntryPoint = "access", ExactSpelling = true)]
    private static extern int Access([MarshalAs(UnmanagedType.LPUTF8Str)] string path, int mode);

    private static bool Executable(string path)
    {
        const int execute = 1; // POSIX X_OK
        return File.Exists(path) && (!OperatingSystem.IsLinux() || Access(path, execute) == 0);
    }

    private static async Task ValidateAsync(DotnetOrder order, byte[] bytes)
    {
        var root = Environment.CurrentDirectory;
        var tool = typeof(DotnetExecution).Assembly.Location;
        Require(order.Tool == tool && Hash(tool) == order.AssemblyHash, "supervisor");
        Require(order.Checkout == root && !string.IsNullOrWhiteSpace(order.Attempt)
            && Guid.TryParseExact(order.Invocation, "N", out _), "subject");
        // Local verification includes tracked edits, new projects and unborn worktrees.
        var local = order.Candidate == "worktree";
        Require(local || order.Candidate.Length is 40 or 64 && order.Candidate.All(char.IsAsciiHexDigitLower),
            "candidate");
        string[] revision = local ? [] : ["HEAD"];
        var git = await ReadAsync("git", ["--no-replace-objects", "--no-optional-locks", "rev-parse",
            "--show-toplevel", .. revision]);
        Require(git == (local ? root : $"{root}\n{order.Candidate}"), "checkout");

        var host = order.Host;
        var paths = (Environment.GetEnvironmentVariable("PATH") ?? "").Split(Path.PathSeparator);
        var active = paths.Select(dir => Path.Combine(dir, "dotnet")).FirstOrDefault(Executable);
        Require(Path.IsPathFullyQualified(host.Path) && host.Path == active && Hash(active) == host.Digest,
            "dotnet executable");
        Require(host.Version.Length > 0 && await ReadAsync(host.Path, "--version") == host.Version, "SDK");
        TestTarget.Verify(order, bytes);
    }

    internal static string[] Arguments(string runner, string assembly, string directory) => runner == "vstest"
        ? ["vstest", assembly, "--Logger:trx;LogFileName=tests.trx", $"--ResultsDirectory:{directory}"]
        : [assembly, "--results-directory", directory, "--report-trx", "--report-trx-filename", "tests.trx"];

    private static async Task<Result> ExecuteAsync(DotnetOrder order)
    {
        var start = new ProcessStartInfo(order.Host.Path)
        {
            WorkingDirectory = Environment.CurrentDirectory,
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
        };
        foreach (var arg in Arguments(order.Runner, order.Assembly, order.Directory))
        {
            start.ArgumentList.Add(arg);
        }

        var output = Path.Join(order.Directory, "tests.trx");
        Require(!Path.Exists(output) && new FileInfo(output).LinkTarget == null, "fresh report");
        using (File.Open(Path.Join(order.Directory, "test.started"), FileMode.CreateNew)) { }
        var problems = new List<Diagnostic>();
        void Gap(string reason) => problems.Add(new("dotnet-incomplete", reason, order.Project));
        NativeCompletion? process = null;
        string? digest = null;
        try
        {
            process = await ProcessRunner.SuperviseAsync(start);
            var file = new FileInfo(output);
            if (file.LinkTarget == null && file.Exists && file.Length > 0)
            {
                digest = Hash(output);
            }
            else
            {
                Gap("Missing native test report.");
            }
        }
        catch (Exception ex) when (Paths.IsAccessError(ex) || ex is Win32Exception)
        {
            Gap(process == null ? "Test command unavailable." : "Cannot close the test report.");
        }
        if (process?.Exit is int code && code != 0)
        {
            problems.Add(new("dotnet-failed", $"{order.Runner} exited {code}.", order.Project));
            if (code is < 0 or >= 128)
            {
                Gap("Possible native interruption.");
            }
        }
        if (process is { Drained: false })
        {
            Gap("Incomplete test streams.");
        }
        return new([.. problems], DotnetExecution: new(order, [start.FileName, .. start.ArgumentList],
            process?.Exit, process?.Drained ?? false, digest));
    }
}
