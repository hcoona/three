using System.Security.Cryptography;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Eng;

// A fresh observation made explicitly in the other checkout. This detects
// transport damage; the producer and its exit must still be trusted.
internal sealed record BaseSnapshot(JsonElement Data, string Sha256)
{
    private sealed record Response(string Status, Diagnostic[] Diagnostics, BaseSnapshot Snapshot);

    private static string Digest(JsonElement data) =>
        Convert.ToHexStringLower(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(data)));

    public static BaseSnapshot Create(Revision revision)
    {
        // Include nulls in the inner document: the strict reader distinguishes
        // a missing constructor field from a known absent suite or parent.
        var data = JsonSerializer.SerializeToElement(revision,
            new JsonSerializerOptions { PropertyNamingPolicy = JsonNamingPolicy.CamelCase });
        return new(data, Digest(data));
    }

    public static Revision Read(byte[] bytes, ChangeSet diff)
    {
        var message = SnapshotJson.Decode<Response>(bytes);
        var snapshot = message.Snapshot;
        if (message.Status != "ok" || message.Diagnostics.Length != 0 || Digest(snapshot.Data) != snapshot.Sha256)
        {
            throw new InvalidDataException("Expected one complete successful base snapshot.");
        }
        var value = SnapshotJson.Decode<Revision>(JsonSerializer.SerializeToUtf8Bytes(snapshot.Data));
        if (value.Commit != diff.Subject.Base || !diff.Old.SetEquals(value.Files.Keys)
            || value.Trace.Observations == null || value.Scopes.Length == 0)
        {
            throw new InvalidDataException("Base snapshot does not match the requested Git inventory.");
        }
        return value;
    }
}

internal sealed record Discovery(string[] PytestModules, string[] PytestManifests, string[] Configurations,
    string[] DotnetProjects, string[] DotnetSources, string[] NodeTests, bool NodeWorkspace,
    string[] RubyProjects, string[] RubyTests);

internal sealed partial record VerificationPlan(string Coverage, Dictionary<string, string> Steps, Discovery Inputs)
{
    [GeneratedRegex(@"\.(test|spec)\.[cm]?[jt]sx?\z", RegexOptions.CultureInvariant)]
    internal static partial Regex NodeTest();

    public static VerificationPlan Full(HashSet<string> files)
    {
        var names = files.Order(StringComparer.Ordinal).Select(n => new RepoPath(n)).ToArray();
        string[] Select(Func<RepoPath, bool> condition) => names.Where(condition).Select(p => p.Value).ToArray();
        static bool InTests(RepoPath p, StringComparison comparison) =>
            p.Parent.Ancestors().Any(a => a.Name.Equals("tests", comparison));
        static bool Native(RepoPath p, string suffix) =>
            p.Name.EndsWith(suffix, StringComparison.OrdinalIgnoreCase) && InTests(p, StringComparison.OrdinalIgnoreCase);

        var inputs = new Discovery(
            Select(p => InTests(p, StringComparison.Ordinal) && (p.Name.EndsWith("_test.py", StringComparison.Ordinal)
                || (p.Name.StartsWith("test_", StringComparison.Ordinal) && p.Name.EndsWith(".py", StringComparison.Ordinal)))),
            Select(p => p.Name == "pyproject.toml" && p.Parent.Name == "tests"),
            Select(p => p.Name.EndsWith(".cfg", StringComparison.Ordinal) && p.Parent.Name == "verification"),
            Select(p => Native(p, ".csproj")), Select(p => Native(p, ".cs")),
            Select(p => NodeTest().IsMatch(p.Name)), files.Contains("pnpm-workspace.yaml"),
            Select(p => p.Name.EndsWith(".gemspec", StringComparison.OrdinalIgnoreCase)),
            Select(p => p.Name.EndsWith("_spec.rb", StringComparison.OrdinalIgnoreCase)));
        return new("full", FullSteps(), inputs);
    }

    public static Dictionary<string, string> FullSteps() => new()
    {
        ["files"] = "All shared file checks on the candidate.",
        ["messages"] = "All incoming commits from complete history; exclude the verification merge.",
        ["trace"] = "Qualify all declarations and accepted decisions with the selected tool.",
        ["repository"] = "Collect the complete shared pytest suite, including delivery and installation checks.",
        ["models"] = "Run the TLC partition and account for every configuration.",
        ["isolated"] = "Resolve test projects and run every isolated pytest environment with its own lock.",
        ["dotnet"] = "Restore all test-tree projects; build every framework and discover cases on test targets.",
        ["node"] = "When present, resolve every runtime, workspace member, declared step and Vitest case.",
        ["ruby"] = "For each gem, require its frozen bundle, StandardRB inputs and executed RSpec examples.",
        ["review"] = "Inspect the full diff, earlier obligations and consumer evidence; retain manual work.",
    };
}

internal static class Planning
{
    public static async Task<Result> ReadAsync(PlanRequest request, string root, RunProcess run,
        IReadOnlySet<RepoPath> names, Func<string, Result> lookup, TraceInfo trace, Stream? priorInput)
    {
        try
        {
            var diff = await new GitChanges(root, run).ReadAsync(request, names);
            foreach (var scope in trace.Observations!.Scopes)
            {
                foreach (var project in scope.Projects)
                {
                    var path = $"{scope.Owner.Root}/{project.Path}";
                    if (!diff.Current.Contains(path))
                    {
                        throw new InvalidDataException($"Registered input is not in the Git inventory: {path}");
                    }
                }
            }
            var files = new Dictionary<string, Site>();
            foreach (var name in diff.Current.Order(StringComparer.Ordinal))
            {
                var result = lookup(Path.Join(root, name));
                if (result.Diagnostics.Length != 0) return new(result.Diagnostics);
                if (result.Context is not { } context || context.Path != name)
                {
                    throw new InvalidDataException($"Missing or mismatched observation for '{name}'.");
                }
                files.Add(name, new(context.Role, context.Owner?.Root, context.Guidance));
            }
            var current = new Revision(diff.Subject.Checkout, files, trace);
            if (request.Base == null) return new([], Snapshot: BaseSnapshot.Create(current));

            Revision? prior = null;
            if (request.Prior)
            {
                using var data = new MemoryStream();
                await (priorInput ?? Console.OpenStandardInput()).CopyToAsync(data);
                prior = BaseSnapshot.Read(data.ToArray(), diff);
            }
            var impact = Impact.Analyze(diff, current, prior);
            return new([], Trace: request.Full ? trace : null, Impact: impact,
                Plan: request.Full ? VerificationPlan.Full(diff.Current) : null);
        }
        catch (InvalidSubject ex)
        {
            return Result.Error(new("invalid-plan-request", ex.Message));
        }
        catch (Exception ex) when (Paths.IsAccessError(ex) || ex is InvalidDataException or JsonException)
        {
            return Result.Error(new("planning-unavailable", ex.Message));
        }
    }
}
