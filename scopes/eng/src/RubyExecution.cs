using System.ComponentModel;
using System.Diagnostics;
using System.Text;
using System.Text.Json;

namespace Eng;

internal sealed record RubyTool(string Path, string Version, string Digest);
internal sealed record RubyExample(string Id, string File, int Line, string Description, string Title);
internal sealed record RubyOrder(string Checkout, string Candidate, string Attempt, string Invocation,
    string Tool, string AssemblyHash, string Project, string ProjectHash, string LockHash,
    RubyTool Ruby, RubyTool Bundle, string Rspec, string ListingHash, RubyExample[] Examples);
internal sealed record RubyReceipt(RubyOrder Order, string[] Command, int? NativeExit, bool Drained,
    string? OutputHash);

// ENG-016: supervise only the actual RSpec run, never a supplied command.
internal static class RubyExecution
{
    internal const string Hook = "repo/tests/ci_rspec.rb";

    public static async Task<Result> RunAsync(Stream input)
    {
        try
        {
            using var buffer = new MemoryStream();
            await input.CopyToAsync(buffer);
            var data = buffer.ToArray();
            var order = SnapshotJson.Decode<RubyOrder>(data);
            var directory = await ValidateAsync(order, data);
            return await RunSuiteAsync(order, directory, data);
        }
        catch (Exception ex) when (ex is InvalidDataException or JsonException or InvalidOperationException)
        {
            return Result.Error(new("invalid-execution", ex.Message));
        }
        catch (Exception ex) when (Paths.IsAccessError(ex))
        {
            return Result.Error(new("execution-unavailable", ex.Message));
        }
    }

    private static void Require(bool valid, string label)
    {
        if (!valid)
        {
            throw new InvalidDataException($"Missing or different Ruby {label}.");
        }
    }

    private static byte[] Read(string path)
    {
        var file = new FileInfo(path);
        Require(file.LinkTarget == null && file.Exists && file.Length > 0, file.Name);
        return File.ReadAllBytes(path);
    }

    private static async Task<string> ProbeAsync(string executable, params string[] args)
    {
        var result = await ProcessRunner.RunAsync(Environment.CurrentDirectory, executable, args);
        Require(result.ExitCode == 0 && result.Error == "", "tool observation");
        return new UTF8Encoding(false, true).GetString(result.Output).TrimEnd('\r', '\n');
    }

    private static void CheckProgram(RubyTool tool, string name) =>
        Require(Path.IsPathFullyQualified(tool.Path) && ProcessRunner.ActiveProgram(name) == tool.Path
            && EvidenceJson.Digest(File.ReadAllBytes(tool.Path)) == tool.Digest
            && !string.IsNullOrWhiteSpace(tool.Version), name);

    private static async Task<string> ValidateAsync(RubyOrder order, byte[] data)
    {
        var root = order.Checkout;
        var tool = typeof(RubyExecution).Assembly.Location;
        Require(order.Tool == tool && EvidenceJson.Digest(Read(tool)) == order.AssemblyHash, "supervisor");
        Require(Path.IsPathFullyQualified(root) && Path.GetFullPath(root) == root
            && Path.GetFileName(root) == "checkout-" + order.Invocation
            && Guid.TryParseExact(order.Invocation, "N", out _) && !string.IsNullOrWhiteSpace(order.Attempt)
            && order.Candidate.Length is 40 or 64 && order.Candidate.All(char.IsAsciiHexDigitLower), "subject");
        var work = Path.GetDirectoryName(root)!;
        var project = new RepoPath(order.Project);
        var files = new Paths(root, new Disk());
        bool Local(RepoPath path) => files.Resolve(path).ForRegistration(path) is { Error: null, Directory: false };
        var directory = Environment.CurrentDirectory;
        Require(project.Parent != RepoPath.Root && project.Name.EndsWith(".gemspec", StringComparison.Ordinal)
            && Local(project) && directory == Path.Join(root, project.Parent.Value)
            && Local(new(Hook)) && Local(project.Parent.Join("Gemfile"))
            && Local(project.Parent.Join("Gemfile.lock")), "project paths");
        Require(data.SequenceEqual(Read(Path.Join(work, "selection.json"))), "order");
        Require(await ProbeAsync("git", "--no-replace-objects", "--no-optional-locks", "rev-parse",
            "--show-toplevel", "HEAD") == $"{root}\n{order.Candidate}", "checkout");
        Require(EvidenceJson.Digest(Read(project.Name)) == order.ProjectHash
            && EvidenceJson.Digest(Read("Gemfile.lock")) == order.LockHash, "inputs");
        var gems = Path.Join(work, "gems");
        string? Env(string key) => Environment.GetEnvironmentVariable(key);
        Require(Env("GEM_HOME") == gems && Env("GEM_PATH") == gems && Env("BUNDLE_FROZEN") == "1"
            && Env("BUNDLE_PATH__SYSTEM") == "true" && Env("BUNDLE_PATH") == null && Env("BUNDLE_WITHOUT") == null
            && Env("BUNDLE_GEMFILE") == Path.Join(directory, "Gemfile") && Env("HOME") == Path.Join(work, "home")
            && Env("SPEC_OPTS") == null && Env("RUBYOPT") == null && Env("RUBYLIB") == null, "environment");
        CheckProgram(order.Ruby, "ruby");
        CheckProgram(order.Bundle, "bundle");
        var version = await ProbeAsync(order.Ruby.Path, "--version");
        Require(version.StartsWith("ruby " + order.Ruby.Version + " ", StringComparison.Ordinal)
            && await ProbeAsync(order.Ruby.Path, order.Bundle.Path, "--version") == order.Bundle.Version, "versions");
        CheckListing(order, work, files);
        return work;
    }

