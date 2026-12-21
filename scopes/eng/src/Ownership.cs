namespace Eng;

internal sealed class Ownership
{
    private readonly Registrations catalog;
    private readonly IReadOnlyDictionary<RepoPath, Inspection> declarations;
    private readonly Dictionary<Scope, List<Diagnostic>> conflicts;
    private readonly Dictionary<Scope, List<Scope>> suiteConflicts;

    public Ownership(Registrations catalog, IReadOnlyDictionary<RepoPath, Inspection> declarations)
    {
        this.catalog = catalog;
        this.declarations = declarations;

        conflicts = catalog.Scopes.ToDictionary(s => s, _ => new List<Diagnostic>());
        suiteConflicts = catalog.Scopes.ToDictionary(s => s, _ => new List<Scope>());

        IndexCollisions(catalog.RootsIgnoringCase, "root-conflict");
        var identities = catalog.Scopes.Where(s => Id(s) != null)
            .GroupBy(s => Id(s)!, StringComparer.OrdinalIgnoreCase);
        IndexCollisions(identities, "identity-conflict");

        // Conflicting declarations are still boundaries. Never search again
        // for a healthier ancestor after choosing the deepest root.
        foreach (var child in catalog.Scopes)
        {
            // A claim at the asset root would give two owners the same
            // direct suite, even without a registration inside tests/.
            if (child.Root.Value.Equals(catalog.Repository.AssetRoot.Value, StringComparison.OrdinalIgnoreCase))
            {
                suiteConflicts[catalog.Repository].Add(child);
                conflicts[child].Add(new("root-conflict", $"{child} claims the repository asset root.",
                    child.Root.Value, [catalog.Repository.Root.Value]));
            }

            var suites = child.Root.Ancestors().Where(p => p.Name.Equals("tests", StringComparison.OrdinalIgnoreCase));
            foreach (var suite in suites)
            {
                IEnumerable<Scope> owners = catalog.RootsIgnoringCase[suite.Parent.Value];
                if (suite.Parent.Value.Equals(catalog.Repository.AssetRoot.Value, StringComparison.OrdinalIgnoreCase))
                {
                    owners = owners.Append(catalog.Repository);
                }

                foreach (var parent in owners)
                {
                    suiteConflicts[parent].Add(child);
                    conflicts[child].Add(new("root-conflict", $"{child} is inside the test tree of {parent}.",
                        child.Root.Value, [parent.Root.Value]));
                }
            }

            // A separate catalog key must not smuggle members under a contract.
            foreach (var parent in child.Root.Parent.Ancestors()
                .SelectMany(p => catalog.RootsIgnoringCase[p.Value]).OfType<JointContractScope>())
            {
                var error = new Diagnostic("root-conflict", $"{parent} cannot contain {child}.",
                    child.Root.Value, [parent.Root.Value]);
                conflicts[parent].Add(error);
                conflicts[child].Add(error);
            }

            if (child is ComponentScope component)
            {
                var mismatches = catalog.Parents(child)
                    .Where(parent => parent switch
                    {
                        GroupScope group => group != component.Group,
                        ComponentScope enclosing => enclosing.Group != component.Group,
                        _ => false
                    })
                    .ToArray();
                if (mismatches.Length > 0)
                {
                    conflicts[child].Add(new("invalid-membership",
                        $"{child} does not share the membership of {string.Join(", ", mismatches.AsEnumerable())}.",
                        child.Root.Value, mismatches.Select(s => s.Root.Value).ToArray()));
                }
            }
        }

        CheckParticipants();
    }

    private void CheckParticipants()
    {
        // Resolve references after detecting all component conflicts. IDs
        // come from the checkout, not the directory name or a Group Path.
        var components = catalog.Scopes.OfType<ComponentScope>()
            .Where(c => Id(c) != null && conflicts[c].Count == 0)
            .Select(c => Id(c)!).ToHashSet(StringComparer.Ordinal);
        foreach (var contract in catalog.Scopes.OfType<JointContractScope>())
        {
            foreach (var id in contract.Participants)
            {
                if (!components.Contains(id))
                {
                    conflicts[contract].Add(new("invalid-participant",
                        $"{contract} needs a unique registered component with ID '{id}'.", contract.Root.Value));
                }
            }
        }
    }

