using WorkflowDelivery.CI;
using WorkflowDelivery.Platform;

namespace WorkflowDelivery.Repository;

internal sealed record DotNetSelection(PlanRequest Request,
    IReadOnlyDictionary<string, HashSet<SelectionReason>> Reasons,
    IReadOnlyDictionary<string, DotNetGraphNode[]> CandidateNodes,
    ReleaseUnitDeclaration[] CandidateUnits);

// Aggregate native variants only for selection. Later completion still receives
// every candidate native identity; empty checks here are not execution obligations.
internal static class DotNetFactsAssembler
{
    internal const string Scope = "dotnet/native-endpoint-selection-v1";

    internal static async Task<CiPlan> CompleteAsync(DotNetSelection selection,
        DotNetRunRequest request, CancellationToken token,
        Func<Platform.NativeCommand, CancellationToken, Task<Platform.NativeCommandResult>>?
            execute = null)
    {
        HashSet<string> resolve = VerificationInputs.ProjectsToResolve(selection.Request.Candidate,
            selection.CandidateUnits, selection.Reasons.Keys);
        // Resolve every selected contract before invoking even native version hooks.
        DotNetPackageContext[] packages = selection.Request.Candidate.Projects.Where(project =>
            resolve.Contains(project.Id) &&
            (project.Origin != CheckOrigin.NativeRetained || project.QualityPreset is not null))
            .Select(project => DotNetPackageChecks.Resolve(project, selection)).ToArray();
        resolve.ExceptWith(packages.Select(package => package.Project));
        string[] tools = resolve.SelectMany(project =>
            selection.CandidateNodes.GetValueOrDefault(project) ?? []).SelectMany(node =>
            node.RequiredTools ?? []).Distinct(StringComparer.Ordinal)
            .Order(StringComparer.Ordinal).ToArray();
        string checkout = Path.TrimEndingDirectorySeparator(Path.GetFullPath(request.Checkout));
        string scratch = Path.TrimEndingDirectorySeparator(Path.GetFullPath(request.Scratch));
        if (!Path.IsPathFullyQualified(request.Checkout) ||
            !Path.IsPathFullyQualified(request.Scratch) || request.DeadlineSeconds <= 0 ||
            !Directory.Exists(scratch) || Directory.EnumerateFileSystemEntries(scratch).Any() ||
            OwnedPath.Overlap(scratch, checkout))
            throw new InvalidDataException("Native projection requires fresh external scratch.");
        if (!GitReader.IsCommitId(selection.Request.Candidate.Revision))
            throw new InvalidDataException("Native projection requires its exact candidate.");
        GitMaterialization bound = await GitMaterialization.BindAsync(checkout,
            selection.Request.Candidate.Revision, token);
        Func<Platform.NativeCommand, CancellationToken, Task<Platform.NativeCommandResult>>
            native = execute ?? Platform.NativeProcess.ExecuteAsync;
        ProjectFacts[] retained = RetainedProjects(selection, resolve,
            await VersionsAsync(tools, bound, checkout, native, token), token);
        if (packages.Any(package => !Path.GetFullPath(package.Node.Identity.Project).Equals(
                Path.GetFullPath(Path.Combine(checkout, package.Project)),
                OperatingSystem.IsWindows() ?
                    StringComparison.OrdinalIgnoreCase : StringComparison.Ordinal)))
            throw new InvalidDataException("Different selected package checkout identity.");
        var checks = new Dictionary<string, CheckSpec[]>(StringComparer.Ordinal);
        int index = 0;
        foreach (DotNetPackageContext package in packages)
            checks.Add(package.Project, await DotNetPackageChecks.ProjectAsync(package,
                checkout, Path.Combine(scratch, "version-" + index++ + ".json"),
                Math.Min(request.DeadlineSeconds, 30), native, token));
        RepositoryFacts candidate = selection.Request.Candidate with
        {
            Projects = retained.Select(project =>
                checks.TryGetValue(project.Id, out CheckSpec[]? package) ? project with
                { Checks = package } : project).ToArray()
        };
        return CiPlanner.PlanSelected(selection.Request with { Candidate = candidate },
            selection.Reasons);
    }

