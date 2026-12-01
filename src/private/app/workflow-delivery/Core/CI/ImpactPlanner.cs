namespace WorkflowDelivery.CI;

internal static class ImpactPlanner
{
    internal static Dictionary<string, HashSet<SelectionReason>> SelectProjects(PlanRequest request,
        IReadOnlyCollection<SelectionReason>? pairedReasons = null)
    {
        ArgumentNullException.ThrowIfNull(request);
        Dictionary<string, ProjectFacts> basis = ValidateFacts(request.Basis);
        Dictionary<string, ProjectFacts> candidate = ValidateFacts(request.Candidate);
        if (request.Basis.Scope != request.Candidate.Scope)
            throw new InvalidDataException("Comparison and candidate coverage scopes differ.");
        ArgumentNullException.ThrowIfNull(request.ChangedPaths);

        var reasons = new Dictionary<string, HashSet<SelectionReason>>(StringComparer.Ordinal);
        var consumers = new Dictionary<string, HashSet<string>>(StringComparer.Ordinal);
        AddRelations(basis, consumers);
        AddRelations(candidate, consumers);

        // The binder owns committed input completeness. A paired consumer can exist
        // only at the other endpoint; the reason retains the initiating input revision.
        var pairedPaths = new HashSet<string>(StringComparer.Ordinal);
        if (pairedReasons is not null)
            foreach (SelectionReason reason in pairedReasons)
            {
                ArgumentNullException.ThrowIfNull(reason);
                ValidatePath(reason.Path);
                RequireText(reason.Project, "paired selection owner");
                if (!request.ChangedPaths.Contains(reason.Path, StringComparer.Ordinal) ||
                    (reason.Revision != request.Basis.Revision &&
                        reason.Revision != request.Candidate.Revision) ||
                    (!basis.ContainsKey(reason.Project) && !candidate.ContainsKey(reason.Project)))
                    throw new InvalidDataException("Unresolved paired selection reason.");
                if (basis.TryGetValue(reason.Project, out ProjectFacts? before))
                    ValidateQualityOwner(before, request.Basis.Verification);
                if (candidate.TryGetValue(reason.Project, out ProjectFacts? after))
                    ValidateQualityOwner(after, request.Candidate.Verification);
                AddReason(reasons, reason.Project, reason);
                pairedPaths.Add(reason.Path);
            }

        foreach (string path in request.ChangedPaths)
        {
            ValidatePath(path);
            bool known = pairedPaths.Contains(path);
            known |= SelectOwners(request.Basis, path, reasons);
            known |= SelectOwners(request.Candidate, path, reasons);
            if (!known)
                throw new InvalidDataException($"Unresolved changed path: {path}");
        }
        if (request.Full)
            foreach (string project in candidate.Keys)
                AddReason(reasons, project, new("<full>", request.Candidate.Revision, project));

        // Traverse the union: deleting a reference must not hide its former consumers.
        var pending = new Queue<string>(reasons.Keys);
        while (pending.TryDequeue(out string? project))
        {
            if (!consumers.TryGetValue(project, out HashSet<string>? dependents))
                continue;
            foreach (string dependent in dependents)
            {
                bool changed = false;
                foreach (SelectionReason reason in reasons[project].ToArray())
                    changed |= AddReason(reasons, dependent, reason);
                if (changed)
                    pending.Enqueue(dependent);
            }
        }

        return reasons;
    }

