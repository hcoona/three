using System.Text.Json.Serialization;

namespace WorkflowDelivery.CI;

[JsonConverter(typeof(JsonStringEnumConverter<VerificationKind>))]
internal enum VerificationKind
{
    ModelCheck,
    Z3Proof,
    OracleConformance,
    BoundaryTraceReplay,
    NativeTestSubset,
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

internal sealed record NativeTestSubset(string Project, string Filter, int ExpectedTests,
    string? RestoreProject = null)
{
    internal const string Report = "native-preparation.trx";
    internal const string TestBinlog = "native-preparation.binlog";
    internal const string RestoreBinlog = "product-restore.binlog";
}

internal sealed record TlcViolation(string Category, string Property);

internal sealed record VerificationOperation(VerificationKind Kind, string Producer,
    string? Module, string? Configuration, string[] Inputs, string[] ExpectedCases,
    string[] Outputs, VerificationDriver? Driver = null, TlcViolation? ExpectedViolation = null,
    string? OraclePrefix = null, int TlcWorkers = 1, NativeTestSubset? NativeTest = null)
{
    internal bool IsAlloy => Module?.EndsWith(".als", StringComparison.Ordinal) == true;

    internal IEnumerable<string> ToolInputs()
    {
        yield return "mise.toml";
        yield return "mise.lock";
        yield return "eng/scripts/locked_tool_versions.py";
        if (Kind == VerificationKind.Z3Proof)
        {
            yield return "eng/scripts/z3_proofs.py";
            yield return "pyproject.toml";
            yield return "uv.lock";
            yield return ".python-version";
            yield break;
        }
        if (Kind == VerificationKind.NativeTestSubset)
        {
            yield return "global.json";
            yield break;
        }
        yield return IsAlloy ? "eng/scripts/alloy.py" : "eng/scripts/tla.py";
        if (ExpectedViolation?.Category == "temporal") yield return "eng/linter/TlaSanyCheck.java";
        if (Driver?.Runtime == "dotnet") yield return "global.json";
    }

    internal IEnumerable<string> FileInputs()
    {
        if (Module is not null) yield return Module;
        if (NativeTest is { } subset)
        {
            yield return subset.Project;
            if (subset.RestoreProject is not null) yield return subset.RestoreProject;
        }
        if (Configuration is not null) yield return Configuration;
        if (Driver is not null) yield return Driver.EntryPoint;
        foreach (string input in ToolInputs()) yield return input;
    }

    internal IEnumerable<string> Tools()
    {
        if (Kind == VerificationKind.Z3Proof)
        {
            yield return "python";
            yield return "uv";
            yield return "z3-solver";
            yield break;
        }
        if (Kind == VerificationKind.NativeTestSubset)
        {
            yield return "dotnet";
            yield break;
        }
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
        if (!Enum.IsDefined(Kind) || runner is not ("ubuntu-latest" or "windows-latest"))
            throw new InvalidDataException("Unresolved verification operation or runner.");
        foreach (string input in Inputs) ImpactPlanner.ValidatePath(input);
        foreach (string output in Outputs) ImpactPlanner.ValidatePath(output);
        if (Inputs.Distinct(StringComparer.Ordinal).Count() != Inputs.Length ||
            Outputs.Distinct(StringComparer.Ordinal).Count() != Outputs.Length)
            throw new InvalidDataException("Repeated verification inputs or outputs.");
        if (Kind == VerificationKind.Z3Proof)
        {
            if (Module is null || !Module.StartsWith("src/", StringComparison.Ordinal) ||
                !Module.EndsWith("/proofs/z3/suite.py", StringComparison.Ordinal) ||
                runner != "ubuntu-latest" || Configuration is not null || Driver is not null ||
                NativeTest is not null || ExpectedViolation is not null ||
                OraclePrefix is not null ||
                TlcWorkers != 1 || ExpectedCases.Length == 0 ||
                ExpectedCases.Any(string.IsNullOrWhiteSpace) ||
                ExpectedCases.Distinct(StringComparer.Ordinal).Count() != ExpectedCases.Length ||
                !Outputs.SequenceEqual(["verification-cases.json"]))
                throw new InvalidDataException("Unresolved Z3 proof suite or obligations.");
            ImpactPlanner.ValidatePath(Module);
            return;
        }
        if (Kind == VerificationKind.NativeTestSubset)
        {
            ValidateNativeTest();
            return;
        }
        if (Module is null || NativeTest is not null ||
            (Kind == VerificationKind.ModelCheck && runner != "ubuntu-latest") ||
            (!IsAlloy && !Module.EndsWith(".tla", StringComparison.Ordinal)) ||
            (IsAlloy ? Kind != VerificationKind.ModelCheck || Configuration is not null :
                Configuration?.EndsWith(".cfg", StringComparison.Ordinal) != true))
            throw new InvalidDataException("Unresolved verification operation, model or runner.");
        ImpactPlanner.ValidatePath(Module);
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
        if ((Kind == VerificationKind.BoundaryTraceReplay && Outputs.Length == 0) ||
            ExpectedCases.Length == 0 || ExpectedCases.Any(string.IsNullOrWhiteSpace) ||
            ExpectedCases.Distinct(StringComparer.Ordinal).Count() != ExpectedCases.Length)
            throw new InvalidDataException("Unresolved verification cases or outputs.");
    }

    private void ValidateNativeTest()
    {
        if (NativeTest is not { } subset || Module is not null || Configuration is not null ||
            Driver is not null || ExpectedViolation is not null || OraclePrefix is not null ||
            TlcWorkers != 1 || ExpectedCases.Length != 0 || subset.ExpectedTests < 1 ||
            !Outputs.Contains(NativeTestSubset.Report, StringComparer.Ordinal) ||
            !Outputs.Contains(NativeTestSubset.TestBinlog, StringComparer.Ordinal) ||
            (subset.RestoreProject is not null &&
             !Outputs.Contains(NativeTestSubset.RestoreBinlog, StringComparer.Ordinal)))
            throw new InvalidDataException("Unresolved native test subset or required evidence.");
        ImpactPlanner.RequireText(subset.Filter, "native test filter");
        ValidateProject(subset.Project);
        if (subset.RestoreProject is not null) ValidateProject(subset.RestoreProject);

        static void ValidateProject(string path)
        {
            ImpactPlanner.ValidatePath(path);
            if (!path.EndsWith(".csproj", StringComparison.Ordinal))
                throw new InvalidDataException("A native test subset requires a .NET project.");
        }
    }

    internal bool SameOperation(VerificationOperation? other) => other is not null &&
        Kind == other.Kind && Producer == other.Producer && Module == other.Module &&
        Configuration == other.Configuration && Driver == other.Driver &&
        ExpectedViolation == other.ExpectedViolation && OraclePrefix == other.OraclePrefix &&
        TlcWorkers == other.TlcWorkers && NativeTest == other.NativeTest &&
        Inputs.SequenceEqual(other.Inputs) && ExpectedCases.SequenceEqual(other.ExpectedCases) &&
        Outputs.SequenceEqual(other.Outputs);
}