    // Planned external tool versions come from the candidate's committed configuration and are
    // read only for tools that a selected project declares.
    internal static async Task<Dictionary<string, string>> VersionsAsync(string[] tools,
        GitMaterialization candidate, string checkout,
        Func<Platform.NativeCommand, CancellationToken, Task<Platform.NativeCommandResult>>
            execute, CancellationToken token)
    {
        var versions = new Dictionary<string, string>(StringComparer.Ordinal);
        if (tools.Contains("python"))
            versions.Add("python", (await candidate.ReadOptionalTextAsync(".python-version",
                token) ?? throw new InvalidDataException(
                    "Missing committed Python runtime selection.")).Trim());
        if (tools.Contains("node"))
        {
            Platform.NativeCommandResult answer = await execute(new("mise", checkout,
                Release.LockedToolSelection.Query("node"), 30), token);
            if (!answer.Succeeded)
                throw new InvalidDataException("Native locked node query failed: " +
                    (answer.Error ?? answer.Stderr.Trim()));
            versions.Add("node", Release.LockedToolSelection.Selected("node", checkout,
                answer.Stdout));
        }
        if (tools.Contains("npm")) versions.Add("npm", DotNetTools.Bundled);
        foreach ((string tool, string version) in versions) DotNetTools.Version(tool, version);
        return versions;
    }

    internal static CiPlan Complete(DotNetSelection selection, CancellationToken token,
        IReadOnlyDictionary<string, string>? versions = null) =>
        CiPlanner.PlanSelected(selection.Request with
        {
            Candidate = selection.Request.Candidate with
            {
                Projects = RetainedProjects(selection, VerificationInputs.ProjectsToResolve(
                    selection.Request.Candidate, selection.CandidateUnits, selection.Reasons.Keys),
                    versions, token)
            }
        }, selection.Reasons);

    private static ProjectFacts[] RetainedProjects(DotNetSelection selection,
        HashSet<string> resolve, IReadOnlyDictionary<string, string>? versions,
        CancellationToken token)
    {
        var identities = new HashSet<(string Project, string Globals)>(
            new DotNetRepositoryReader.NativeIdentityComparer());
        RepositoryFacts candidate = selection.Request.Candidate;
        var completed = new List<ProjectFacts>();
        foreach (ProjectFacts project in candidate.Projects)
        {
            token.ThrowIfCancellationRequested();
            if (!resolve.Contains(project.Id))
            {
                completed.Add(project);
                continue;
            }
            if (project.Origin != CheckOrigin.NativeRetained || project.QualityPreset is not null)
                throw new InvalidDataException("Selected adopted .NET quality requires its " +
                    "native package adapter: " + project.Id);
            if (!selection.CandidateNodes.TryGetValue(project.Id, out DotNetGraphNode[]? nodes))
                throw new InvalidDataException("Missing selected candidate native identities: " +
                    project.Id);
            var checks = new List<CheckSpec>();
            foreach (DotNetGraphNode node in nodes.Where(node => !node.OuterBuild))
            {
                if (!identities.Add(DotNetRepositoryReader.Key(node.Identity)))
                    throw new InvalidDataException("Duplicate selected complete native identity.");
                checks.AddRange(DotNetChecks.Expand(project.Id, node, versions));
            }
            if (checks.Count == 0)
                throw new InvalidDataException("Selected project has no native inner identity: " +
                    project.Id);
            completed.Add(project with { Checks = checks.ToArray() });
        }
        return completed.ToArray();
    }

    internal static DotNetSelection Select(DotNetRevisionInputs basis,
        DotNetRevisionInputs candidate, string[] changedPaths, bool full,
        string[] basisUnaffected, string[] candidateUnaffected)
    {
        var request = new PlanRequest(Assemble(basis, basisUnaffected),
            Assemble(candidate, candidateUnaffected), changedPaths, full);
        return Select(request, candidate);
    }

    internal static DotNetSelection Select(PlanRequest request, DotNetRevisionInputs candidate)
    {
        if (request.Candidate.Revision != candidate.Revision.Commit ||
            request.Candidate.Scope != Scope || request.Basis.Scope != Scope)
            throw new InvalidDataException("Different bound native .NET selection context.");
        Dictionary<string, HashSet<SelectionReason>> selected =
            ImpactPlanner.SelectProjects(request);
        return new(request, selected, candidate.Nodes.Where(node => node.Project != "dirs.proj")
            .GroupBy(node => node.Project, StringComparer.Ordinal)
            .ToDictionary(group => group.Key, group => group.Select(node => node.Native).ToArray(),
                StringComparer.Ordinal), candidate.Units);
    }