    private static Dictionary<string, ProjectFacts> ValidateFacts(RepositoryFacts facts)
    {
        ArgumentNullException.ThrowIfNull(facts);
        RequireText(facts.Revision, "revision");
        RequireText(facts.Scope, "coverage scope");
        ArgumentNullException.ThrowIfNull(facts.Errors);
        if (facts.Errors.Length != 0)
            throw new InvalidDataException(
                $"Incomplete {facts.Revision} facts: " + string.Join("; ", facts.Errors)
            );
        ArgumentNullException.ThrowIfNull(facts.Projects);
        var projects = new Dictionary<string, ProjectFacts>(StringComparer.Ordinal);
        foreach (ProjectFacts project in facts.Projects)
        {
            ArgumentNullException.ThrowIfNull(project);
            RequireText(project.Id, "project id");
            if (project.Directory == "." && project.OwnedPaths is null)
                throw new InvalidDataException(
                    $"Root project {project.Id} requires explicit owned paths.");
            if (project.Directory != ".")
                ValidatePath(project.Directory);
            if (!Enum.IsDefined(project.Origin))
                throw new InvalidDataException($"Unknown check origin for {project.Id}.");
            if (project.OwnedPaths is { } owned)
            {
                foreach (string path in owned)
                    ValidatePath(path);
                if (owned.Distinct(StringComparer.Ordinal).Count() != owned.Length)
                    throw new InvalidDataException($"Duplicate owned path for {project.Id}.");
            }
            if (project.ReleaseUnit is not null)
                RequireText(project.ReleaseUnit, "release unit");
            if (!projects.TryAdd(project.Id, project))
                throw new InvalidDataException($"Duplicate project: {project.Id}");
            ArgumentNullException.ThrowIfNull(project.Checks);
            foreach (CheckSpec check in project.Checks)
            {
                ValidateCheck(check);
                if (check.Verification is not null)
                    throw new InvalidDataException("A verification check needs a unit binding.");
            }
        }
        foreach (ProjectFacts project in facts.Projects)
        {
            ArgumentNullException.ThrowIfNull(project.Dependencies);
            ArgumentNullException.ThrowIfNull(project.QualityConsumers);
            foreach (string id in project.Dependencies.Concat(project.QualityConsumers))
                if (id is null || !projects.ContainsKey(id))
                    throw new InvalidDataException(
                        $"Unresolved relation from {project.Id} to {id}.");
        }
        var units = new HashSet<CheckKey>();
        foreach (VerificationUnit unit in facts.Verification ?? [])
        {
            ValidateCheck(unit.Work);
            RequireText(unit.Preset, "verification preset");
            CheckKey key = unit.Work.Key;
            if (unit.Work.Verification is not { } operation || !projects.ContainsKey(key.Target) ||
                !units.Add(key) || unit.NativeProjects.Any(id => !projects.ContainsKey(id)) ||
                (operation.Kind is VerificationKind.ModelCheck or VerificationKind.Z3Proof
                    ? unit.NativeProjects.Length != 0 :
                    !unit.NativeProjects.Contains(key.Target, StringComparer.Ordinal)))
                throw new InvalidDataException(
                    $"Unresolved verification unit or dependency: {key}");
        }
        ArgumentNullException.ThrowIfNull(facts.SharedInputs);
        foreach (SharedInput input in facts.SharedInputs)
        {
            ArgumentNullException.ThrowIfNull(input);
            ValidatePath(input.Path);
            ArgumentNullException.ThrowIfNull(input.Consumers);
            if ((input.Consumers.Length == 0 && input.Checks is not { Length: > 0 }) ||
                input.Consumers.Any(id => id is null || !projects.ContainsKey(id)) ||
                (input.Checks ?? []).Any(key => !units.Contains(key)))
                throw new InvalidDataException($"Unresolved shared input: {input.Path}");
        }
        ArgumentNullException.ThrowIfNull(facts.UnaffectedPaths);
        foreach (string path in facts.UnaffectedPaths)
            ValidatePath(path);
        return projects;
    }

