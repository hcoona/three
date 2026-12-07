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

        PoolKey = $"pool/{Name}/{Name}_{PoolVersion(Version)}_{Architecture}.deb";
    }

    internal string Name { get; }
    internal string Version { get; }
    internal string Architecture { get; }
    internal string PoolKey { get; }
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

    private static string PoolVersion(string version)
    {
        int colon = version.IndexOf(':');
        int epoch = 0;
        if (colon >= 0 && !int.TryParse(version.AsSpan(0, colon), NumberStyles.None,
                CultureInfo.InvariantCulture, out epoch))
        {
            throw new InvalidDataException("Invalid Debian version epoch.");
        }

        string body = version[(colon + 1)..];
        int dash = body.LastIndexOf('-');
        string upstream = dash < 0 ? body : body[..dash];
        string revision = dash < 0 ? "0" : body[(dash + 1)..];
        if (upstream.Length == 0 || !char.IsAsciiDigit(upstream[0]) ||
            revision.Length == 0 || revision.Contains(':'))
        {
            throw new InvalidDataException("Invalid Debian upstream version or revision.");
        }

        upstream = NormalizeVersionPart(upstream);
        revision = NormalizeVersionPart(revision);
        // Keep component delimiters when omitting them would change how dpkg splits the version.
        string prefix = epoch != 0 || upstream.Contains(':')
            ? epoch.ToString(CultureInfo.InvariantCulture) + ":" : string.Empty;
        string suffix = revision != "0" || upstream.Contains('-') ? "-" + revision : string.Empty;
        return prefix + upstream + suffix;
    }

    private static string NormalizeVersionPart(string part)
    {
        // dpkg compares digit runs numerically. An absent terminal digit run compares equal to 0.
        string normalized = LeadingZeroes().Replace(part, string.Empty);
        return char.IsAsciiDigit(normalized[^1]) ? normalized : normalized + "0";
    }

    [GeneratedRegex(@"(?<![0-9])0+(?=[0-9])")]
    private static partial Regex LeadingZeroes();

    [GeneratedRegex(@"\A[a-z0-9][a-z0-9.+-]+\z")]
    private static partial Regex PackageName();

    [GeneratedRegex(@"\A(?:[0-9]+:)?[0-9][a-zA-Z0-9.+:~-]*\z")]
    private static partial Regex PackageVersion();
}
