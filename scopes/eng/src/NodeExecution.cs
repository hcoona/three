using System.ComponentModel;
using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace Eng;

internal sealed record NodeProgram(string Path, string Version, string Digest);
internal sealed record NodeRuntime(string Checkout, string Candidate, string Attempt, string Invocation,
    NodeProgram Node, NodeProgram Pnpm);
internal sealed record NodeMember(string Path, string ManifestHash, string[] Steps, string[] Tests);
internal sealed record NodeRoster(NodeRuntime Runtime, NodeMember[] Members);
internal sealed record NodeOrder(NodeRuntime Runtime, string Member, string Step, string Tool, string AssemblyHash,
    string ManifestHash, string[] Files, string[] Cases, string ListingHash, string? DeliveryFile = null);
internal sealed record NodeReceipt(NodeOrder Order, int? NativeExit, bool Drained, string? OutputHash);

internal static class NodeExecution
{
    private static readonly JsonDocumentOptions Strict = new() { AllowDuplicateProperties = false };

    public static async Task<Result> RunAsync(Stream input)
    {
        try
        {
            using var bytes = new MemoryStream();
            await input.CopyToAsync(bytes);
            var packet = bytes.ToArray();
            var order = SnapshotJson.Decode<NodeOrder>(packet);
            var directory = await ValidateAsync(order);
            return await ExecuteAsync(order, directory, packet);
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

    private static string Hash(string path)
    {
        using var file = File.OpenRead(path);
        return Convert.ToHexStringLower(SHA256.HashData(file));
    }

    private static void Check(bool condition, string description)
    {
        if (!condition)
        {
            throw new InvalidDataException($"Different or missing Node {description}.");
        }
    }

    private static async Task<string> ReadAsync(string executable, params string[] args)
    {
        var output = await ProcessRunner.RunAsync(Environment.CurrentDirectory, executable, args);
        if (output.ExitCode != 0 || output.Error != "")
        {
            throw new IOException($"Cannot confirm {Path.GetFileName(executable)} {args[0]}.");
        }
        return new UTF8Encoding(false, true).GetString(output.Output).TrimEnd('\r', '\n');
    }

    private static void CheckProgram(NodeProgram program, string name)
    {
        // Use only the active PATH, never a program supplied on stdin.
        var first = ProcessRunner.ActiveProgram(name);
        Check(Path.IsPathFullyQualified(program.Path) && first == program.Path
            && Hash(first) == program.Digest, name + " executable");
    }

    internal static bool DeliveryPath(string file) =>
        file.StartsWith("tests/", StringComparison.Ordinal) && file.Split('/').All(part =>
            part is not ("" or "." or "..") && part.All(c => char.IsAsciiLetterOrDigit(c) || c is '.' or '-' or '_'));

    private static bool DirectDelivery(NodeOrder order, string script, string file)
    {
        // A file argument, comment or conditional alternative is not a
        // witness. Check the script; never run a path supplied on stdin.
        if (order.Step != "test:delivery" || !DeliveryPath(file)
            || (script != "node " + file && script != "node ./" + file))
        {
            return false;
        }
        var path = new RepoPath(order.Member).Join(file);
        return new Paths(order.Runtime.Checkout, new Disk()).Resolve(path).ForRegistration(path)
            is { Directory: false, Error: null };
    }

    private static async Task<string> ValidateAsync(NodeOrder order)
    {
        var runtime = order.Runtime;
        var root = runtime.Checkout;
        var tool = typeof(NodeExecution).Assembly.Location;
        Check(order.Tool == tool && Hash(tool) == order.AssemblyHash, "supervisor");
        Check(!string.IsNullOrWhiteSpace(runtime.Attempt) && Guid.TryParseExact(runtime.Invocation, "N", out _)
            && Path.IsPathFullyQualified(root) && Path.GetFileName(root) == "checkout-" + runtime.Invocation
            && runtime.Candidate.Length is 40 or 64 && runtime.Candidate.All(char.IsAsciiHexDigitLower), "subject");
        var member = new RepoPath(order.Member);
        var location = new Paths(root, new Disk()).Resolve(member).ForRegistration(member);
        Check(member != RepoPath.Root && location.Error == null && location.Directory
            && Path.Join(root, order.Member) == Environment.CurrentDirectory, "member");
        var git = await ReadAsync("git", "--no-replace-objects", "--no-optional-locks", "rev-parse",
            "--show-toplevel", "HEAD");
        Check(git == $"{root}\n{runtime.Candidate}", "candidate");

        var parent = Path.GetDirectoryName(root)!;
        var roster = SnapshotJson.Decode<NodeRoster>(File.ReadAllBytes(Path.Join(parent, "roster.json")));
        Check(roster.Runtime == runtime && roster.Members.All(m => m != null)
            && roster.Members.Select(m => m.Path).Distinct().Count() == roster.Members.Length, "roster");
        var index = Array.FindIndex(roster.Members, m => m.Path == order.Member);
        Check(index >= 0, "workspace member");
        var selected = roster.Members[index];
        var directory = Path.Join(parent, "reports", index.ToString(System.Globalization.CultureInfo.InvariantCulture));
        Check(Directory.Exists(directory) && new DirectoryInfo(directory).LinkTarget == null, "private output");
        Check(selected.Steps.Contains(order.Step)
            && order.Step is "lint" or "typecheck" or "test" or "build" or "test:delivery", "step");

        var manifest = File.ReadAllBytes("package.json");
        Check(order.ManifestHash == selected.ManifestHash
            && order.ManifestHash == Convert.ToHexStringLower(SHA256.HashData(manifest)), "manifest");
        using var document = JsonDocument.Parse(manifest, Strict);
        var package = document.RootElement;
        Check(package.ValueKind == JsonValueKind.Object && package.TryGetProperty("scripts", out var scripts)
            && scripts.ValueKind == JsonValueKind.Object && scripts.TryGetProperty(order.Step, out var script)
            && script.ValueKind == JsonValueKind.String && !string.IsNullOrWhiteSpace(script.GetString())
            && (order.Step != "test" || script.GetString() == "vitest run")
            && (order.DeliveryFile == null || DirectDelivery(order, script.GetString()!, order.DeliveryFile)), "script");
        Check(order.Files.SequenceEqual(order.Step == "typecheck" ? selected.Tests : []), "compiler inputs");
        if (order.Step == "test")
        {
            CheckSelection(order, directory);
        }
        else
        {
            Check(order.Cases.Length == 0 && order.ListingHash == "", "unexpected selection");
        }

        CheckProgram(runtime.Node, "node");
        CheckProgram(runtime.Pnpm, "pnpm");
        Check(await ReadAsync(runtime.Node.Path, "--version") == "v" + runtime.Node.Version
            && await ReadAsync(runtime.Pnpm.Path, "--version") == runtime.Pnpm.Version
            && await ReadAsync(runtime.Pnpm.Path, "exec", "node", "--version") == "v" + runtime.Node.Version, "runtime");
        return directory;
    }

    private static void CheckSelection(NodeOrder order, string directory)
    {
        var bytes = File.ReadAllBytes(Path.Join(directory, "cases.json"));
        Check(order.ListingHash == Convert.ToHexStringLower(SHA256.HashData(bytes)), "discovery bytes");
        using var listing = JsonDocument.Parse(bytes, Strict);
        var prefix = Path.Join(Environment.CurrentDirectory, "tests") + "/";
        var expected = order.Cases.ToHashSet(StringComparer.Ordinal);
        Check(expected.Count > 0 && expected.Count == order.Cases.Length
            && listing.RootElement.ValueKind == JsonValueKind.Array, "case selection");
        foreach (var row in listing.RootElement.EnumerateArray())
        {
            Check(row.ValueKind == JsonValueKind.Object && row.TryGetProperty("file", out var file)
                && file.ValueKind == JsonValueKind.String && file.GetString() is string path
                && path.StartsWith(prefix, StringComparison.Ordinal) && Path.GetFullPath(path) == path
                && path.Length > prefix.Length && !path.EndsWith(':')
                && !path[prefix.Length..].Contains("::", StringComparison.Ordinal)
                && row.TryGetProperty("name", out var name) && name.ValueKind == JsonValueKind.String
                && !string.IsNullOrEmpty(name.GetString()) && expected.Remove($"{path[prefix.Length..]}::{name.GetString()}"),
                "case identity");
        }
        Check(expected.Count == 0, "discovered cases");
    }

    internal static ProcessStartInfo Command(NodeOrder order, string directory)
    {
        // Pin the independently PATH-checked program for the actual run.
        // A disappearing first entry must not select another pnpm.
        var start = new ProcessStartInfo(order.Runtime.Pnpm.Path)
        {
            WorkingDirectory = Environment.CurrentDirectory,
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
        };
        start.ArgumentList.Add("run");
        start.ArgumentList.Add(order.Step);
        if (order.Step == "test")
        {
            start.ArgumentList.Add("--reporter=json");
            start.ArgumentList.Add($"--outputFile={Path.Join(directory, "results.json")}");
        }
        else if (order.Files.Length > 0)
        {
            start.ArgumentList.Add("--listFiles");
            start.ArgumentList.Add("--pretty");
            start.ArgumentList.Add("false");
        }
        return start;
    }

    private static async Task<Result> ExecuteAsync(NodeOrder order, string directory, byte[] packet)
    {
        var types = order.Files.Length > 0;
        var output = types ? Path.Join(directory, "types.txt")
            : order.Step == "test" ? Path.Join(directory, "results.json") : null;
        Check(output == null || !Path.Exists(output) && new FileInfo(output).LinkTarget == null, "fresh report");
        // A lost reply must never permit a second invocation in this slot.
        ProcessRunner.Reserve(Path.Join(directory, order.Step + ".started"), packet);

        var problems = new List<Diagnostic>();
        void Gap(string message) => problems.Add(new("node-incomplete", message, order.Member));
        NativeCompletion? process = null;
        string? digest = null;
        try
        {
            using (var listing = types ? File.Open(output!, FileMode.CreateNew) : null)
            {
                process = await ProcessRunner.SuperviseAsync(Command(order, directory), listing);
            }
            if (output != null)
            {
                var file = new FileInfo(output);
                if (file.LinkTarget != null || !file.Exists || file.Length == 0)
                {
                    Gap("No fresh native output.");
                }
                else
                {
                    digest = Hash(output);
                }
            }
        }
        catch (Exception ex) when (Paths.IsAccessError(ex) || ex is Win32Exception)
        {
            Gap(process == null ? "Member command unavailable." : "Cannot close native output.");
        }
        if (process?.Exit is int code && code != 0)
        {
            problems.Add(new("node-failed", $"pnpm run {order.Step} exited {code}.", order.Member));
            if (code is < 0 or >= 128)
            {
                Gap("Possible native interruption.");
            }
        }
        if (process is { Drained: false })
        {
            Gap("Incomplete member streams.");
        }
        return new([.. problems], NodeExecution: new(order, process?.Exit, process?.Drained ?? false, digest));
    }
}
