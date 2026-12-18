namespace Eng;

// A resolved repository location, using "/" only between complete segments.
internal readonly record struct RepoPath(string Value)
{
    public static readonly RepoPath Root = new(".");
    public RepoPath Join(string relative) => new(this == Root ? relative : $"{Value}/{relative}");
    public string Name => Value[(Value.LastIndexOf('/') + 1)..];
    public RepoPath Parent
    {
        get
        {
            var separator = Value.LastIndexOf('/');
            return separator < 0 ? Root : new(Value[..separator]);
        }
    }
    public RepoPath Suite => Join("tests");

    public bool Contains(RepoPath path) =>
        this == Root || this == path || path.Value.StartsWith(Value + "/", StringComparison.Ordinal);

    public IEnumerable<RepoPath> Ancestors()
    {
        for (var path = this; ; path = path.Parent)
        {
            yield return path;
            if (path == Root)
            {
                yield break;
            }
        }
    }
}

internal sealed record Location(RepoPath Path, bool Directory, Diagnostic? Error = null)
{
    public bool Missing => Error?.Code == "missing-path";
    public RepoPath Container => Directory ? Path : Path.Parent;

    // A caller may use any spelling the filesystem accepts. A catalog key
    // must also work for the exact, portable paths used by ownership.
    public Location ForRegistration(RepoPath declared)
    {
        if (Path == declared)
        {
            return this;
        }

        if (Missing)
        {
            // The same absent directory can account for multiple missing
            // registrations. Preserve both the claim and the failing segment.
            return this with
            {
                Error = new("missing-path", $"Registered path '{declared.Value}' is absent. {Error!.Message}",
                    declared.Value, [Path.Value]),
            };
        }

        return Error != null ? this : this with
        {
            Error = new("prohibited-path", $"Registration '{declared.Value}' must use the on-disk spelling '{Path.Value}'.",
                Path.Value, [declared.Value]),
        };
    }
}

internal interface IFiles
{
    FileAttributes Attributes(string path);
    byte[] Read(string path);
    IEnumerable<string> Entries(string directory);
}

internal sealed class Disk : IFiles
{
    public FileAttributes Attributes(string path) => File.GetAttributes(path);
    public byte[] Read(string path) => File.ReadAllBytes(path);
    public IEnumerable<string> Entries(string directory) => Directory.EnumerateFileSystemEntries(directory);
}

internal sealed class Paths(string root, IFiles files)
{
    private static readonly bool Windows = OperatingSystem.IsWindows();
    private static readonly StringComparison HostComparison = Windows
        ? StringComparison.OrdinalIgnoreCase : StringComparison.Ordinal;

    private readonly Dictionary<RepoPath, HashSet<string>> spellings = [];

    private string Absolute(RepoPath path) => Path.Join(root, path.Value);
    private static string Slashes(string s) => Windows ? s.Replace('\\', '/') : s;

    public static bool IsAccessError(Exception ex) => ex is IOException or UnauthorizedAccessException or ArgumentException;
    public static Diagnostic ReadFailure(RepoPath path, Exception ex) =>
        new("read-failed", $"Could not read '{path.Value}'. {ex.Message}", path.Value);

    public Location Query(string caller, string raw)
    {
        if (raw.Length == 0)
        {
            return new(RepoPath.Root, false, new("missing-path", "An empty path cannot identify a file or directory."));
        }

        var argument = Slashes(raw);
        var prefix = Slashes(root).TrimEnd('/');
        if (Path.IsPathRooted(raw))
        {
            if (argument.Equals(prefix, HostComparison))
            {
                return new(RepoPath.Root, true);
            }

            if (!argument.StartsWith(prefix + "/", HostComparison))
            {
                return new(RepoPath.Root, false, new("prohibited-path", $"'{raw}' starts outside the checkout."));
            }

            argument = argument[(prefix.Length + 1)..];
        }
        else
        {
            var relative = Slashes(Path.GetRelativePath(root, caller));
            argument = relative == "." ? argument : relative + "/" + argument;
        }

        return Walk(argument);
    }

