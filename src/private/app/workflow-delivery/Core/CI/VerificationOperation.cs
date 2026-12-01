using System.Text.Json.Serialization;

namespace WorkflowDelivery.CI;

[JsonConverter(typeof(JsonStringEnumConverter<VerificationKind>))]
internal enum VerificationKind
{
    ModelCheck,
    OracleConformance,
    BoundaryTraceReplay,
}

// NativeProjects relates an adopted key to the native subjects whose behavior it observes.
// Model-only work has no such edge, even when another check belongs to the same project.
internal sealed record VerificationUnit(string Preset, CheckSpec Work, string[] NativeProjects)
{
    internal bool References(string project) => Work.Key.Target == project ||
        NativeProjects.Contains(project, StringComparer.Ordinal);
}

internal sealed record VerificationDriver(string Runtime, string EntryPoint, string Subset,
    int MinimumCases);

internal sealed record TlcViolation(string Category, string Property);

internal sealed record VerificationOperation(VerificationKind Kind, string Producer,
    string Module, string? Configuration, string[] Inputs, string[] ExpectedCases,
    string[] Outputs, VerificationDriver? Driver = null, TlcViolation? ExpectedViolation = null,
    string? OraclePrefix = null, int TlcWorkers = 1)
{
    internal bool IsAlloy => Module.EndsWith(".als", StringComparison.Ordinal);

    internal IEnumerable<string> ToolInputs()
    {
        yield return "mise.toml";
        yield return "mise.lock";
        yield return "eng/scripts/locked_tool_versions.py";
        yield return IsAlloy ? "eng/scripts/alloy.py" : "eng/scripts/tla.py";
        if (ExpectedViolation?.Category == "temporal") yield return "eng/linter/TlaSanyCheck.java";
        if (Driver?.Runtime == "dotnet") yield return "global.json";
    }

    internal IEnumerable<string> FileInputs()
    {
        yield return Module;
        if (Configuration is not null) yield return Configuration;
        if (Driver is not null) yield return Driver.EntryPoint;
        foreach (string input in ToolInputs()) yield return input;
    }

    internal IEnumerable<string> Tools()
    {
        yield return "java";
        yield return IsAlloy ? "alloy" : "tlaplus";
        if (Driver is not null) yield return Driver.Runtime;
    }

    internal static string ToolId(string tool) => tool switch
    {
        "tlaplus" => "github:tlaplus/tlaplus",
        "alloy" => "github:AlloyTools/org.alloytools.alloy",
        _ => tool,
    };

    internal void Validate(string runner)
    {
        ImpactPlanner.RequireText(Producer, "verification producer");
        ImpactPlanner.ValidatePath(Module);
        if (!Enum.IsDefined(Kind) ||
            runner is not ("ubuntu-latest" or "windows-latest") ||
            (Kind == VerificationKind.ModelCheck && runner != "ubuntu-latest") ||
            (!IsAlloy && !Module.EndsWith(".tla", StringComparison.Ordinal)) ||
            (IsAlloy ? Kind != VerificationKind.ModelCheck || Configuration is not null :
                Configuration?.EndsWith(".cfg", StringComparison.Ordinal) != true))
            throw new InvalidDataException("Unresolved verification operation, model or runner.");
        if (Configuration is not null) ImpactPlanner.ValidatePath(Configuration);
        if (TlcWorkers is < 1 or > 4 ||
            (Kind != VerificationKind.ModelCheck || IsAlloy) && TlcWorkers != 1)
            throw new InvalidDataException("Unsupported TLC model check worker count.");
        if (ExpectedViolation is { } violation &&
            (Kind != VerificationKind.ModelCheck || IsAlloy ||
             violation.Category is not ("invariant" or "temporal") ||
             string.IsNullOrWhiteSpace(violation.Property)))
            throw new InvalidDataException("Unresolved expected TLC violation.");
        if (OraclePrefix is { } prefix && (Kind != VerificationKind.OracleConformance ||
            string.IsNullOrWhiteSpace(prefix) || prefix.IndexOfAny(['|', '\r', '\n']) >= 0))
            throw new InvalidDataException("Invalid TLC oracle prefix.");
        if ((Kind == VerificationKind.ModelCheck) != (Driver is null))
            throw new InvalidDataException("Unresolved verification driver.");
        if (Driver is not null)
        {
            if (Driver.Runtime is not ("dotnet" or "python" or "node") || Driver.MinimumCases < 1)
                throw new InvalidDataException("Unresolved verification runtime or case count.");
            ImpactPlanner.ValidatePath(Driver.EntryPoint);
            ImpactPlanner.RequireText(Driver.Subset, "verification subset");
        }
        foreach (string input in Inputs) ImpactPlanner.ValidatePath(input);
        foreach (string output in Outputs) ImpactPlanner.ValidatePath(output);
        if ((Kind == VerificationKind.BoundaryTraceReplay && Outputs.Length == 0) ||
            ExpectedCases.Length == 0 || ExpectedCases.Any(string.IsNullOrWhiteSpace) ||
            ExpectedCases.Distinct(StringComparer.Ordinal).Count() != ExpectedCases.Length ||
            Inputs.Distinct(StringComparer.Ordinal).Count() != Inputs.Length ||
            Outputs.Distinct(StringComparer.Ordinal).Count() != Outputs.Length)
            throw new InvalidDataException("Unresolved verification inputs, cases or outputs.");
    }

    internal bool SameOperation(VerificationOperation? other) => other is not null &&
        Kind == other.Kind && Producer == other.Producer && Module == other.Module &&
        Configuration == other.Configuration && Driver == other.Driver &&
        ExpectedViolation == other.ExpectedViolation && OraclePrefix == other.OraclePrefix &&
        TlcWorkers == other.TlcWorkers &&
        Inputs.SequenceEqual(other.Inputs) && ExpectedCases.SequenceEqual(other.ExpectedCases) &&
        Outputs.SequenceEqual(other.Outputs);
}
