namespace Eng;

// Scope identity is by declaration, even when roots or native IDs conflict.
internal abstract class Scope(RepoPath root)
{
    public RepoPath Root => root;
    public virtual RepoPath AssetRoot => root;
    public abstract string Kind { get; }
    public virtual IReadOnlyList<Registration> Projects => [];
    public override string ToString() => $"{Kind} '{root.Value}'";
}

internal sealed class RepositoryScope() : Scope(RepoPath.Root)
{
    public override string Kind => "repository";
    public override RepoPath AssetRoot => Topology.Assets;
}

// Only declared owners may receive project registrations.
internal abstract class RegisteredScope : Scope
{
    protected RegisteredScope(RepoPath root, IEnumerable<string> paths) : base(root)
    {
        Projects = paths.Select(path => new Registration(this, path)).ToArray();
    }

    public override IReadOnlyList<Registration> Projects { get; }
}

internal sealed class ComponentScope(RepoPath root, GroupScope? group, Component component)
    : RegisteredScope(root, component.AdditionalProjects.Prepend(component.PrimaryProject))
{
    public override string Kind => "component";
    public string Primary => component.PrimaryProject;
    public RepoPath PrimaryFile => Root.Join(Primary);
    public GroupScope? Group => group;
    public IReadOnlyDictionary<string, string> Contracts => component.Contracts;
}

internal sealed class GroupScope(RepoPath root, Group group) : RegisteredScope(root, group.Projects)
{
    public override string Kind => "group";
}

internal sealed class JointContractScope(RepoPath root, JointContract contract)
    : RegisteredScope(root, contract.Projects)
{
    public override string Kind => "joint-contract";
    public string[] Participants => contract.Participants;
}

internal sealed record Registration(RegisteredScope Owner, string ProjectPath)
{
    public RepoPath File => Owner.Root.Join(ProjectPath);
    public bool Primary => Owner is ComponentScope component && component.Primary == ProjectPath;
}

internal sealed class Registrations
{
    public RepositoryScope Repository { get; } = new();
    public IReadOnlyList<Scope> Scopes { get; }
    public ILookup<RepoPath, Registration> Projects { get; }
    public ILookup<string, RegisteredScope> RootsIgnoringCase { get; }
    public ILookup<RepoPath, RegisteredScope> Roots { get; }
    public IEnumerable<RepoPath> PrimaryFiles => Projects.Where(g => g.Any(p => p.Primary)).Select(g => g.Key);

    public Registrations(Catalog catalog)
    {
        var registered = new List<RegisteredScope>();
        foreach (var (path, component) in catalog.Components)
        {
            registered.Add(new ComponentScope(new(path), null, component));
        }

        foreach (var (path, declaration) in catalog.Groups)
        {
            var group = new GroupScope(new(path), declaration);
            registered.Add(group);
            foreach (var (relative, member) in declaration.Components)
            {
                registered.Add(new ComponentScope(group.Root.Join(relative), group, member));
            }
        }

        foreach (var (path, contract) in catalog.JointContracts)
        {
            registered.Add(new JointContractScope(new(path), contract));
        }

        // Enclosure has one root. A file lookup has no catch-all registration.
        Scopes = [Repository, .. registered];
        Roots = registered.ToLookup(s => s.Root);
        RootsIgnoringCase = registered.ToLookup(s => s.Root.Value, StringComparer.OrdinalIgnoreCase);
        Projects = registered.SelectMany(s => s.Projects).ToLookup(p => p.File);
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

    // Nearest first. A nested component and its parent can both be
    // direct members of the same group, so membership is a separate link.
    public IEnumerable<Scope> Parents(Scope child) =>
        child is RepositoryScope ? [] :
            child.Root.Parent.Ancestors().SelectMany(p => Roots[p]).Append<Scope>(Repository);
}