    public Location Resolve(RepoPath path) => Walk(path.Value);

    private Location Walk(string path)
    {
        var current = RepoPath.Root;
        var directory = true;
        try
        {
            foreach (var segment in path.Split('/'))
            {
                if (!directory)
                {
                    return Blocked(current, "Cannot traverse a file.");
                }

                if (segment is "" or ".")
                {
                    continue;
                }

                if (segment == "..")
                {
                    if (current == RepoPath.Root)
                    {
                        return Blocked(current, "The '..' segment leaves the checkout.");
                    }

                    current = current.Parent;
                    continue;
                }

                current = current.Join(segment);
                if (Windows && (segment.Contains(':') || segment.EndsWith(' ') || segment.EndsWith('.')))
                {
                    return Blocked(current, "Ambiguous Windows path segment.");
                }

                var attributes = files.Attributes(Absolute(current));
                current = DiskSpelling(current);
                if ((attributes & FileAttributes.ReparsePoint) != 0)
                {
                    return Blocked(current, "Links and junctions cannot be traversed.");
                }

                directory = (attributes & FileAttributes.Directory) != 0;

                // Check the directory while it is still on the route. Even
                // a following ".." cannot cancel an inaccessible segment.
                if (directory)
                {
                    using var entries = files.Entries(Absolute(current)).GetEnumerator();
                    entries.MoveNext();
                }
            }

            return new(current, directory);
        }
        catch (Exception ex) when (ex is FileNotFoundException or DirectoryNotFoundException)
        {
            return new(current, false, new("missing-path", $"'{current.Value}' does not exist.", current.Value));
        }
        catch (Exception ex) when (IsAccessError(ex))
        {
            return new(current, false, ReadFailure(current, ex));
        }
    }

    private static Location Blocked(RepoPath path, string reason) =>
        new(path, false, new("prohibited-path", $"At '{path.Value}'. {reason}", path.Value));

    private RepoPath DiskSpelling(RepoPath path)
    {
        // The filesystem can be case-insensitive even on Linux (for
        // example, a Windows volume mounted in WSL). Consult the parent
        // only after the host has resolved the requested spelling.
        if (!spellings.TryGetValue(path.Parent, out var names))
        {
            names = files.Entries(Absolute(path.Parent))
                .Select(entry => Path.GetFileName(entry)).ToHashSet(StringComparer.Ordinal);
            spellings.Add(path.Parent, names);
        }

        var requested = path.Name;
        if (names.Contains(requested))
        {
            return path;
        }

        var match = names.FirstOrDefault(name => name.Equals(requested, StringComparison.OrdinalIgnoreCase));
        return match != null ? path.Parent.Join(match)
            : throw new IOException($"Cannot determine the on-disk spelling of '{path.Value}'.");
    }

    public Location DirectoryAt(RepoPath path)
    {
        var found = Resolve(path);
        return found.Error == null && !found.Directory ? Blocked(path, "Expected a directory.") : found;
    }

    // Unlike an owner or test root, an optional bundle directory imposes
    // no constraint on a regular file with the same name.
    public RepoPath? OptionalDirectory(RepoPath directory)
    {
        var found = Resolve(directory);
        if (found.Missing)
        {
            return null;
        }

        if (found.Error is { } error)
        {
            throw new IOException(error.Message);
        }

        return found.Directory ? found.Path : null;
    }

    public IEnumerable<RepoPath> Children(RepoPath directory)
    {
        return OptionalDirectory(directory) is { } folder
            ? files.Entries(Absolute(folder)).Select(entry => folder.Join(Path.GetFileName(entry)))
            : [];
    }

    public byte[] Read(Location file)
    {
        if (file.Error != null || file.Directory)
        {
            throw new IOException(file.Error?.Message ?? $"Expected a file at '{file.Path.Value}'.");
        }

        return files.Read(Absolute(file.Path));
    }
}
