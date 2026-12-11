using System.Globalization;
using System.Security;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using WorkflowDelivery.Repository;
using WorkflowDelivery.Platform;

namespace WorkflowDelivery.CI;

internal sealed record DotNetGroupRunResult(string Candidate, CheckResult[] Results,
    DotNetRunResult Retained, DotNetPackageRunResult Packages, CiOutcome Outcome);

// The two current contracts are explicit partitions of one unchanged original plan.
internal static partial class DotNetGroupExecution
{
    [GeneratedRegex(@"\b(?:error|warning) ((?:NU|MSB|NETSDK)[0-9]{4}):",
        RegexOptions.CultureInvariant)]
    private static partial Regex RestoreDiagnosticCode();

    [GeneratedRegex(@"\bwarning (?:NU|MSB|NETSDK)[0-9]{4}:", RegexOptions.CultureInvariant)]
    private static partial Regex RestoreWarning();

    // The product partitions reuse this group's checkout binding.
    internal static Task<DotNetGroupRunResult> RunAsync(CiPlan plan, DotNetRunRequest request,
        CancellationToken token, TextWriter? diagnostics = null) =>
        RunAsync(plan, request, null, null, token, diagnostics: diagnostics);

    internal static async Task<DotNetGroupRunResult> RunAsync(CiPlan plan,
        DotNetRunRequest request,
        Func<CiPlan, DotNetRunRequest, CancellationToken, Task<DotNetRunResult>>? retained,
        Func<CiPlan, DotNetRunRequest, CancellationToken, Task<DotNetPackageRunResult>>? packages,
        CancellationToken token,
        Func<NativeCommand, CancellationToken, Task<NativeCommandResult>>? execute = null,
        TextWriter? diagnostics = null)
    {
        plan.Validate();
        if (plan.Scope != DotNetFactsAssembler.Scope)
            throw new InvalidDataException("Unsupported native .NET group scope.");
        foreach (PlannedCheck item in plan.Checks)
            if (!(item.Origins.SequenceEqual([CheckOrigin.NativeRetained]) &&
                    item.QualityPresets.Length == 0) &&
                !(item.Origins.SequenceEqual([CheckOrigin.Preset]) &&
                    item.QualityPresets.SequenceEqual([DotNetPackageChecks.Preset])))
                throw new InvalidDataException("Unsupported native .NET group contract.");
        (CiPlan nativePlan, CiPlan packagePlan) = plan.Partition(item =>
            item.Origins[0] == CheckOrigin.NativeRetained);
        DotNetToolGroup[] present = DotNetTools.Groups(plan).Where(group =>
            plan.Checks.Any(check => DotNetTools.Group(check) == group.Key)).ToArray();
        if (present.Length > 1)
            throw new InvalidDataException("A native group executes one external tool group.");
        DotNetToolGroup? nativeGroup = present.SingleOrDefault();
        if (request.DeadlineSeconds <= 0)
            throw new InvalidDataException("Native group execution requires a positive deadline.");
        (string checkout, string scratch) = OwnedPath.RequireFreshExternalScratch(
            request.Checkout, request.Scratch,
            "Native group execution requires fresh external scratch.");
        if (!GitReader.IsCommitId(plan.Candidate))
            throw new InvalidDataException("Native group execution requires its exact candidate.");
        GitMaterialization materialization = await GitMaterialization.BindAsync(checkout,
            plan.Candidate, token);
        // Reuse each executor's complete contract validation before either product partition.
        var nativeNodes = DotNetExecution.ReadChecks(nativePlan, checkout);
        DotNetExecution.RequireCommittedProjects(nativeNodes.Keys, materialization.Revision);
        var packageNodes = await DotNetPackageExecution.ReadChecksAsync(packagePlan,
            materialization, token);
        execute ??= NativeProcess.ExecuteAsync;
        Func<NativeCommand, CancellationToken, Task<NativeCommandResult>> scoped = execute;
        int restoreIndex = 0;
        if (nativeGroup is not null)
        {
            bool linux = nativeGroup.Runner == DotNetChecks.LinuxRunner;
            if (linux && !OperatingSystem.IsLinux())
                throw new InvalidDataException("The .NET group requires its planned Linux runner.");
            DotNetNodeIdentity[] restoreEntries = linux
                ? nativeNodes.Values.Select(node => node.Identity)
                    .DistinctBy(identity => identity.Project,
                        StringComparer.FromComparison(OwnedPath.Comparison)).ToArray()
                : WindowsRestoreEntries(nativeNodes.Values.Concat(
                    packageNodes.Values.Select(package => package.Node)));
            if (!linux)
            {
                string path = await DotNetToolEnvironment.PathAsync(nativeGroup.Tools, checkout,
                    Environment.GetEnvironmentVariable("PATH"),
                    Environment.GetEnvironmentVariable("PATHEXT"), execute, token);
                scoped = DotNetToolEnvironment.Scoped(path, execute);
            }

            foreach (DotNetNodeIdentity entry in restoreEntries)
            {
                string project = Path.GetRelativePath(checkout, entry.Project);
                string[] arguments = linux
                    ? ["restore", project, "--locked-mode", "-property:Configuration=Debug",
                        "-property:ContinuousIntegrationBuild=true"]
                    : ["restore", entry.Project, .. DotNetChecks.Properties(entry.Globals)];
                await RestoreAsync(arguments, "Locked .NET restore for " + project);
            }
            if (!linux)
                await VerifyRestoreAsync(nativeNodes.Values.Concat(
                    packageNodes.Values.Select(package => package.Node)));
        }
        retained ??= (partition, partitionRequest, cancellation) =>
            DotNetExecution.RunAsync(partition, partitionRequest, scoped, cancellation,
                materialization);
        packages ??= (partition, partitionRequest, cancellation) =>
            DotNetPackageExecution.RunAsync(partition, partitionRequest, scoped, cancellation,
                materialization);
        DotNetRunResult native = await retained(nativePlan, request with
        { Scratch = Directory.CreateDirectory(Path.Combine(scratch, "retained")).FullName }, token);
        DotNetPackageRunResult package;
        try
        {
            package = packagePlan.Checks.Length == 0
                ? new(plan.Candidate, [], [], [], [], [])
                : await packages(packagePlan, request with
                { Scratch = Directory.CreateDirectory(Path.Combine(scratch, "packages")).FullName },
                    token);
        }
        catch (OperationCanceledException) when (token.IsCancellationRequested)
        {
            package = new(plan.Candidate, packagePlan.Checks.Select(item =>
                new CheckResult(plan.Candidate, item.Work.Key, CheckStatus.Cancelled)).ToArray(),
                [], [], [], []);
        }
        CheckResult[] results = [.. native.Results, .. package.Results];
        CiOutcome outcome = ResultCollector.CollectValidated(plan, results);
        if (native.Candidate != plan.Candidate || package.Candidate != plan.Candidate)
            throw new InvalidDataException("Native group result has a different candidate.");
        return new(plan.Candidate, results, native, package, outcome);

        async Task VerifyRestoreAsync(IEnumerable<DotNetGraphNode> nodes)
        {
            string input = Path.Combine(scratch, "restore-coverage-request.json");
            string wrapper = Path.Combine(scratch, "restore-coverage.proj");
            DotNetNodeIdentity[] identities = nodes.Select(node => node.Identity)
                .DistinctBy(DotNetRepositoryReader.Key,
                    new DotNetRepositoryReader.NativeIdentityComparer()).ToArray();
            await File.WriteAllTextAsync(input, JsonSerializer.Serialize(identities,
                DotNetNativeJson.Default.DotNetNodeIdentityArray), token);
            string assembly = SecurityElement.Escape(DotNetTaskHost.AssemblyPath)!;
            string requestFile = SecurityElement.Escape(input)!;
            await File.WriteAllTextAsync(wrapper, $"""
                <Project>
                  <UsingTask TaskName="WorkflowDelivery.CI.DotNetRestoreCoverageTask"
                    AssemblyFile="{assembly}" />
                  <Target Name="VerifySelectedRestore">
                    <WorkflowDelivery.CI.DotNetRestoreCoverageTask RequestFile="{requestFile}" />
                  </Target>
                </Project>
                """, token);
            await RestoreAsync(["msbuild", DotNetCli.DisableBuildServers, wrapper, "-nologo",
                "-noAutoResponse", "-target:VerifySelectedRestore"],
                "Selected .NET locked assets verification");
        }

        async Task RestoreAsync(string[] arguments, string operation)
        {
            token.ThrowIfCancellationRequested();
            var command = new NativeCommand("dotnet", checkout, arguments, request.DeadlineSeconds);
            NativeCommandResult result = await scoped(command, token);
            string log = Path.Combine(scratch,
                "restore-" + (restoreIndex++).ToString(CultureInfo.InvariantCulture) + ".log");
            string[] codes = new[] { result.Stdout, result.Stderr }
                .SelectMany(stream => RestoreDiagnosticCode().Matches(stream)
                    .Select(match => match.Groups[1].Value))
                .Distinct(StringComparer.Ordinal).Take(32).ToArray();
            string exit = result.ExitCode?.ToString(CultureInfo.InvariantCulture) ?? "unknown";
            string outcome = $"{result.Termination}, exit {exit}.";
            // Artifact evidence must be safe without runner log masking.
            try
            {
                await File.WriteAllLinesAsync(log,
                    [$"Candidate: {plan.Candidate}",
                        $"Operation: {NativeDiagnostic.Tail(operation)}",
                        $"Outcome: {outcome}", $"Diagnostic codes: {string.Join(", ", codes)}"],
                    CancellationToken.None);
            }
            catch (Exception exception) when (exception is IOException or
                UnauthorizedAccessException)
            {
                string evidenceError = "Could not retain restore evidence for " + operation + ": " +
                    NativeDiagnostic.Tail(exception.Message);
                if (result.Succeeded && !token.IsCancellationRequested)
                    throw new IOException(evidenceError, exception);
                TryReportRestoreDiagnostic(diagnostics ?? Console.Error, evidenceError);
            }
            if (token.IsCancellationRequested)
            {
                if (diagnostics is not null)
                    TryReportRestoreDiagnostic(diagnostics, operation + ": " +
                        NativeDiagnostic.Describe(result, includeStdout: true));
                token.ThrowIfCancellationRequested();
            }
            if (!result.Succeeded)
                throw new InvalidDataException(operation + " failed: " +
                    NativeDiagnostic.Describe(result, includeStdout: true));
            if (diagnostics is not null && RestoreWarnings(result) is { Length: > 0 } warnings)
                TryReportRestoreDiagnostic(diagnostics, operation + " warnings:" +
                    Environment.NewLine + warnings);
        }
    }

