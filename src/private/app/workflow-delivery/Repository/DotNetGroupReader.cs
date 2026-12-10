using System.Text.Json;
using WorkflowDelivery.CI;
using WorkflowDelivery.Platform;

namespace WorkflowDelivery.Repository;

internal sealed record DotNetGroupRequest(MaterializedEndpoint Basis,
    MaterializedEndpoint Candidate, bool Full,
    DotNetReadFiles BasisFiles, DotNetReadFiles CandidateFiles,
    DotNetRunRequest Completion);
// One endpoint's .NET and Node facts, with and without the control-run inputs.
internal sealed record GroupEndpointFacts(RepositoryFacts DotNet, RepositoryFacts Node,
    RepositoryFacts NativeDotNet, RepositoryFacts NativeNode);
internal sealed record DotNetGroupReadback(CiPlan Plan, ScopeCoordinate[] Basis,
    ScopeCoordinate[] Candidate)
{
    internal string[] DocumentationCandidates { get; init; } = [];
}

// The root caller joins actual native responsibilities before the shared scope binder.
internal static class DotNetGroupReader
{
    internal static readonly string[] CallerSources = [".github/workflows/ci.yml",
        "eng/scripts/Bootstrap-CiControl.ps1",
        "src/private/app/workflow-delivery/CI/Callers/DotNetCiCaller.cs",
        "src/private/app/workflow-delivery/CI/Callers/NodeCiCaller.cs",
        ".config/dotnet-tools.json", "src/private/app/workflow-delivery/CI/Callers/CiCallerCli.cs",
        "src/private/app/workflow-delivery/CI/Callers/CiCallerTransfer.cs",
        "src/private/app/workflow-delivery/CI/Callers/ControlCiCaller.cs",
        "mise.toml", "mise.lock", "eng/scripts/locked_tool_versions.py",
        "eng/dotnet-frameworks/mise.toml", "eng/dotnet-frameworks/mise.lock",
        CiScope.SkippedTestSummary];

    internal static async Task<DotNetGroupReadback> ReadAsync(DotNetGroupRequest request,
        ScopeInputs scope, CancellationToken token)
    {
        GitComparison comparison = await new GitReader(request.Candidate.Directory).CompareAsync(
            request.Basis.Reference, request.Candidate.Reference, token);
        GitMaterialization basis = await GitMaterialization.BindAsync(request.Basis.Directory,
            comparison.Basis, token);
        GitMaterialization candidate = await GitMaterialization.BindAsync(
            request.Candidate.Directory,
            comparison.Candidate, token);
        return await ReadAsync(request, scope, comparison, basis, candidate, token);
    }

