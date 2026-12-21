using System.Text;

namespace Eng;

internal sealed record Local(Location Query, Inspection File, Location? Suite, string[] Guidance, Diagnostic[] Gaps);
internal sealed record Inventory(Dictionary<RepoPath, Inspection> Files, Dictionary<RepoPath, RepoPath> Suites,
    Diagnostic[] Problems, IReadOnlySet<RepoPath>? Names = null);

internal sealed class Checkout(string root, string caller, RunProcess run, IFiles files)
{
    private static readonly UTF8Encoding Utf8 = new(false, true);
    private readonly Paths paths = new(root, files);
    private Deployments? deployments;

    public string Root => root;
    private Deployments Lock => deployments ??= Deployments.Load(paths);

    public static async Task<Checkout> OpenAsync(string cwd, RunProcess run, IFiles files, bool rejectWarnings = false)
    {
        var git = await run(cwd, "git", "rev-parse", "--show-toplevel");
        if (git.ExitCode != 0 || (rejectWarnings && git.Error.Length != 0))
        {
            throw new InvalidDataException($"Cannot identify the Git worktree. {git.Error}");
        }

        var path = Utf8.GetString(git.Output);
        if (path.EndsWith('\n'))
        {
            path = path[..^1];
        }

        if (!Path.IsPathFullyQualified(path) || path.Contains('\0'))
        {
            throw new InvalidDataException("Git did not supply an absolute worktree path.");
        }

        return new(Path.GetFullPath(path), cwd, run, files);
    }

    public Dictionary<RepoPath, Inspection> ReadClaims(Registrations catalog) =>
        catalog.PrimaryFiles.ToDictionary(path => path,
            path => Inspect(paths.Resolve(path).ForRegistration(path), registered: true));

    private Inspection Inspect(Location file, bool registered)
    {
        if (file.Error is { } error)
        {
            return Inspection.Failed(error);
        }

        var path = file.Path;
        if (file.Directory)
        {
            return registered
                ? Inspection.Failed(new("invalid-declaration", "Expected a project file, found a directory.", path.Value))
                : new(FileRole.Ordinary);
        }

        try
        {
            if (Lock.Error is { } failure)
            {
                return Inspection.Failed(failure);
            }

            if (!registered && !ProjectInspector.Candidate(path) && !Lock.Contains(path))
            {
                return new(FileRole.Ordinary);
            }

            var bytes = paths.Read(file);
            var copy = Lock.Match(path, bytes);
            if (copy?.Error != null)
            {
                return copy;
            }

            var bundle = false;
            if (path.Name == "apm.yml")
            {
                try
                {
                    bundle = Lock.HasBundle(paths, path.Parent);
                }
                catch (Exception ex) when (Paths.IsAccessError(ex) || ex is InvalidDataException or YamlDotNet.Core.YamlException)
                {
                    return ProjectInspector.DisputedBundle(path, bytes, new("unresolved-evidence",
                        $"Cannot establish the APM bundle. {ex.Message}", path.Value,
                        ex is BundleEvidenceException input ? [input.EvidencePath] : null));
                }

                if (copy != null && bundle)
                {
                    return ProjectInspector.DisputedBundle(path, bytes, new("unresolved-evidence",
                        "An authored bundle also uses this deployed manifest.", path.Value));
                }
            }

            return copy ?? ProjectInspector.Inspect(path, bytes, bundle, ReadSupportingFile);
        }
        catch (Exception ex) when (Paths.IsAccessError(ex))
        {
            return Inspection.Failed(Paths.ReadFailure(path, ex));
        }
    }

    private byte[]? ReadSupportingFile(RepoPath path)
    {
        var file = paths.Resolve(path);
        if (file.Missing)
        {
            return null;
        }

        var bytes = paths.Read(file);
        if (Lock.Match(file.Path, bytes)?.Error is { } mismatch)
        {
            throw new InvalidDataException(mismatch.Message);
        }

        return bytes;
    }

