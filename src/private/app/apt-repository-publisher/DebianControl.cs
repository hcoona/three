using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;

namespace AptRepositoryPublisher;

internal static class DebianControl
{
    internal static readonly UTF8Encoding Utf8 = new(false, true);

    // A continuation includes its leading space or tab, including a Debian description's " ." line.
    internal static IEnumerable<Dictionary<string, string>> Paragraphs(string text)
    {
        var fields = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        string? key = null;
        foreach (string line in text.Replace("\r\n", "\n", StringComparison.Ordinal).Split('\n'))
        {
            if (line.Length == 0)
            {
                if (fields.Count != 0)
                {
                    yield return fields;
                    fields = new(StringComparer.OrdinalIgnoreCase);
                }

                key = null;
                continue;
            }

            if (line.Any(c => char.IsControl(c) && c != '\t'))
            {
                throw new InvalidDataException("Control character in a Debian control paragraph.");
            }

            if (line[0] is ' ' or '\t' && key is not null)
            {
                fields[key] += "\n" + line;
                continue;
            }

            int colon = line.IndexOf(':', StringComparison.Ordinal);
            if (colon <= 0 || !line[..colon].All(c => char.IsAsciiLetterOrDigit(c) || c == '-'))
            {
                throw new InvalidDataException("Malformed Debian control field.");
            }

            key = line[..colon];
            if (!fields.TryAdd(key, line[(colon + 1)..].TrimStart(' ', '\t')))
            {
                throw new InvalidDataException($"Duplicate Debian control field {key}.");
            }
        }

        if (fields.Count != 0)
        {
            yield return fields;
        }
    }

    internal static string Required(Dictionary<string, string> fields, string key) =>
        fields.TryGetValue(key, out string? value) && value.Length != 0
            ? value : throw new InvalidDataException($"Missing Debian control field {key}.");

    internal static string Digest(ReadOnlySpan<byte> bytes) =>
        Convert.ToHexStringLower(SHA256.HashData(bytes));

    internal static async Task<string> DigestAsync(Stream stream, CancellationToken ct) =>
        Convert.ToHexStringLower(await SHA256.HashDataAsync(stream, ct).ConfigureAwait(false));
}

internal sealed partial class PackageEntry
{
    private readonly Dictionary<string, string> fields;

    internal PackageEntry(Dictionary<string, string> fields)
    {
        this.fields = fields;
        Name = DebianControl.Required(fields, "Package");
        Version = DebianControl.Required(fields, "Version");
        Architecture = DebianControl.Required(fields, "Architecture");
        DebianControl.Required(fields, "Maintainer");
        DebianControl.Required(fields, "Description");
        if (!PackageName().IsMatch(Name) || !PackageVersion().IsMatch(Version) ||
            !RepositoryOptions.ArchitectureName().IsMatch(Architecture))
        {
            throw new InvalidDataException("Invalid package name, version or architecture.");
        }
    }

    internal string Name { get; }
    internal string Version { get; }
    internal string Architecture { get; }
    internal string PoolKey => $"pool/{Name}/{Name}_{Version}_{Architecture}.deb";
    internal string Sha256 => DebianControl.Required(fields, "SHA256");
    internal long Size => long.Parse(
        DebianControl.Required(fields, "Size"), NumberStyles.None, CultureInfo.InvariantCulture);

    internal void SetArchive(long size, string digest)
    {
        fields.Remove("MD5sum");
        fields.Remove("SHA1");
        fields.Remove("SHA512");
        fields["Filename"] = PoolKey;
        fields["Size"] = size.ToString(CultureInfo.InvariantCulture);
        fields["SHA256"] = digest;
    }

    internal void ValidateArchiveFields()
    {
        if (DebianControl.Required(fields, "Filename") != PoolKey || Sha256.Length != 64 ||
            !Sha256.All(char.IsAsciiHexDigit) || Size <= 0)
        {
            throw new InvalidDataException("Invalid archive reference in the signed index.");
        }
    }

    internal void WriteTo(StringBuilder text)
    {
        text.Append("Package: ").Append(Name).Append('\n');
        foreach (var (name, value) in fields.OrderBy(f => f.Key, StringComparer.OrdinalIgnoreCase))
        {
            if (!name.Equals("Package", StringComparison.OrdinalIgnoreCase))
            {
                text.Append(name).Append(':');
                if (value.Length > 0 && value[0] != '\n')
                {
                    text.Append(' ');
                }

                text.Append(value).Append('\n');
            }
        }

        text.Append('\n');
    }

    [GeneratedRegex(@"\A[a-z0-9][a-z0-9.+-]+\z")]
    private static partial Regex PackageName();

    [GeneratedRegex(@"\A(?:[0-9]+:)?[0-9][a-zA-Z0-9.+:~-]*\z")]
    private static partial Regex PackageVersion();
}
