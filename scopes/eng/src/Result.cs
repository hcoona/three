using System.Text.Json;
using System.Text.Json.Serialization;

namespace Eng;

internal sealed record Diagnostic(string Code, string Message, string? Path = null, string[]? RelatedPaths = null)
{
    [JsonIgnore]
    public bool Incomplete => Code is "checkout-unavailable" or "catalog-evaluation" or "incomplete-scan"
        or "read-failed" or "invalid-declaration" or "unsupported-format" or "unresolved-evidence"
        or "test-root-unavailable" or "guidance-unavailable" or "trace-unavailable" or "planning-unavailable"
        or "execution-unavailable" or "pytest-incomplete" or "node-incomplete" or "dotnet-incomplete" or "ruby-incomplete"
        or "assessment-unavailable" or "evidence-incomplete" or "completion-unavailable" or "review-incomplete"
        or "job-missing" or "job-stale" or "job-unavailable";
}

internal sealed record OwnerInfo(string Kind, string Root, string? Id, string? PrimaryProject,
    string[]? Participants = null);
internal sealed record ProjectInfo(string Path, bool Primary);
internal sealed record ContextInfo(string Path, string Role, string[] Guidance,
    OwnerInfo? Owner = null, ProjectInfo? Project = null, string? Tests = null);

internal sealed record ScopeInfo(OwnerInfo Owner, string AssetRoot, string? Tests, string[] EligibleTests,
    string? ParentRoot, string? DirectGroup, ProjectInfo[] Projects, IReadOnlyDictionary<string, string>? Contracts);

internal sealed record Result(Diagnostic[] Diagnostics, ContextInfo? Context = null, ScopeInfo[]? Scopes = null,
    TraceInfo? Trace = null, ImpactInfo? Impact = null, VerificationPlan? Plan = null, BaseSnapshot? Snapshot = null,
    PytestBatch? Execution = null, NodeReceipt? NodeExecution = null, DotnetReceipt? DotnetExecution = null,
    RubyReceipt? RubyExecution = null, AttemptDecision? Assessment = null, CompletionInfo? Completion = null)
{
    private static readonly JsonSerializerOptions Options = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
    };

    // Native receipts can carry findings even when execution is incomplete.
    public string Status => Diagnostics.Length == 0 ? "ok"
        : Diagnostics.Any(d => d.Incomplete) ? "incomplete" : "failed";

    [JsonIgnore]
    public int ExitCode => Diagnostics.Length == 0 ? 0 : 1;

    public static Result Error(Diagnostic diagnostic) => new([diagnostic]);

    internal static JsonElement Element<T>(T value) => JsonSerializer.SerializeToElement(value, Options);

    public byte[] Serialize() => JsonSerializer.SerializeToUtf8Bytes(this, Options);
}