    private string? Id(Scope scope) =>
        scope is ComponentScope component ? declarations[component.PrimaryFile].Name : null;

    private void IndexCollisions(IEnumerable<IGrouping<string, Scope>> groups, string code)
    {
        foreach (var group in groups.Where(g => g.Count() > 1))
        {
            var message = $"Competing claims for '{group.Key}' by {string.Join(", ", group)}.";
            foreach (var scope in group)
            {
                conflicts[scope].Add(new(code, message, scope.Root.Value,
                    group.Where(other => other != scope).Select(other => other.Root.Value).ToArray()));
            }
        }
    }

    private IEnumerable<Diagnostic> CheckRegistration(RepoPath path, Inspection file, RepoPath? boundary,
        RepoPath? suite)
    {
        var registrations = catalog.Projects[path].ToArray();
        if (file.Role == FileRole.Project && registrations.Length == 0)
        {
            yield return new("unregistered-project", $"Project '{path.Value}' has no registration.", path.Value);
        }

        if (registrations.Length > 1)
        {
            var names = string.Join(", ", registrations.Select(p => p.Owner));
            yield return new("registration-conflict", $"Multiple registrations by {names}.", path.Value,
                registrations.Select(p => p.Owner.Root.Value).ToArray());
        }

        foreach (var claim in registrations)
        {
            if (file.Role is FileRole.Configuration or FileRole.Deployment)
            {
                yield return new("registration-conflict", $"{claim.Owner} registered a {file.Role} file as a project.",
                    path.Value, [claim.Owner.Root.Value]);
            }

            if (Topology.InChildSlot(claim.Owner.Root, path))
            {
                yield return new("misplaced-project", $"Claim by {claim.Owner} enters a reserved child slot.",
                    path.Value, [claim.Owner.Root.Value]);
            }
            else if (boundary is { } root && claim.Owner.Root != root)
            {
                var names = string.Join(", ", catalog.Roots[root]);
                yield return new("misplaced-project", $"Claim by {claim.Owner} crosses the boundary of {names}.",
                    path.Value, [claim.Owner.Root.Value, root.Value]);
            }
        }

        if (file.IsTest && suite?.Contains(path.Parent) != true)
        {
            yield return new("misplaced-project", "An explicit test project must be in its owner's direct tests/ tree.",
                path.Value);
        }
    }

    public Result Context(Local local)
    {
        var path = local.Query.Path;
        if (local.File.Error is { } error)
        {
            // A resolved file can have competing or misplaced declarations
            // even if inspection could not establish its role.
            if (local.Query.Error == null && !local.Query.Directory)
            {
                return new([error, .. CheckRegistration(path, local.File, catalog.Boundary(path.Parent), null)]);
            }
            return Result.Error(error);
        }

        if (local.File.Role is FileRole.Configuration or FileRole.Deployment)
        {
            var role = local.File.Role == FileRole.Configuration ? "configuration" : "deployment";
            return new(local.Gaps, new(path.Value, role, local.Guidance));
        }

        var boundary = Topology.LocalRoot(catalog, local.Query, local.File.Role, local.Suite);
        var problems = catalog.PrimaryFiles.Select(p => declarations[p])
            .Where(f => f.HidesIdentity).Select(f => f.Error!).ToList();
        if (local.File.Role == FileRole.Project)
        {
            problems.AddRange(CheckRegistration(path, local.File, boundary,
                local.Suite is { Error: null } found ? found.Path : null));
        }

        if (boundary is not { } root)
        {
            problems.Add(new("no-owner", "No registered owner or repository asset matches this path.", path.Value));
            return new(problems.ToArray());
        }

        IEnumerable<Scope> owners = root == RepoPath.Root ? [catalog.Repository] : catalog.Roots[root];
        foreach (var candidate in owners)
        {
            problems.AddRange(conflicts[candidate]);
            if (candidate is ComponentScope component
                && declarations[component.PrimaryFile] is { Name: null, HidesIdentity: false } declaration)
            {
                // A conclusive lack of ID rejects an ownership lookup even
                // when the declaration's role remains uncertain.
                var cause = declaration.Error;
                problems.Add(cause is { Incomplete: true }
                    ? cause with { Code = "missing-identity" }
                    : cause ?? MissingIdentity(component));
            }
        }

        if (problems.Count > 0)
        {
            return new(problems.Distinct().ToArray());
        }

        // Only optional context can be incomplete past this point.
        var owner = owners.Single();
        problems.AddRange(local.Gaps);
        string? tests = null;
        if (suiteConflicts[owner].Count != 0)
        {
            problems.Add(new("test-root-unavailable", $"Another owner claims part of the test tree of {owner}.",
                owner.AssetRoot.Suite.Value, suiteConflicts[owner].Select(s => s.Root.Value).ToArray()));
        }
        else if (local.Suite is { Error: null } suite)
        {
            tests = suite.Path.Value;
        }
        else if (local.Suite is { Missing: false, Error: { } cause })
        {
            problems.Add(new("test-root-unavailable", cause.Message, cause.Path));
        }

        var project = local.File.Role == FileRole.Project ? catalog.Projects[path].Single() : null;
        var context = new ContextInfo(path.Value, "owned", local.Guidance,
            Describe(owner),
            project == null ? null : Describe(project), tests);
        return new(problems.ToArray(), context);
    }