    internal static RepositoryFacts Assemble(DotNetRevisionInputs inputs,
        string[] unaffectedPaths)
    {
        var nodes = inputs.Nodes.ToDictionary(node => DotNetRepositoryReader.Key(
            node.Native.Identity), new DotNetRepositoryReader.NativeIdentityComparer());
        var business = inputs.Nodes.Where(node => node.Project != "dirs.proj")
            .GroupBy(node => node.Project, StringComparer.Ordinal).ToArray();
        var dependencies = business.ToDictionary(group => group.Key,
            _ => new HashSet<string>(StringComparer.Ordinal), StringComparer.Ordinal);
        var references = new Dictionary<(string Project, string Globals),
            HashSet<(string Project, string Globals)>>(
                new DotNetRepositoryReader.NativeIdentityComparer());
        foreach (DotNetGraphEdge edge in inputs.Graph.Edges)
        {
            var consumer = DotNetRepositoryReader.Key(edge.Consumer);
            var dependency = DotNetRepositoryReader.Key(edge.Dependency);
            DotNetBoundNode from = nodes[consumer];
            DotNetBoundNode to = nodes[dependency];
            if (!references.TryGetValue(consumer, out var targets))
                references.Add(consumer, targets = new(
                    new DotNetRepositoryReader.NativeIdentityComparer()));
            targets.Add(dependency);
            if (from.Project != "dirs.proj" && to.Project == "dirs.proj")
                throw new InvalidDataException("Unsupported business reference to discovery node.");
            if (from.Project != "dirs.proj" && from.Project != to.Project)
                dependencies[from.Project].Add(to.Project);
        }
        var shared = new Dictionary<string, HashSet<string>>(StringComparer.Ordinal);
        foreach (DotNetBoundInput input in inputs.Inputs.Where(input => input.Path is not null))
        {
            var consumer = DotNetRepositoryReader.Key(input.Native.Consumer);
            string project = nodes[consumer].Project;
            Add(input.Path!, project == "dirs.proj" ? Reachable(consumer) : [project]);
        }
        foreach (SharedInput input in inputs.SelectionInputs)
            Add(input.Path, input.Consumers);
        Dictionary<string, string> membership = DotNetReleaseUnits.Associate(inputs);
        foreach (ReleaseUnitDeclaration unit in inputs.Units)
            Add(unit.SourcePath, membership.Where(pair => pair.Value == unit.Id)
                .Select(pair => pair.Key).ToArray());
        ProjectFacts[] projects = business.Select(group =>
        {
            QualitySelection? quality = inputs.Quality[group.Key];
            return new ProjectFacts(group.Key, DotNetRepositoryReader.Parent(group.Key),
                dependencies[group.Key].Order(StringComparer.Ordinal).ToArray(), [],
                membership.GetValueOrDefault(group.Key),
                quality?.Preset, [], group.SelectMany(node => node.OwnedPaths)
                    .Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToArray(),
                quality is null ? CheckOrigin.NativeRetained : CheckOrigin.Preset);
        }).OrderBy(project => project.Id, StringComparer.Ordinal).ToArray();
        var facts = new RepositoryFacts(inputs.Revision.Commit, Scope, projects,
            GitPathOwnership.GroupSharedInputs(shared), unaffectedPaths, []);
        return inputs.Verification?.Attach(facts) ?? facts;

        string[] Reachable((string Project, string Globals) root)
        {
            var visited = new HashSet<(string Project, string Globals)>(
                new DotNetRepositoryReader.NativeIdentityComparer());
            var pending = new Queue<(string Project, string Globals)>();
            var consumers = new HashSet<string>(StringComparer.Ordinal);
            pending.Enqueue(root);
            while (pending.TryDequeue(out var identity))
            {
                if (!visited.Add(identity)) continue;
                string project = nodes[identity].Project;
                if (project != "dirs.proj") consumers.Add(project);
                if (references.TryGetValue(identity, out var targets))
                    foreach (var dependency in targets) pending.Enqueue(dependency);
            }
            return consumers.Order(StringComparer.Ordinal).ToArray();
        }

        void Add(string path, string[] consumers)
        {
            if (consumers.Length == 0) return;
            if (!shared.TryGetValue(path, out HashSet<string>? values))
                shared.Add(path, values = new(StringComparer.Ordinal));
            values.UnionWith(consumers);
        }
    }
}