    internal static void ValidateCheck(CheckSpec check)
    {
        ArgumentNullException.ThrowIfNull(check);
        ValidateKey(check.Key);
        RequireText(check.Runner, "runner");
        ArgumentNullException.ThrowIfNull(check.Dimensions);
        foreach ((string name, string value) in check.Dimensions)
        {
            RequireText(name, "dimension name");
            RequireText(value, "dimension value");
        }
        ArgumentNullException.ThrowIfNull(check.Prerequisites);
        foreach (CheckKey key in check.Prerequisites)
            ValidateKey(key);
        if (check.Verification is { } operation)
        {
            operation.Validate(check.Runner);
            if (check.Package is not null ||
                !operation.Tools().ToHashSet(StringComparer.Ordinal)
                    .SetEquals(check.Dimensions.Keys))
                throw new InvalidDataException("Unresolved verification tool dimensions.");
        }
        if (check.Package is { } package)
        {
            RequireText(package.Unit, "package unit");
            RequireText(package.Build, "package build");
            RequireText(package.Definition, "package definition");
            RequireText(package.ExpectedVersion, "native package version");
            ValidatePath(package.Declaration);
            ValidatePath(package.Directory);
            ValidatePath(package.EntryPoint);
            if (package.PublishDirectory is not null)
                ValidatePath(package.PublishDirectory);
            ArgumentNullException.ThrowIfNull(package.Outputs);
            foreach (PackageOutput output in package.Outputs)
            {
                ArgumentNullException.ThrowIfNull(output);
                RequireText(output.Id, "package output");
                RequireText(output.Role, "package output role");
                RequireText(output.Kind, "package output kind");
            }
            if (package.Outputs.Length == 0 ||
                package.Outputs.Select(output => output.Id).Distinct(StringComparer.Ordinal)
                    .Count() != package.Outputs.Length)
                throw new InvalidDataException("Unresolved complete package outputs.");
        }
    }

    internal static void ValidateQualityOwner(ProjectFacts project,
        VerificationUnit[]? verification = null)
    {
        bool resolvedOrigin = project.Origin switch
        {
            CheckOrigin.Preset => !string.IsNullOrWhiteSpace(project.QualityPreset),
            CheckOrigin.NativeRetained => project.QualityPreset is null,
            _ => false,
        };
        if (!resolvedOrigin || (project.Checks.Length == 0 &&
            (project.Origin != CheckOrigin.NativeRetained ||
             verification?.Any(unit => unit.References(project.Id)) != true)))
            throw new InvalidDataException($"Unresolved quality contract for {project.Id}.");
    }

    internal static void ValidateKey(CheckKey key)
    {
        ArgumentNullException.ThrowIfNull(key);
        RequireText(key.Target, "target");
        RequireText(key.Check, "check");
        RequireText(key.Variant, "variant");
    }

    internal static void RequireText(string value, string subject)
    {
        if (string.IsNullOrWhiteSpace(value))
            throw new InvalidDataException($"Missing {subject}.");
    }

    internal static void ValidatePath(string path)
    {
        RequireText(path, "repository path");
        if (path.Contains('\\') || path.Contains(':') || path.Split('/').Any(p => p is "" or
            "." or ".."))
            throw new InvalidDataException(
                $"Expected a normalized repository-relative path: {path}");
    }

    private static bool SelectOwners(
        RepositoryFacts facts,
        string path,
        Dictionary<string, HashSet<SelectionReason>> reasons
    )
    {
        bool known = facts.UnaffectedPaths.Contains(path, StringComparer.Ordinal) ||
            (facts.Verification is { Length: > 0 } && facts.SharedInputs.Any(input =>
                input.Path == path && input.Checks is { Length: > 0 }));
        foreach (string owner in NativeConsumers(facts, path))
        {
            known = true;
            AddReason(reasons, owner, new(path, facts.Revision, owner));
        }
        return known;
    }

    internal static string[] DirectConsumers(RepositoryFacts facts, string path)
    {
        IEnumerable<string> native = NativeConsumers(facts, path);
        if (facts.Verification is not { Length: > 0 }) return native.ToArray();
        return native.Concat(facts.SharedInputs.Where(input => input.Path == path)
            .SelectMany(input => input.Checks ?? []).Select(key => key.Target))
            .Distinct(StringComparer.Ordinal).ToArray();
    }

