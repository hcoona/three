namespace Eng;

// LAYOUT-001. Physical slots are locations, never implicit registrations.
internal static class Topology
{
    public static readonly RepoPath Assets = new("repo");

    // Root entries consumed by hosts and native tools. A new root exception
    // requires a discovery reason and a corresponding placement test.
    private static bool RepositoryPath(RepoPath path, bool directory, RepoPath? repositorySuite)
    {
        if (directory)
        {
            if (path == RepoPath.Root || path == Assets || path.Value is ".github" or ".github/workflows"
                or "LICENSES" or ".config")
            {
                return true;
            }
        }
        else if (path.Value is "AGENTS.md" or "README.md" or "LICENSE" or "COPYING" or "COPYING.LESSER"
            or ".editorconfig" or ".gitattributes" or ".gitignore" or ".yamllint"
            or ".github/pull_request_template.md" or ".config/dotnet-tools.json"
            or "apm.lock.yaml" or "apm.yml" or "global.json" or "hk.pkl" or "mise.lock" or "mise.toml"
            or "pyproject.toml" or "uv.lock" or "biome.jsonc" or "nuget.config"
            or "package.json" or "pnpm-lock.yaml" or "pnpm-workspace.yaml" or "version.json"
            or "repo/repoCatalog.pkl" or "repo/AGENTS.md" or "repo/README.md")
        {
            return true;
        }

        var container = directory ? path : path.Parent;
        return repositorySuite?.Contains(container) == true
            || container.Ancestors().Any(p => p.Value is "repo/docs" or "repo/specs"
            or "repo/verification" or "repo/tests" or "repo/scripts" or "repo/build"
            or ".github/workflows" or "LICENSES");
    }

    public static bool InChildSlot(RepoPath root, RepoPath path) =>
        path.Ancestors().Any(p => p.Parent == root && p.Name.Equals("scopes", StringComparison.OrdinalIgnoreCase));

    public static RepoPath? LocalRoot(Registrations catalog, Location query, FileRole role, Location? suite = null)
    {
        if (catalog.Boundary(query.Container) is { } root)
        {
            // A missing registration in the child slot cannot turn its
            // subtree into parent-owned source.
            return InChildSlot(root, query.Path) ? null : root;
        }

        return role == FileRole.Ordinary && RepositoryPath(query.Path, query.Directory,
            suite is { Error: null } ? suite.Path : null) ? RepoPath.Root : null;
    }

    public static IEnumerable<Diagnostic> Check(Registrations catalog, IEnumerable<RepoPath> files,
        RepoPath? repositorySuite)
    {
        foreach (var root in catalog.Roots.Select(g => g.Key))
        {
            var slot = root.Parent;
            if (slot.Name != "scopes" ||
                (slot.Parent != RepoPath.Root && !catalog.Roots.Contains(slot.Parent)))
            {
                yield return new("invalid-layout", "Expected scopes/<name> directly under a scope.", root.Value);
            }
        }

        // Explicit claims remain inputs even when ignored, untracked or
        // missing. Do not use the deduplicated paths to count claims.
        foreach (var path in files.Union(catalog.Projects.Select(group => group.Key)))
        {
            if (catalog.Boundary(path.Parent) is { } owner)
            {
                if (!InChildSlot(owner, path))
                {
                    continue;
                }
            }
            else if (RepositoryPath(path, directory: false, repositorySuite))
            {
                continue;
            }

            yield return new("invalid-layout", "Expected a registered child, repository asset or host entry.", path.Value);
        }
    }
}