    // The caller has already compared and bound both request endpoints in this invocation.
    internal static async Task<DotNetGroupReadback> ReadAsync(DotNetGroupRequest request,
        ScopeInputs scope, GitComparison comparison, GitMaterialization basis,
        GitMaterialization candidate, CancellationToken token,
        string[]? basisResources = null, string[]? candidateResources = null,
        ScopeCoordinate[]? documentation = null)
    {
        // Earlier native queries may have changed tracked files; re-check before evaluation.
        basis = await GitMaterialization.ReuseOrBindAsync(basis, request.Basis.Directory,
            comparison.Basis.Commit, token);
        candidate = await GitMaterialization.ReuseOrBindAsync(candidate,
            request.Candidate.Directory, comparison.Candidate.Commit, token);
        if (scope.Comparison != new CiComparison(comparison.Basis.Commit,
                comparison.Candidate.Commit, request.Full))
            throw new InvalidDataException("Scope has a different native comparison.");
        bool sameEndpoint = comparison.Basis.Commit == comparison.Candidate.Commit &&
            string.Equals(basis.Root, candidate.Root, OwnedPath.Comparison);
        DotNetRevisionInputs before = await new DotNetRepositoryReader(basis,
            request.BasisFiles).ReadAsync(token);
        DotNetRevisionInputs after = sameEndpoint && request.BasisFiles == request.CandidateFiles
            ? before :
            await new DotNetRepositoryReader(candidate, request.CandidateFiles).ReadAsync(token);
        ILookup<string, ScopeResponsibility>? afterPreparation = null;
        if (scope.ChangedPaths.Length != 0)
        {
            afterPreparation = await GithubReleasePreparationScope.ReadAsync(candidate, after,
                request.CandidateFiles, candidateResources ?? [], token);
            var beforePreparation = sameEndpoint ? afterPreparation :
                await GithubReleasePreparationScope.ReadAsync(basis, before,
                    request.BasisFiles, basisResources ?? [], token);
            scope = scope.WithResponsibilities(comparison,
                GithubReleasePreparationScope.Attach(scope.Basis, beforePreparation),
                GithubReleasePreparationScope.Attach(scope.Candidate, afterPreparation));
        }
        ControlInputFacts? controlBasis = ControlInputs.Read(before, false);
        ControlInputFacts controlCandidate = ControlInputs.Read(after, true) ??
            throw new InvalidDataException("Missing candidate control inputs.");
        NodeRevisionInputs basisNode = await (await NodeReaderAsync(basis, token)).ReadAsync(token);
        (GroupEndpointFacts first, _) = Facts(before, basisNode, controlBasis, false);
        NodeRevisionInputs candidateNode = sameEndpoint ? basisNode :
            await (await NodeReaderAsync(candidate, token)).ReadAsync(token);
        (GroupEndpointFacts second, after) = Facts(after, candidateNode, controlCandidate, true);
        ScopeInputs joined = Join(scope, comparison, first, second);
        PlanRequest bound = joined.Bind(first.DotNet, second.DotNet);
        CiPlan plan = await DotNetFactsAssembler.CompleteAsync(
            DotNetFactsAssembler.Select(bound, after), request.Completion, token);
        return new(plan, joined.Basis, joined.Candidate)
        {
            DocumentationCandidates = afterPreparation is not null &&
                documentation is { Length: > 0 }
                ? DocumentationRecords.TryClassify(() =>
                    DocumentationRecords.RootPaths(documentation, second, afterPreparation)) : [],
        };
    }

    // Resolve the endpoint's locked mise environment and PNPM executable once, as
    // `mise exec --locked node pnpm` would for each query, then run PNPM directly.
    private static async Task<NodeRepositoryReader> NodeReaderAsync(
        GitMaterialization endpoint, CancellationToken token)
    {
        using JsonDocument variables = JsonDocument.Parse(await NativeProcess.RunAsync("mise",
            endpoint.Root, ["env", "--locked", "--json", "node", "pnpm"], token));
        Dictionary<string, string> environment = variables.RootElement.EnumerateObject()
            .ToDictionary(variable => variable.Name, variable => variable.Value.GetString() ??
                throw new InvalidDataException("Unsupported mise environment value."));
        string pnpm = (await NativeProcess.RunAsync("mise", endpoint.Root,
            ["which", "--locked", "pnpm"], token)).Trim();
        if (!Path.IsPathFullyQualified(pnpm))
            throw new InvalidDataException("mise did not resolve a locked PNPM executable.");
        return new(endpoint, (arguments, query) => NativeProcess.RunAsync(pnpm, endpoint.Root,
            arguments, query, environment));
    }

    internal static (GroupEndpointFacts Facts, DotNetRevisionInputs DotNet) Facts(
        DotNetRevisionInputs dotnet, NodeRevisionInputs node, ControlInputFacts? control,
        bool candidate)
    {
        DotNetRevisionInputs joined = WithControlInputs(dotnet, control, candidate);
        return (new(DotNetFactsAssembler.Assemble(joined, []),
            NodeFactsAssembler.Assemble(NodeGroupReader.WithControlInputs(node, control,
                candidate)),
            DotNetFactsAssembler.Assemble(dotnet, []), NodeFactsAssembler.Assemble(node)),
            joined);
    }

