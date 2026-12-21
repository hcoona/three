using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.Json.Serialization;
using YamlDotNet.Core;
using YamlDotNet.Core.Events;
using YamlDotNet.Serialization;

namespace LiteAgensh;

internal sealed class RunError(string code, string message) : Exception(message)
{
    internal string Code { get; } = code;
}

internal static class Wire
{
    internal static readonly JsonSerializerOptions Json = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,
        RespectNullableAnnotations = true,
        AllowDuplicateProperties = false,
    };

    internal static JsonArray Array(IEnumerable<JsonObject> rows) =>
        new(rows.Cast<JsonNode>().ToArray());
}

internal sealed record CheckSpec
{
    public required string Executable { get; init; }
    public string[] Arguments { get; init; } = [];
    public int TimeoutSeconds { get; init; } = 120;
}

internal sealed record RunConfig
{
    public required string RepositoryPath { get; init; }
    public required string StatePath { get; init; }
    public required string GoalFile { get; init; }
    public string BaseRevision { get; init; } = "HEAD";
    public int WorkerCount { get; init; } = 2;
    public int WorkerStartIntervalSeconds { get; init; }
    public int DurationSeconds { get; init; } = 1800;
    public int IdleWakeSeconds { get; init; } = 600;
    public int DrainSeconds { get; init; } = 30;
    public string NativeExecutable { get; init; } = "copilot";
    public string[] NativeArguments { get; init; } = [];
    public string? NativeModel { get; init; }
    public string NativePermissionPolicy { get; init; } = "deny";
    public decimal RunAiCreditAllowance { get; init; } = 10000;
    public CheckSpec[] CandidateChecks { get; init; } = [];
    public CheckSpec[] IntegrationChecks { get; init; } = [];
    public CheckSpec[] FinalChecks { get; init; } = [];
    public bool RequirePeerReview { get; init; } = true;
    public string[] ProtectedPaths { get; init; } = [];
    public bool CreateRepository { get; init; }

    internal IEnumerable<string> PeerIds =>
        Enumerable.Range(1, WorkerCount).Select(i => $"worker{i}");

    // The smallest representable cumulative reading at or above the configured allowance.
    internal long AllowanceNano =>
        checked((long)decimal.Ceiling(RunAiCreditAllowance * 1_000_000_000m));

    internal static (RunConfig Config, string Goal) Load(string file)
    {
        if (Path.GetExtension(file).ToLowerInvariant() is not (".yml" or ".yaml"))
            throw new RunError("invalid_config", "Expected a YAML configuration.");
        var parser = new Parser(new StringReader(File.ReadAllText(file)));
        parser.Consume<StreamStart>();
        var input = new DeserializerBuilder()
            .WithDuplicateKeyChecking()
            .WithAttemptingUnquotedStringTypeDeserialization()
            .Build()
            .Deserialize<Dictionary<string, object?>>(parser);
        parser.Consume<StreamEnd>();
        var json = new SerializerBuilder().JsonCompatible().Build().Serialize(input);
        var config = JsonSerializer.Deserialize<RunConfig>(json, Wire.Json)
            ?? throw new RunError("invalid_config", "Expected configuration properties.");
        config.Validate();
        var directory = Path.GetDirectoryName(Path.GetFullPath(file))!;
        config = config with
        {
            RepositoryPath = StatePaths.Canonical(
                Path.GetFullPath(config.RepositoryPath, directory)
            ),
            StatePath = StatePaths.Canonical(Path.GetFullPath(config.StatePath, directory)),
            GoalFile = Path.GetFullPath(config.GoalFile, directory),
        };
        if (
            StatePaths.Contains(config.RepositoryPath, config.StatePath)
            || StatePaths.Contains(config.StatePath, config.RepositoryPath)
        )
            throw new RunError(
                "invalid_config",
                "Use a dedicated state directory outside the repository."
            );
        if (Path.GetExtension(config.GoalFile).ToLowerInvariant() is not (".md" or ".markdown"))
            throw new RunError("invalid_config", "goalFile must name a Markdown file.");
        var goal = File.ReadAllText(config.GoalFile);
        if (string.IsNullOrWhiteSpace(goal))
            throw new RunError("invalid_config", "The goal is empty.");
        return (config, goal);
    }

    private void Validate()
    {
        if (
            new[] { RepositoryPath, StatePath, GoalFile, BaseRevision, NativeExecutable }.Any(
                string.IsNullOrWhiteSpace
            )
            || WorkerCount < 1
            || DurationSeconds < 1
            || IdleWakeSeconds < 1
            || DrainSeconds < 1
            || WorkerStartIntervalSeconds < 0
            || RunAiCreditAllowance < 30
            || RunAiCreditAllowance > long.MaxValue / 1_000_000_000m
            || NativePermissionPolicy is not ("deny" or "trusted")
            || NativeModel is { Length: 0 }
            || ProtectedPaths.Any(string.IsNullOrWhiteSpace)
        )
            throw new RunError("invalid_config", "Invalid run parameters.");
        var effort = NativeArguments switch
        {
            [] => "medium",
            ["--effort" or "--reasoning-effort", var value] => value,
            [string option]
                when option.StartsWith("--effort=", StringComparison.Ordinal)
                    || option.StartsWith("--reasoning-effort=", StringComparison.Ordinal) =>
                option.Split('=', 2)[1],
            _ => null,
        };
        if (effort is not ("low" or "medium" or "high" or "xhigh" or "max"))
            throw new RunError("invalid_config", "Expected an optional reasoning-effort setting.");
        foreach (var c in CandidateChecks.Concat(IntegrationChecks).Concat(FinalChecks))
            if (
                c is null
                || string.IsNullOrWhiteSpace(c.Executable)
                || c.TimeoutSeconds <= 0
                || c.Arguments.Any(a => a is null)
            )
                throw new RunError("invalid_config", "Invalid configured check.");
    }
}
