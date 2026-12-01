using System.Globalization;
using WorkflowDelivery.Platform;
using WorkflowDelivery.Repository;

namespace WorkflowDelivery.CI.Callers;

internal sealed record VerificationPlan(CiPlan Original, CheckResult[] NativePrerequisites);
internal sealed record VerificationGroup(int Index, string Key, string Runner,
    Dictionary<string, string> Tools, string Install, string? TraceArtifact);

// Native callers keep their supported runners. They transfer only the adopted checks and
// the native prerequisite observations that belong to those checks' closed partitions.
internal static class VerificationCiCaller
{
    internal const string Scope = "adopted-verification";
    private const string PlanFile = "verification-plan.json";
    private static readonly Dictionary<string, string> NativeScopes = new(StringComparer.Ordinal)
    {
        ["dotnet"] = DotNetCiCaller.Scope,
        ["node"] = NodeFactsAssembler.Scope,
        ["python"] = PythonCiCaller.Scope,
        ["ruby"] = RubyCiCaller.Scope,
    };

    internal static CiPlan NativePlan(CiPlan original) => original with
    {
        Checks = original.Checks.Where(check => check.Work.Verification is null).ToArray(),
    };

    internal static void Export(string ecosystem, string planPath, string resultsPath,
        string directory)
    {
        CiPlan original = CiCallerTransfer.Read(planPath, TransferJson.Default.CiPlan);
        CiCallerTransfer.Plan(original, original.Comparison, original.Candidate,
            NativeScopes[ecosystem]);
        Dictionary<CheckKey, string> assigned = original.VerificationPartitions();
        CiCallerTransfer.Output("selected", assigned.Count != 0 ? "true" : "false");
        if (assigned.Count == 0) return;

        CiPlan selected = original with
        {
            Checks = original.Checks.Where(check => assigned.ContainsKey(check.Work.Key)).ToArray(),
        };
        CheckResult[] native = selected.Checks.Any(check => check.Work.Verification is null)
            ? CiCallerTransfer.Read(resultsPath, TransferJson.Default.CheckResultArray)
                .Where(result => assigned.ContainsKey(result.Key)).ToArray()
            : [];
        var part = new VerificationPlan(selected, native);
        ValidateNativePrerequisites(part);
        CiCallerTransfer.Fresh(directory);
        CiCallerTransfer.Write(Path.Combine(directory, PartFile(ecosystem)), part,
            TransferJson.Default.VerificationPlan);
    }

    internal static void Plan(string partsDirectory, string directory, string basis,
        string candidate, string mode, string[] ecosystems)
    {
        bool full = mode switch
        {
            "true" when basis == candidate => true,
            "false" => false,
            _ => throw new InvalidDataException("Invalid adopted verification comparison mode."),
        };
        if (ecosystems.Length == 0 || ecosystems.Distinct(StringComparer.Ordinal).Count() !=
            ecosystems.Length)
            throw new InvalidDataException("Missing or repeated verification plan sources.");
        string[] paths = ecosystems.Select(PartFile).ToArray();
        if (!Directory.EnumerateFileSystemEntries(partsDirectory).Select(Path.GetFileName)
            .ToHashSet(StringComparer.Ordinal).SetEquals(paths))
            throw new InvalidDataException("Received plans differ from the selected sources.");

        VerificationPlan[] parts = ecosystems.Select(ecosystem =>
        {
            VerificationPlan part = CiCallerTransfer.Read(
                Path.Combine(partsDirectory, PartFile(ecosystem)),
                TransferJson.Default.VerificationPlan);
            CiCallerTransfer.Plan(part.Original, basis, candidate, NativeScopes[ecosystem], full);
            ValidateNativePrerequisites(part);
            if (part.Original.Checks.Length == 0)
                throw new InvalidDataException("Received an empty selected verification plan.");
            return part;
        }).ToArray();
        var original = new CiPlan(basis, candidate, Scope,
            parts.SelectMany(part => part.Original.Checks).ToArray(), full);
        original.Validate();
        var plan = new VerificationPlan(original,
            parts.SelectMany(part => part.NativePrerequisites).ToArray());
        VerificationGroup[] groups = Groups(original);
        CiCallerTransfer.Fresh(directory);
        CiCallerTransfer.Write(Path.Combine(directory, PlanFile), plan,
            TransferJson.Default.VerificationPlan);
        CiCallerTransfer.OutputJson("groups", groups, TransferJson.Default.VerificationGroupArray);
    }

    internal static async Task<CiOutcome> ExecuteAsync(string root, string transfer,
        string directory, string basis, string candidate, string index, string receiptPrefix,
        TextWriter? diagnostics, CancellationToken token)
    {
        VerificationPlan plan = Read(transfer, basis, candidate);
        VerificationGroup group = Groups(plan.Original).SingleOrDefault(group =>
            group.Index.ToString(CultureInfo.InvariantCulture) == index)
            ?? throw new InvalidDataException("Unplanned adopted verification producer.");
        Dictionary<CheckKey, string> assigned = plan.Original.VerificationPartitions();
        CiPlan partition = plan.Original with
        {
            Checks = plan.Original.Checks.Where(check => assigned[check.Work.Key] == group.Key)
                .ToArray(),
        };
        string runner = OperatingSystem.IsWindows() ? "windows-latest" :
            OperatingSystem.IsLinux() ? "ubuntu-latest" : "";
        if (runner != group.Runner)
            throw new InvalidDataException("Verification runner differs from the original plan.");
        GitMaterialization checkout = await GitMaterialization.BindAsync(root, candidate, token);
        CiCallerTransfer.External(root, directory);
        CiCallerTransfer.Fresh(directory);
        string receipt = ReceiptFile(receiptPrefix, group.Index);
        var native = plan.NativePrerequisites.Where(result => assigned[result.Key] == group.Key);
        var execution = await VerificationExecution.RunAsync(root, directory, partition, native,
            group.Tools, token);
        await GitMaterialization.ReuseOrBindAsync(checkout, root, candidate, token);
        CiCallerTransfer.Write(Path.Combine(directory, receipt),
            new CiGroupReceipt(group.Key, candidate, execution.Results, plan.Original),
            TransferJson.Default.CiGroupReceipt);
        return CiCallerTransfer.WriteOutcome(directory, partition,
            ResultCollector.Collect(partition, execution.Results), execution.Results,
            execution.Failures, [], diagnostics);
    }