    // Selection uses the joined facts. A consumer absent from the native facts is reached only
    // through the application-defined control-run inputs and is reported as such.
    internal static ScopeInputs Join(ScopeInputs scope, GitComparison comparison,
        GroupEndpointFacts basis, GroupEndpointFacts candidate)
    {
        // Validate complete relations, including unselected and removed members.
        ImpactPlanner.SelectProjects(new(basis.DotNet, candidate.DotNet, [], false));
        ImpactPlanner.SelectProjects(new(basis.Node, candidate.Node, [], false));
        return scope.WithResponsibilities(comparison,
            Endpoint(scope.Basis, comparison.Basis, basis),
            Endpoint(scope.Candidate, comparison.Candidate, candidate));

        static ScopeCoordinate[] Endpoint(ScopeCoordinate[] rows, GitRevision revision,
            GroupEndpointFacts facts)
        {
            if (new[] { facts.DotNet, facts.NativeDotNet, facts.Node, facts.NativeNode }.Any(
                    item => item.Revision != revision.Commit))
                throw new InvalidDataException("Native responsibility has a different endpoint.");
            bool control = revision.Entries.Any(entry =>
                entry.Path == NodeGroupReader.ControlProject);
            return rows.Select(row => row.Present ? row with
            {
                Reasons = [.. row.Reasons,
                    .. Reasons(facts.DotNet, facts.NativeDotNet, "dotnet", row.Path),
                    .. Reasons(facts.Node, facts.NativeNode, "node", row.Path)],
            } : row).ToArray();

            ScopeResponsibility[] Reasons(RepositoryFacts facts, RepositoryFacts nativeFacts,
                string owner, string path)
            {
                var consumers = ImpactPlanner.DirectConsumers(nativeFacts, path)
                    .ToHashSet(StringComparer.Ordinal);
                return ImpactPlanner.DirectConsumers(facts, path).Order(StringComparer.Ordinal)
                    .Select(id =>
                    {
                        ProjectFacts project = facts.Projects.Single(project => project.Id == id);
                        if (!consumers.Contains(id))
                            return new ScopeResponsibility(owner, id, "control-run-input",
                                Sources(control ? NodeGroupReader.ControlProject : path, path));
                        string source = owner == "dotnet" ? project.Id :
                            project.Directory + "/package.json";
                        return new ScopeResponsibility(owner, id, "native-consumer",
                            Sources(source, path));
                    }).ToArray();
            }

            static string[] Sources(string source, string path) => new[] { source, path }
                .Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToArray();
        }
    }

    internal static DotNetRevisionInputs WithControlInputs(DotNetRevisionInputs inputs,
        ControlInputFacts? control, bool candidate)
    {
        bool owner = inputs.Revision.Entries.Any(entry => entry.Path ==
            NodeGroupReader.ControlProject);
        if ((owner ? control is null : control is not null || candidate) ||
            (control is not null && control.Revision != inputs.Revision.Commit))
            throw new InvalidDataException("Unresolved native .NET control owner or build.");
        string[] consumers = inputs.Nodes.Where(node => node.Project != "dirs.proj")
            .Select(node => node.Project).Distinct(StringComparer.Ordinal).ToArray();
        var shared = new Dictionary<string, HashSet<string>>(StringComparer.Ordinal);
        foreach (SharedInput input in inputs.SelectionInputs)
            GitPathOwnership.AddSharedInput(shared, input.Path, input.Consumers);
        foreach (ControlSourceInput input in control?.Sources ?? [])
            GitPathOwnership.AddSharedInput(shared, input.Path, consumers);
        foreach (string path in CallerSources)
        {
            GitEntry? entry = inputs.Revision.Entries.SingleOrDefault(entry => entry.Path == path);
            if (entry is not null && (entry.ObjectType != "blob" ||
                entry.Mode is not ("100644" or "100755")))
                throw new InvalidDataException("Unsupported .NET group caller input: " + path);
            GitPathOwnership.AddSharedInput(shared, path, consumers);
        }
        return inputs with { SelectionInputs = GitPathOwnership.GroupSharedInputs(shared) };
    }

}
