namespace DevCredentialBridge;

internal static class AzureArtifactsSource
{
    private const string Prefix = "https://pkgs.dev.azure.com/";

    internal static string? ReadKey(Uri source)
    {
        if (!source.IsAbsoluteUri
            || !source.OriginalString.StartsWith(Prefix, StringComparison.OrdinalIgnoreCase))
        {
            return null;
        }

        // Validate the original segments before Uri can compress dot segments,
        // resolve an alternate authority, or normalize any escapes.
        string[] segments = source.OriginalString[Prefix.Length..].Split('/');
        bool valid = segments switch
        {
            [var organization, "_packaging", var feed, "nuget", "v3", "index.json"] =>
                IsOrganization(organization) && IsSafeFeed(feed),
            [var organization, var project, "_packaging", var feed, "nuget", "v3", "index.json"] =>
                IsOrganization(organization) && IsSafeSegment(project) && IsSafeFeed(feed),
            _ => false,
        };

        // UriEscaped folds unreserved escapes and normalizes UTF-8. It preserves
        // the spelling of escaped reserved punctuation such as a parenthesis.
        return valid ? source.GetComponents(UriComponents.Path, UriFormat.UriEscaped) : null;
    }

    internal static string? ReadPythonKey(Uri source)
    {
        if (!source.IsAbsoluteUri
            || !source.OriginalString.StartsWith(Prefix, StringComparison.OrdinalIgnoreCase))
        {
            return null;
        }

        // One trailing slash is optional. The install and upload paths remain distinct.
        var path = source.OriginalString.AsSpan(Prefix.Length);
        if (path.EndsWith("/", StringComparison.Ordinal))
        {
            path = path[..^1];
        }

        bool valid = path.ToString().Split('/') switch
        {
            [var organization, "_packaging", var feed, "pypi", "simple" or "upload"] =>
                IsOrganization(organization) && IsSafeFeed(feed),
            [var organization, var project, "_packaging", var feed, "pypi", "simple" or "upload"] =>
                IsOrganization(organization) && IsSafeSegment(project) && IsSafeFeed(feed),
            _ => false,
        };

        return valid
            ? source.GetComponents(UriComponents.Path, UriFormat.UriEscaped).TrimEnd('/')
            : null;
    }

    internal static string? ReadNpmScope(Uri registry)
    {
        if (!registry.IsAbsoluteUri
            || !registry.OriginalString.StartsWith(Prefix, StringComparison.OrdinalIgnoreCase))
        {
            return null;
        }

        string path = registry.OriginalString[Prefix.Length..];
        string[] segments = path.Split('/');
        bool valid = segments switch
        {
            [var organization, "_packaging", var feed, "npm", "registry", ""] =>
                IsOrganization(organization) && IsSafeSegment(feed),
            [var organization, var project, "_packaging", var feed, "npm", "registry", ""] =>
                IsOrganization(organization) && IsSafeSegment(project) && IsSafeSegment(feed),
            _ => false,
        };
        // npm uses the original spelling of escaped path characters for auth lookup.
        if (!valid || !path.Equals(
                registry.GetComponents(UriComponents.Path, UriFormat.UriEscaped),
                StringComparison.Ordinal
            ))
        {
            return null;
        }

        return $"//pkgs.dev.azure.com/{path[..^"registry/".Length]}";
    }

    private static bool IsOrganization(string value) =>
        BridgeConfiguration.IsOrganization(value)
        && char.IsAsciiLetterOrDigit(value[0])
        && char.IsAsciiLetterOrDigit(value[^1]);

    private static bool IsSafeFeed(string segment)
    {
        int separator = segment.IndexOf('@');
        return separator < 0
            ? IsSafeSegment(segment)
            : IsSafeSegment(segment[..separator]) && IsSafeSegment(segment[(separator + 1)..]);
    }

    private static bool IsSafeSegment(string segment)
    {
        string decoded = Uri.UnescapeDataString(segment);
        return !segment.Any(char.IsWhiteSpace)
            && decoded is not ("" or "." or "..")
            && !decoded.StartsWith(' ')
            && !decoded.EndsWith(' ')
            && !decoded.Any(static character =>
                char.IsControl(character)
                || (char.IsWhiteSpace(character) && character != ' ')
                || ":/?#[]@$&'*+,;=\\%".Contains(character));
    }
}
