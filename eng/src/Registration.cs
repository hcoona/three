namespace Eng;

// Keep distinct declarations even when their roots and IDs coincide.
internal sealed class Scope(RepoPath root, Scope? group, string? primary)
{
    public RepoPath Root => root;
    public Scope? Group => group;
    public string? Primary => primary;
    public RepoPath? PrimaryFile => primary is null ? null : root.Join(primary);
    public string Kind => primary is null ? "group" : "component";
    public override string ToString() => $"{Kind} '{root.Value}'";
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

        void AddComponent(string path, Component component, Scope? group)
        {
            var root = (group?.Root ?? RepoPath.Root).Join(path);
            var owner = new Scope(root, group, component.PrimaryProject);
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
            var group = new Scope(new(path), null, null);
            scopes.Add(group);
            projects.AddRange(declaration.Projects.Select(p => new Registration(group, p, false)));
            foreach (var (relative, member) in declaration.Components)
            {
                AddComponent(relative, member, group);
            }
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