    private static Diagnostic MissingIdentity(ComponentScope owner) =>
        new("missing-identity", $"The primary project of {owner} supplies no Component ID.", owner.PrimaryFile.Value);

    private OwnerInfo Describe(Scope owner) =>
        new(owner.Kind, owner.Root.Value, Id(owner), (owner as ComponentScope)?.Primary,
            (owner as JointContractScope)?.Participants);

    private static ProjectInfo Describe(Registration project) => new(project.ProjectPath, project.Primary);

    // ENG-005/006: use the same verified chain for navigation and suite
    // eligibility. Only the actual owner supplies projects and commitments.
    private ScopeInfo[] VerifiedScopes(Inventory inventory)
    {
        ScopeInfo Row(Scope scope)
        {
            var chain = catalog.Parents(scope).Prepend(scope).ToArray();
            var eligible = chain.Where(s => inventory.Suites.ContainsKey(s.Root))
                .Select(s => inventory.Suites[s.Root].Value).ToArray();
            var direct = inventory.Suites.TryGetValue(scope.Root, out var suite) ? suite.Value : null;
            var projects = scope.Projects.OrderBy(p => p.ProjectPath, StringComparer.Ordinal)
                .Select(Describe).ToArray();
            var component = scope as ComponentScope;
            return new(Describe(scope), scope.AssetRoot.Value, direct, eligible, chain.Length > 1 ? chain[1].Root.Value : null,
                component?.Group?.Root.Value, projects, component?.Contracts);
        }

        return catalog.Scopes.OrderBy(s => s.Root.Value, StringComparer.Ordinal).Select(Row).ToArray();
    }

    public Result Verify(Inventory inventory, bool includeScopes = false)
    {
        var problems = new List<Diagnostic>(inventory.Problems);
        foreach (var scope in catalog.Scopes)
        {
            problems.AddRange(conflicts[scope]);
            if (includeScopes && scope.Root.Ancestors().Any(p =>
                p.Value.Equals(RepoPath.Root.Suite.Value, StringComparison.OrdinalIgnoreCase)))
            {
                problems.Add(new("root-conflict", $"{scope} overlaps the repository suite.", scope.Root.Value));
            }

            if (scope is ComponentScope component && declarations[component.PrimaryFile] is { Error: null, Name: null })
            {
                problems.Add(MissingIdentity(component));
            }
        }

        var enumerated = !inventory.Problems.Any(p => p.Code == "incomplete-scan");
        foreach (var (path, file) in inventory.Files)
        {
            if (file.Error is { } error && (enumerated || error.Code != "missing-path"))
            {
                problems.Add(error);
            }

            var boundary = catalog.Boundary(path.Parent);
            problems.AddRange(CheckRegistration(path, file, boundary,
                boundary is { } root && inventory.Suites.TryGetValue(root, out var suite) ? suite : null));
        }

        return new(problems.Distinct().ToArray(),
            Scopes: includeScopes && problems.Count == 0 ? VerifiedScopes(inventory) : null);
    }
}
