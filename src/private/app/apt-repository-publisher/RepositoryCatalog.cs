using System.Globalization;
using System.IO.Compression;
using System.Text;

namespace AptRepositoryPublisher;

internal sealed record IndexReference(string Path, long Size, string Hash)
{
    internal string Key(string suite) =>
        $"dists/{suite}/{Path[..Path.LastIndexOf('/')]}/by-hash/SHA256/{Hash}";
}

internal sealed class RepositoryCatalog(RepositoryOptions options)
{
    private readonly Dictionary<string, (string Hash, long Size)> identities =
        new(StringComparer.Ordinal);
    private readonly SortedDictionary<string, SortedDictionary<string, PackageEntry>> slots = new(
        (from component in options.Components
         from arch in options.Architectures
         select Slot(component, arch)).ToDictionary(
            p => p, _ => new SortedDictionary<string, PackageEntry>(StringComparer.Ordinal)),
        StringComparer.Ordinal);

    internal IEnumerable<string> Paths => slots.Keys;

    private static string Slot(string component, string arch) =>
        $"{component}/binary-{arch}/Packages";

    internal Dictionary<string, IndexReference> ReadManifest(byte[] release)
    {
        var fields = DebianControl.Paragraphs(DebianControl.Utf8.GetString(release)).Single();
        // Rewriting an unknown index type or Release policy could silently remove it.
        string[] supported = [
            "Suite", "Codename", "Date", "Components", "Architectures", "Acquire-By-Hash", "SHA256",
        ];
        var components = Words(DebianControl.Required(fields, "Components"));
        var architectures = Words(DebianControl.Required(fields, "Architectures"));
        if (fields.Keys.Except(supported, StringComparer.OrdinalIgnoreCase).Any() ||
            DebianControl.Required(fields, "Suite") != options.Suite ||
            DebianControl.Required(fields, "Codename") != options.Suite ||
            DebianControl.Required(fields, "Acquire-By-Hash") != "yes" ||
            !options.Components.ToHashSet(StringComparer.Ordinal).SetEquals(components) ||
            !options.Architectures.ToHashSet(StringComparer.Ordinal).SetEquals(architectures))
        {
            throw new InvalidDataException("The signed Release has an incompatible suite layout.");
        }

        var expected = Paths.SelectMany(p => new[] { p, p + ".gz" })
            .ToHashSet(StringComparer.Ordinal);
        var refs = new Dictionary<string, IndexReference>(StringComparer.Ordinal);
        string checksums = DebianControl.Required(fields, "SHA256");
        foreach (string line in checksums.Split('\n', StringSplitOptions.RemoveEmptyEntries))
        {
            string[] parts = Words(line);
            if (parts.Length != 3 || !expected.Remove(parts[2]) || parts[0].Length != 64 ||
                !parts[0].All(char.IsAsciiHexDigit) ||
                !long.TryParse(parts[1], NumberStyles.None, CultureInfo.InvariantCulture,
                    out long size))
            {
                throw new InvalidDataException("Invalid SHA256 entry in the signed Release.");
            }

            refs.Add(parts[2], new(parts[2], size, parts[0].ToLowerInvariant()));
        }

        if (expected.Count != 0)
        {
            throw new InvalidDataException("The signed Release omits a Packages index.");
        }

        return refs;
    }

    internal void Load(string path, byte[] plain)
    {
        foreach (var fields in DebianControl.Paragraphs(DebianControl.Utf8.GetString(plain)))
        {
            var entry = new PackageEntry(fields);
            entry.ValidateArchiveFields();
            CheckIdentity(entry);
            identities.TryAdd(entry.PoolKey, (entry.Sha256, entry.Size));
            string suffix = $"/binary-{entry.Architecture}/Packages";
            bool matches = entry.Architecture == "all" ||
                path.EndsWith(suffix, StringComparison.Ordinal);
            if (!matches || !slots[path].TryAdd(entry.PoolKey, entry))
            {
                throw new InvalidDataException($"Unexpected or duplicate entry in {path}.");
            }
        }
    }

    internal bool Include(PackageEntry entry)
    {
        if (entry.Architecture != "all" &&
            !options.Architectures.Contains(entry.Architecture, StringComparer.Ordinal))
        {
            throw new InvalidDataException($"Unadvertised architecture {entry.Architecture}.");
        }

        CheckIdentity(entry);

        bool changed = false;
        foreach (string arch in options.Architectures)
        {
            if (entry.Architecture == "all" || entry.Architecture == arch)
            {
                changed |= slots[Slot(options.Component, arch)].TryAdd(entry.PoolKey, entry);
            }
        }

        return changed;
    }

    private void CheckIdentity(PackageEntry entry)
    {
        if (identities.TryGetValue(entry.PoolKey, out var prior) &&
            prior != (entry.Sha256, entry.Size))
        {
            throw new InvalidDataException($"Conflicting bytes for {entry.PoolKey}.");
        }
    }

    internal byte[] Encode(string path)
    {
        var text = new StringBuilder();
        foreach (var entry in slots[path].Values)
        {
            entry.WriteTo(text);
        }

        return DebianControl.Utf8.GetBytes(text.ToString());
    }

    internal static byte[] Compress(byte[] bytes)
    {
        using var output = new MemoryStream();
        using (var gzip = new GZipStream(output, CompressionLevel.Optimal, leaveOpen: true))
        {
            gzip.Write(bytes);
        }

        return output.ToArray();
    }

    internal byte[] Release(IEnumerable<IndexReference> refs)
    {
        var text = new StringBuilder();
        string date = DateTimeOffset.UtcNow.ToString("R", CultureInfo.InvariantCulture);
        text.Append("Suite: ").Append(options.Suite).Append('\n')
            .Append("Codename: ").Append(options.Suite).Append('\n')
            .Append("Date: ").Append(date).Append('\n')
            .Append("Architectures: ").AppendJoin(' ', options.Architectures).Append('\n')
            .Append("Components: ").AppendJoin(' ', options.Components).Append('\n')
            .Append("Acquire-By-Hash: yes\nSHA256:\n");
        foreach (var index in refs.OrderBy(i => i.Path, StringComparer.Ordinal))
        {
            text.Append(' ').Append(index.Hash).Append(' ')
                .Append(index.Size.ToString(CultureInfo.InvariantCulture))
                .Append(' ').Append(index.Path).Append('\n');
        }

        return DebianControl.Utf8.GetBytes(text.ToString());
    }

    private static string[] Words(string text) =>
        text.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);
}