    // An incorrectly cased registration can still refer to the queried
    // directory. Never fall back past it. A distinct sibling on a
    // case-sensitive filesystem does not establish that boundary.
    private Diagnostic? BoundaryMismatch(Registrations catalog, RepoPath directory, RepoPath? boundary)
    {
        foreach (var ancestor in directory.Ancestors().TakeWhile(p => p != boundary))
        {
            foreach (var scope in catalog.RootsIgnoringCase[ancestor.Value])
            {
                var resolved = paths.Resolve(scope.Root);
                if (resolved.Path == ancestor)
                {
                    return resolved.ForRegistration(scope.Root).Error;
                }
            }
        }

        return null;
    }

    public Local ReadLocal(Registrations catalog, string argument, IReadOnlyDictionary<RepoPath, Inspection> claims)
    {
        var query = paths.Query(caller, argument);
        // Reuse a primary observation only after validating the caller's route.
        // A bad file registration does not change the role of a directory.
        var registered = !query.Directory && catalog.Projects.Contains(query.Path);
        var file = registered && query.Error == null && claims.TryGetValue(query.Path, out var primary)
            ? primary : Inspect(query, registered);
        if (file.Error != null)
        {
            return new(query, file, null, [], []);
        }

        var directory = query.Container;
        var boundary = Topology.LocalRoot(catalog, query, file.Role);
        Location? suite = null;
        if (file.Role is FileRole.Ordinary or FileRole.Project)
        {
            if (BoundaryMismatch(catalog, directory, boundary) is { } mismatch)
            {
                return new(query, Inspection.Failed(mismatch), null, [], []);
            }

            if (boundary is { } rootPath)
            {
                var assets = rootPath == RepoPath.Root ? catalog.Repository.AssetRoot : rootPath;
                suite = paths.DirectoryAt(assets.Suite);
            }
            else if (file.Role == FileRole.Ordinary && directory.Ancestors().Any(p =>
                p.Value.Equals(catalog.Repository.AssetRoot.Suite.Value, StringComparison.OrdinalIgnoreCase)))
            {
                // A case-insensitive match is only a reason to probe. The
                // resolved suite must actually enclose this query.
                suite = paths.DirectoryAt(catalog.Repository.AssetRoot.Suite);
            }
        }

        var guidance = new List<string>();
        var gaps = new List<Diagnostic>();

        void AddGuidance(RepoPath path)
        {
            var found = paths.Resolve(path);
            if (found.Missing)
            {
                return;
            }

            try
            {
                var copy = Lock.Match(found.Path, paths.Read(found));
                if (copy == null)
                {
                    guidance.Add(found.Path.Value);
                }
                else if (copy.Error != null)
                {
                    throw new IOException(copy.Error.Message);
                }
            }
            catch (Exception ex) when (Paths.IsAccessError(ex))
            {
                gaps.Add(new("guidance-unavailable", $"Cannot establish guidance. {ex.Message}", path.Value));
            }
        }

        foreach (var ancestor in directory.Ancestors().Reverse())
        {
            AddGuidance(ancestor.Join("AGENTS.md"));
        }

        if (suite is { Error: null } && suite.Path.Contains(directory))
        {
            AddGuidance(suite.Path.Join("README.md"));
        }

        return new(query, file, suite, guidance.ToArray(), gaps.ToArray());
    }