    internal static bool Supported(string version) =>
        version.Split('.') is ["3", { Length: > 0 } minor, { Length: > 0 } patch]
        && minor.All(char.IsAsciiDigit) && patch.All(char.IsAsciiDigit);

    private static void CheckListing(RubyOrder order, string work, Paths files)
    {
        var data = Read(Path.Join(work, "listing.json"));
        Require(EvidenceJson.Digest(data) == order.ListingHash, "listing");
        using var listing = JsonDocument.Parse(data, new JsonDocumentOptions { AllowDuplicateProperties = false });
        var result = listing.RootElement;
        var summary = result.Field("summary");
        var rows = result.Field("examples").Items().ToArray();
        Require(rows.Length > 0 && rows.Length == order.Examples.Length
            && Supported(order.Rspec) && order.Rspec == result.Field("version").Text()
            && summary.Field("example_count").Number() == rows.Length
            && summary.Field("failure_count").Number() == 0
            && summary.Field("pending_count").Number() == 0
            && summary.Field("errors_outside_of_examples_count").Number() == 0, "selection");
        var ids = new HashSet<string>();
        var member = new RepoPath(order.Project).Parent;
        foreach (var (row, item) in rows.Zip(order.Examples))
        {
            var file = row.Field("file_path").Text();
            Require(file.StartsWith("./tests/", StringComparison.Ordinal), "example path");
            var path = member.Join(file[2..]);
            Require(item != null && !string.IsNullOrWhiteSpace(item.Id) && ids.Add(item.Id)
                && row.Field("status").Text() == "passed"
                && row.Field("id").Text() == item.Id && item.File == file
                && files.Resolve(path).ForRegistration(path) is { Error: null, Directory: false }
                && row.Field("line_number").Number() == item.Line && item.Line > 0
                && row.Field("description").Text() == item.Description
                && row.Field("full_description").Text() == item.Title, "example");
        }
    }

    internal static string[] Command(string root, string ruby, string bundle, string version) =>
        [ruby, bundle, "_" + version + "_", "exec", "rspec", "--require", Path.Join(root, Hook),
            "--format", "json", "--out", Path.Join(Path.GetDirectoryName(root), "examples.json")];

    private static async Task<Result> RunSuiteAsync(RubyOrder order, string work, byte[] data)
    {
        var command = Command(order.Checkout, order.Ruby.Path, order.Bundle.Path, order.Bundle.Version);
        var start = new ProcessStartInfo(command[0])
        {
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
        };
        foreach (var arg in command.Skip(1))
        {
            start.ArgumentList.Add(arg);
        }
        var session = Path.Join(work, "session.json");
        start.Environment["CI_RSPEC_SESSION"] = session;
        start.Environment["CI_RSPEC_ID"] = order.Invocation;
        start.Environment["CI_RSPEC_PROJECT"] = Path.Join(order.Checkout, order.Project);
        foreach (var path in new[] { command[^1], session })
        {
            Require(!Path.Exists(path) && new FileInfo(path).LinkTarget == null, "fresh output");
        }
        ProcessRunner.Reserve(Path.Join(work, "rspec.started"), data);
        var issues = new List<Diagnostic>();
        void Gap(string error) => issues.Add(new("ruby-incomplete", error, order.Project));
        NativeCompletion? process = null;
        string? output = null;
        try
        {
            process = await ProcessRunner.SuperviseAsync(start);
            // Raw NUL is not valid in either JSON stream.
            output = EvidenceJson.Digest([.. Read(command[^1]), 0, .. Read(session)]);
        }
        catch (Exception ex) when (Paths.IsAccessError(ex) || ex is Win32Exception or InvalidDataException)
        {
            Gap(process == null ? "Cannot launch RSpec." : "Cannot close RSpec report and attendance.");
        }
        if (process?.Exit is int code && code != 0)
        {
            issues.Add(new("ruby-failed", $"RSpec exited {code}.", order.Project));
            if (code is < 0 or >= 128)
            {
                Gap("Possible RSpec interruption.");
            }
        }
        if (process is { Drained: false })
        {
            Gap("Incomplete RSpec streams.");
        }
        var receipt = new RubyReceipt(order, command, process?.Exit, process?.Drained ?? false, output);
        return new([.. issues], RubyExecution: receipt);
    }
}