    private static IEnumerable<string> NativeConsumers(RepositoryFacts facts, string path)
    {
        // The nearest project owns a nested path; broader consumers are explicit inputs.
        ProjectFacts[] owners = facts.Projects
            .Where(p => path == p.Directory || path.StartsWith(p.Directory + "/",
                StringComparison.Ordinal))
            .ToArray();
        int longest = owners.Length == 0 ? 0 : owners.Max(p => p.Directory.Length);
        return owners.Where(p => p.OwnedPaths is null && p.Directory.Length == longest)
            .Select(p => p.Id)
            .Concat(facts.Projects.Where(p => p.OwnedPaths?.Contains(path,
                StringComparer.Ordinal) == true).Select(p => p.Id))
            .Concat(facts.SharedInputs.Where(i => i.Path == path).SelectMany(i => i.Consumers))
            .Distinct(StringComparer.Ordinal);
    }

    private static bool AddReason(
        Dictionary<string, HashSet<SelectionReason>> reasons,
        string id,
        SelectionReason reason
    )
    {
        if (!reasons.TryGetValue(id, out HashSet<SelectionReason>? items))
            reasons.Add(id, items = []);
        return items.Add(reason);
    }

    private static void AddRelations(
        Dictionary<string, ProjectFacts> projects,
        Dictionary<string, HashSet<string>> consumers
    )
    {
        void Add(string input, string consumer)
        {
            if (!consumers.TryGetValue(input, out HashSet<string>? values))
                consumers.Add(input, values = new(StringComparer.Ordinal));
            values.Add(consumer);
        }
        foreach (ProjectFacts project in projects.Values)
        {
            foreach (string dependency in project.Dependencies)
                Add(dependency, project.Id);
            foreach (string qualityConsumer in project.QualityConsumers)
                Add(project.Id, qualityConsumer);
            if (project.ReleaseUnit is not null)
                foreach (ProjectFacts member in projects.Values.Where(p => p.ReleaseUnit ==
                    project.ReleaseUnit))
                    Add(project.Id, member.Id);
        }
    }

    internal static bool SamePackage(PackageTarget? first, PackageTarget? second) =>
        first is null ? second is null : second is not null &&
        (first with { Outputs = second.Outputs }) == second &&
        first.Outputs.SequenceEqual(second.Outputs);

    internal static void ValidatePrerequisites(Dictionary<CheckKey, CheckSpec> checks)
    {
        var active = new HashSet<CheckKey>();
        var visited = new HashSet<CheckKey>();
        void Visit(CheckKey key)
        {
            if (visited.Contains(key))
                return;
            if (!checks.TryGetValue(key, out CheckSpec? check))
                throw new InvalidDataException($"Missing prerequisite: {key}");
            if (!active.Add(key))
                throw new InvalidDataException($"Cyclic check prerequisites: {key}");
            foreach (CheckKey prerequisite in check.Prerequisites)
                Visit(prerequisite);
            active.Remove(key);
            visited.Add(key);
        }
        foreach (CheckKey key in checks.Keys)
            Visit(key);
        if (checks.Values.Any(check => check.Verification is not null))
            _ = VerificationPartitions(checks);
    }

    internal static Dictionary<CheckKey, string> VerificationPartitions(
        Dictionary<CheckKey, CheckSpec> checks)
    {
        var assignments = new Dictionary<CheckKey, string>();
        var runners = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (CheckSpec check in checks.Values)
        {
            if (check.Verification is not { } operation) continue;
            if (runners.TryGetValue(operation.Producer, out string? runner) &&
                runner != check.Runner)
                throw new InvalidDataException("Conflicting verification producer runners.");
            runners[operation.Producer] = check.Runner;
            Assign(check, operation.Producer, check.Runner);
        }
        return assignments;

        void Assign(CheckSpec check, string producer, string runner)
        {
            if (check.Runner != runner ||
                (check.Verification is { } operation && operation.Producer != producer))
                throw new InvalidDataException("A prerequisite crosses verification partitions.");
            if (!assignments.TryAdd(check.Key, producer))
            {
                if (assignments[check.Key] != producer)
                    throw new InvalidDataException(
                        "A prerequisite has two verification producers.");
                return;
            }
            foreach (CheckKey prerequisite in check.Prerequisites)
                Assign(checks[prerequisite], producer, runner);
        }
    }
}
