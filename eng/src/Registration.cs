namespace Eng;

// Keep distinct declarations even when their roots and IDs coincide.
internal abstract class Scope(RepoPath root)
{
    public RepoPath Root => root;
    public abstract string Kind { get; }
    public virtual string? Primary => null;
    public RepoPath? PrimaryFile => Primary is { } path ? root.Join(path) : null;
    public override string ToString() => $"{Kind} '{root.Value}'";
}

internal sealed class ComponentScope(RepoPath root, GroupScope? group, string primary) : Scope(root)
{
    public override string Kind => "component";
    public override string Primary => primary;
    public GroupScope? Group => group;
}

internal sealed class GroupScope(RepoPath root) : Scope(root)
{
    public override string Kind => "group";
}

internal sealed class JointContractScope(RepoPath root, string[] participants) : Scope(root)
{
    public override string Kind => "joint-contract";
    public string[] Participants => participants;
}

internal sealed record Registration(Scope Owner, string ProjectPath, bool Primary)
{
    public RepoPath File => Owner.Root.Join(ProjectPath);
}

internal sealed class Registrations
{
    public IReadOnlyList<Scope> Scopes { get; }
    public ILookup<RepoPath, Registration> Projects { get; }
    public ILookup<string, Scope> RootsIgnoringCase { get; }
    public ILookup<RepoPath, Scope> Roots { get; }
    public IEnumerable<RepoPath> PrimaryFiles => Projects.Where(g => g.Any(p => p.Primary)).Select(g => g.Key);

    public Registrations(Catalog catalog)
    {
        var scopes = new List<Scope>();
        var projects = new List<Registration>();

        void AddComponent(string path, Component component, GroupScope? group)
        {
            var root = (group?.Root ?? RepoPath.Root).Join(path);
            var owner = new ComponentScope(root, group, component.PrimaryProject);
            scopes.Add(owner);
            projects.Add(new(owner, component.PrimaryProject, true));
            projects.AddRange(component.AdditionalProjects.Select(p => new Registration(owner, p, false)));
        }

        foreach (var (path, component) in catalog.Components)
        {
            AddComponent(path, component, null);
        }

        foreach (var (path, declaration) in catalog.Groups)
        {
            var group = new GroupScope(new(path));
            scopes.Add(group);
            projects.AddRange(declaration.Projects.Select(p => new Registration(group, p, false)));
            foreach (var (relative, member) in declaration.Components)
            {
                AddComponent(relative, member, group);
            }
        }

        foreach (var (path, contract) in catalog.JointContracts)
        {
            var owner = new JointContractScope(new(path), contract.Participants);
            scopes.Add(owner);
            projects.AddRange(contract.Projects.Select(p => new Registration(owner, p, false)));
        }

        Scopes = scopes;
        Roots = scopes.ToLookup(s => s.Root);
        RootsIgnoringCase = scopes.ToLookup(s => s.Root.Value, StringComparer.OrdinalIgnoreCase);
        Projects = projects.ToLookup(p => p.File);
    }

    // The deepest root is a location, even when two owners claim it.
    public RepoPath? Boundary(RepoPath directory)
    {
        foreach (var path in directory.Ancestors())
        {
            if (Roots.Contains(path))
            {
                return path;
            }
        }

        return null;
    }

    public IEnumerable<Scope> Parents(Scope child) =>
        child.Root.Parent.Ancestors().SelectMany(p => Roots[p]);
}