    private static string RestoreWarnings(NativeCommandResult result)
    {
        var warnings = new StringBuilder();
        foreach (string stream in new[] { result.Stdout, result.Stderr })
            foreach (Range range in stream.AsSpan().Split('\n'))
            {
                ReadOnlySpan<char> line = stream.AsSpan(range).Trim();
                if (!RestoreWarning().IsMatch(line)) continue;
                int remaining = NativeDiagnostic.TailLength - warnings.Length;
                if (line.Length >= remaining)
                {
                    if (remaining > 0)
                    {
                        if (char.IsHighSurrogate(line[remaining - 1])) remaining--;
                        warnings.Append(line[..remaining]);
                    }
                    return warnings.Append(" [truncated]").ToString();
                }
                warnings.Append(line).Append('\n');
            }
        return warnings.ToString().TrimEnd('\n');
    }

    private static void TryReportRestoreDiagnostic(TextWriter writer, string message)
    {
        try { RunnerLog.Write(writer, message, "  | "); }
        catch (Exception)
        {
            // A diagnostic sink failure must leave the known restore outcome intact.
        }
    }

    private static DotNetNodeIdentity[] WindowsRestoreEntries(IEnumerable<DotNetGraphNode> nodes)
    {
        var entries = new Dictionary<string, (DotNetNodeIdentity Identity, string Globals)>(
            StringComparer.FromComparison(OwnedPath.Comparison));
        foreach (DotNetGraphNode node in nodes)
        {
            // Restore through the outer project so all native frameworks share one assets
            // file. Keep the other semantic globals, including an explicit RID, if supplied.
            var globals = new Dictionary<string, string>(node.Identity.Globals,
                StringComparer.OrdinalIgnoreCase);
            globals.Remove("TargetFramework");
            var identity = new DotNetNodeIdentity(node.Identity.Project, globals);
            (string project, string key) = DotNetRepositoryReader.Key(identity);
            if (entries.TryGetValue(project, out var previous) && previous.Globals != key)
                throw new InvalidDataException(
                    "Conflicting selected .NET restore properties for " + project);
            entries.TryAdd(project, (identity, key));
        }
        return entries.Values.Select(entry => entry.Identity).ToArray();
    }
}