    internal static CiOutcome Join(string transfer, string results, string directory,
        string basis, string candidate, string prefix)
    {
        VerificationPlan plan = Read(transfer, basis, candidate);
        VerificationGroup[] groups = Groups(plan.Original);
        var expected = groups.ToDictionary(group => ReceiptFile(prefix, group.Index),
            group => group.Key, StringComparer.Ordinal);
        var receipts = new List<KeyValuePair<string, CiGroupReceipt>>();
        if (Directory.Exists(results))
            foreach (string path in Directory.EnumerateFileSystemEntries(results))
            {
                if (!expected.TryGetValue(Path.GetFileName(path), out string? group) ||
                    !File.Exists(path))
                    throw new InvalidDataException("Unplanned verification receipt: " + path);
                receipts.Add(KeyValuePair.Create(group, CiCallerTransfer.Read(path,
                    TransferJson.Default.CiGroupReceipt)));
            }
        else if (File.Exists(results))
            throw new InvalidDataException("Expected a verification results directory.");

        Dictionary<CheckKey, string> assigned = plan.Original.VerificationPartitions();
        var native = plan.NativePrerequisites.ToDictionary(result => result.Key);
        foreach (CiGroupReceipt receipt in receipts.Select(pair => pair.Value))
            if (receipt.Results.Any(result => native.TryGetValue(result.Key, out var original) &&
                result != original))
                throw new InvalidDataException("Receipt changed a native prerequisite.");
        var (union, outcome) = ResultCollector.Join(plan.Original,
            groups.Select(group => group.Key), check => assigned[check.Work.Key],
            receipts, "Verification producer",
            requireCompleteSets: true);
        CiCallerTransfer.Fresh(directory);
        return CiCallerTransfer.WriteOutcome(directory, plan.Original, outcome, union, [], [],
            diagnostics: null);
    }

    internal static VerificationGroup[] Groups(CiPlan original)
    {
        Dictionary<CheckKey, string> assigned = original.VerificationPartitions();
        if (assigned.Count != original.Checks.Length)
            throw new InvalidDataException("Adopted plan contains unrelated native checks.");
        return original.Checks.Where(check => check.Work.Verification is not null)
            .GroupBy(check => assigned[check.Work.Key], StringComparer.Ordinal)
            .OrderBy(group => group.Key, StringComparer.Ordinal)
            .Select((group, index) =>
            {
                var tools = new SortedDictionary<string, string>(StringComparer.Ordinal);
                foreach (var (name, version) in group.SelectMany(check => check.Work.Dimensions))
                    if (!tools.TryAdd(name, version) && tools[name] != version)
                        throw new InvalidDataException("Conflicting tools in verification group.");
                string install = string.Join(' ', tools.Keys
                    .Where(tool => tool is not ("dotnet" or "z3-solver"))
                    .Select(VerificationOperation.ToolId));
                string? traceArtifact = group.Any(check => check.Work.Verification?.Kind is
                    VerificationKind.BoundaryTraceReplay or VerificationKind.NativeTestSubset)
                    ? group.Key : null;
                return new VerificationGroup(index, group.Key, group.First().Work.Runner,
                    new(tools, StringComparer.Ordinal), install, traceArtifact);
            }).ToArray();
    }

    private static VerificationPlan Read(string transfer, string basis, string candidate)
    {
        VerificationPlan plan = CiCallerTransfer.Read(Path.Combine(transfer, PlanFile),
            TransferJson.Default.VerificationPlan);
        CiCallerTransfer.Plan(plan.Original, basis, candidate, Scope);
        ValidateNativePrerequisites(plan);
        return plan;
    }

    private static void ValidateNativePrerequisites(VerificationPlan plan)
    {
        var expected = plan.Original.Checks.Where(check => check.Work.Verification is null)
            .Select(check => check.Work.Key).ToHashSet();
        foreach (CheckResult result in plan.NativePrerequisites)
            if (!expected.Remove(result.Key) || result.Candidate != plan.Original.Candidate ||
                !Enum.IsDefined(result.Status))
                throw new InvalidDataException("Unexpected verification prerequisite result.");
        if (expected.Count != 0)
            throw new InvalidDataException("Missing native verification prerequisite result.");
    }

    private static string PartFile(string ecosystem) => $"verification-{ecosystem}.json";

    private static string ReceiptFile(string prefix, int index)
    {
        // The prefix is the original plan artifact ID and the execution attempt.
        if (prefix.Split('-') is not [var artifact, var attempt] ||
            !PositiveInteger(artifact) || !PositiveInteger(attempt))
            throw new InvalidDataException("Invalid adopted verification transfer identity.");
        return $"verification-receipt-{prefix}-{index.ToString(CultureInfo.InvariantCulture)}.json";

        static bool PositiveInteger(string value) => value.Length > 0 &&
            value[0] is >= '1' and <= '9' && value.All(char.IsAsciiDigit);
    }
}
