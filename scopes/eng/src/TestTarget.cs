using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using static Eng.DotnetExecution;

namespace Eng;

// Validate the evidence for one launch. The caller expands the matrix and owns the
// native case parsers; neither a guessed output path nor a TRX defines an input.
internal static class TestTarget
{
    private static readonly JsonDocumentOptions Strict = new() { AllowDuplicateProperties = false };

    private static byte[] Read(string file, string digest)
    {
        Require(new FileInfo(file).LinkTarget == null, "input path");
        var bytes = File.ReadAllBytes(file);
        Require(bytes.Length > 0 && Convert.ToHexStringLower(SHA256.HashData(bytes)) == digest,
            Path.GetFileName(file));
        return bytes;
    }

    private static JsonElement Property(JsonElement element, string name, JsonValueKind kind)
    {
        if (element.ValueKind != JsonValueKind.Object || !element.TryGetProperty(name, out var value)
            || value.ValueKind != kind)
        {
            throw new InvalidDataException($"Missing MSBuild {name}.");
        }
        return value;
    }

    private static string Text(JsonElement element, string name) =>
        Property(element, name, JsonValueKind.String).GetString()!;

    private static JsonElement Properties(JsonDocument report, DotnetOrder order, string directory)
    {
        var props = Property(report.RootElement, "Properties", JsonValueKind.Object);
        Require(Text(props, "MSBuildProjectFullPath") == Path.Join(order.Checkout, order.Project)
            && Text(props, "Configuration") == "Release" && Text(props, "RestoreLockedMode") == "true"
            && Text(props, "ArtifactsPath") == directory && Text(props, "NETCoreSdkVersion") == order.Host.Version,
            "MSBuild properties");
        return props;
    }

    internal static void Verify(DotnetOrder order, byte[] bytes)
    {
        var project = new RepoPath(order.Project);
        var location = new Paths(order.Checkout, new Disk()).Resolve(project).ForRegistration(project);
        Require(location.Error == null && !location.Directory
            && project.Value.EndsWith(".csproj", StringComparison.OrdinalIgnoreCase)
            && project.Parent.Value.Split('/').Contains("tests", StringComparer.OrdinalIgnoreCase)
            && Hash(Path.Join(order.Checkout, project.Value)) == order.ProjectHash, "project");
        var slot = order.Directory;
        var directory = Path.GetDirectoryName(slot) ?? throw new InvalidDataException("Missing artifacts directory.");
        Require(Path.IsPathFullyQualified(slot) && Path.GetFullPath(slot) == slot
            && !slot.StartsWith(order.Checkout + "/", StringComparison.Ordinal)
            && Path.GetFileName(directory) == "project-" + order.Invocation
            && new DirectoryInfo(directory).LinkTarget == null && new DirectoryInfo(slot).LinkTarget == null,
            "target slot");
        var selection = Path.Join(slot, "selection.json");
        Require(new FileInfo(selection).LinkTarget == null && bytes.AsSpan().SequenceEqual(File.ReadAllBytes(selection)),
            "selection");

        using var restore = JsonDocument.Parse(Read(Path.Join(directory, "restore.json"), order.RestoreHash), Strict);
        var outer = Properties(restore, order, directory);
        var list = Text(outer, "TargetFrameworks");
        var frameworks = (list.Length == 0 ? Text(outer, "TargetFramework") : list)
            .Split(';', StringSplitOptions.TrimEntries);
        var index = Array.IndexOf(frameworks, order.Framework);
        Require(index >= 0 && !frameworks.Contains("") && frameworks.Distinct().Count() == frameworks.Length
            && Path.GetFileName(slot) == index.ToString(CultureInfo.InvariantCulture), "restore selection");

        using var build = JsonDocument.Parse(Read(Path.Join(slot, "build.json"), order.BuildHash), Strict);
        var inner = Properties(build, order, directory);
        string[] flags = ["IsTestProject", "IsTestingPlatformApplication", "UsingMSTestSdk"];
        var values = flags.Select(flag => Text(inner, flag).ToLowerInvariant()).ToArray();
        Require(values.All(v => v is "" or "true" or "false") && values.Contains("true")
            && Text(inner, "TargetFramework") == order.Framework
            && Text(inner, "TargetPath") == order.Assembly && Path.GetFullPath(order.Assembly) == order.Assembly
            && order.Assembly.StartsWith(directory + "/", StringComparison.Ordinal)
            && Hash(order.Assembly) == order.TargetHash, "inner test executable");
        var items = Property(build.RootElement, "Items", JsonValueKind.Object);
        var references = Property(items, "PackageReference", JsonValueKind.Array);
        var xunit = references.EnumerateArray().Select(r => Text(r, "Identity")).ToArray()
            .Contains("xunit.runner.visualstudio", StringComparer.OrdinalIgnoreCase);
        Require(order.Runner == (xunit ? "vstest" : "mtp"), "test runner");
        VerifyDiscovery(order, xunit);
        VerifyPayload(order);
    }

    private static void VerifyDiscovery(DotnetOrder order, bool xunit)
    {
        var host = order.Host.Path;
        var file = order.Assembly;
        var slot = order.Directory;
        string[] list = xunit ? [host, "vstest", file, "--ListTests"] : [host, file, "--list-tests", "json"];
        Require(order.ListCommand.SequenceEqual(list) && order.Cases.Length > 0
            && !order.Cases.Any(string.IsNullOrWhiteSpace) && order.Cases.Distinct().Count() == order.Cases.Length,
            "discovery");
        Read(Path.Join(slot, "listing.txt"), order.ListingHash);
        if (xunit)
        {
            var methods = Path.Join(slot, "names.txt");
            string[] command = [host, "vstest", file, "--ListFullyQualifiedTests", $"--ListTestsTargetPath:{methods}"];
            Require(order.MethodsCommand.SequenceEqual(command)
                || order.MethodsCommand.SequenceEqual([.. command, $"--Diag:{Path.Join(slot, "discovery.log")}"]),
                "method discovery");
            Read(methods, order.MethodsHash);
        }
        else
        {
            Require(order.MethodsCommand.Length == 0 && order.MethodsHash == "", "unexpected method list");
        }
    }

    private static void VerifyPayload(DotnetOrder order)
    {
        var payload = SnapshotJson.Decode<Dictionary<string, string>>(
            Read(Path.Join(order.Directory, "payload.json"), order.PayloadHash));
        var home = Path.GetDirectoryName(order.Assembly)!;
        foreach (var path in Directory.EnumerateFiles(home, "*", SearchOption.AllDirectories))
        {
            if (Path.GetExtension(path) is ".dll" or ".json" or ".so" or ".dylib" or ".pdb")
            {
                Require(new FileInfo(path).LinkTarget == null
                    && payload.Remove(Path.GetRelativePath(home, path), out var hash) && hash == Hash(path),
                    "test payload");
            }
        }
        Require(payload.Count == 0, "missing test payload");
    }
}