    public async Task<Inventory> ReadInventoryAsync(Registrations catalog, bool includeScopes, bool layout)
    {
        var git = await run(root, "git", "ls-files", "-z", "--cached", "--others", "--exclude-standard");
        var problems = new List<Diagnostic>();
        var candidates = new HashSet<RepoPath>();
        var suites = new Dictionary<RepoPath, RepoPath>();
        if (git.ExitCode != 0 || git.Error.Length > 0)
        {
            problems.Add(new("incomplete-scan", $"Git could not confirm coverage. {git.Error}".TrimEnd(),
                ScanScope(git.Error)));
        }

        var filesInGit = layout ? new HashSet<RepoPath>() : null;
        CollectNames(git.Output, candidates, problems, filesInGit);

        // Repository tests can supply shared evidence, but the repository
        // is not a fallback registration for unowned files.
        var roots = catalog.Roots.Select(group => group.Key);
        foreach (var scope in includeScopes ? roots.Prepend(catalog.Repository.Root) : roots)
        {
            if (scope != RepoPath.Root)
            {
                var owner = paths.DirectoryAt(scope).ForRegistration(scope);
                if (owner.Error != null)
                {
                    problems.Add(owner.Error);
                    continue;
                }
            }

            var assets = scope == RepoPath.Root ? catalog.Repository.AssetRoot : scope;
            var suite = paths.DirectoryAt(assets.Suite);
            if (suite.Error == null)
            {
                suites[scope] = suite.Path;
            }
            else if (!suite.Missing)
            {
                problems.Add(suite.Error);
            }
        }

        if (filesInGit != null)
        {
            problems.AddRange(Topology.Check(catalog, filesInGit,
                suites.TryGetValue(RepoPath.Root, out var repositorySuite) ? repositorySuite : null));
        }

        var inspected = new Dictionary<RepoPath, Inspection>();
        foreach (var path in candidates.Union(catalog.Projects.Select(group => group.Key)))
        {
            var file = paths.Resolve(path);
            // A failed path lookup cannot establish presence. A failure to
            // read a file after resolving its path still proves it exists.
            if (file.Error is { Code: "read-failed" } gap)
            {
                problems.Add(new("incomplete-scan", "Cannot establish which project files are present.", gap.Path));
            }

            // Check claims with their exact spelling, but reconcile Git's
            // (possibly stale) name against the file present on disk.
            if (catalog.Projects.Contains(path))
            {
                inspected[path] = Inspect(file.ForRegistration(path), registered: true);
            }

            if (!candidates.Contains(path) || file.Missing)
            {
                continue;
            }

            // A linked leaf still has a known on-disk name. Do not turn
            // an unrelated Package.json on a case-sensitive host into a project.
            var leafKnown = file.Error == null || (file.Error.Code == "prohibited-path"
                && file.Path.Value.Equals(path.Value, StringComparison.OrdinalIgnoreCase));
            var actual = leafKnown ? file.Path : path;
            if (!catalog.Projects.Contains(actual) && !inspected.ContainsKey(actual)
                && (!leafKnown || ProjectInspector.Candidate(actual)))
            {
                inspected[actual] = Inspect(file, registered: false);
            }
        }

        return new(inspected, suites, problems.ToArray(), filesInGit);
    }

    private static string ScanScope(string warning)
    {
        // A warning already prevents success, regardless of locale. Narrow
        // the diagnostic only when Git identifies one relative directory.
        const string prefix = "warning: could not open directory '";
        if (warning.StartsWith(prefix, StringComparison.Ordinal) && !warning.Contains('\n'))
        {
            var end = warning.LastIndexOf("/'", StringComparison.Ordinal);
            if (end > prefix.Length)
            {
                var path = warning[prefix.Length..end];
                if (path.Split('/').All(segment => segment is not ("" or "." or "..")))
                {
                    return path;
                }
            }
        }

        return ".";
    }

    private static void CollectNames(ReadOnlySpan<byte> bytes, HashSet<RepoPath> candidates, List<Diagnostic> problems,
        HashSet<RepoPath>? filesInGit)
    {
        while (!bytes.IsEmpty)
        {
            var end = bytes.IndexOf((byte)0);
            if (end < 0)
            {
                problems.Add(new("incomplete-scan", "Git returned a truncated path.", "."));
                break;
            }

            try
            {
                var name = Utf8.GetString(bytes[..end]);
                if (name.Split('/').Any(part => part is "" or "." or "..")
                    || (OperatingSystem.IsWindows() && name.Contains('\\')))
                {
                    problems.Add(new("incomplete-scan", "Git returned an invalid relative path.", "."));
                }
                else
                {
                    var path = new RepoPath(name);
                    filesInGit?.Add(path);
                    if (ProjectInspector.Candidate(path, StringComparison.OrdinalIgnoreCase))
                    {
                        candidates.Add(path);
                    }
                }
            }
            catch (DecoderFallbackException)
            {
                problems.Add(new("incomplete-scan", "Git returned a path that is not valid UTF-8.", "."));
            }

            bytes = bytes[(end + 1)..];
        }
    }
}
