namespace DevCredentialBridge;

internal static class AzureArtifactsSource
{
    private const string Prefix = "https://pkgs.dev.azure.com/";

    internal static string? ReadKey(Uri source)
    {
        if (!TryReadPath(source, out _, out ReadOnlySpan<string> feedPath))
        {
            return null;
        }

        bool valid = feedPath switch
        {
            ["_packaging", var feed, "nuget", "v3", "index.json"] => IsSafeFeed(feed),
            [var project, "_packaging", var feed, "nuget", "v3", "index.json"] =>
                IsSafeSegment(project) && IsSafeFeed(feed),
            _ => false,
        };

        // Canonicalize DNS casing and unreserved escapes while keeping the
        // two authorities and the spelling of escaped reserved path characters distinct.
        return valid
            ? $"{source.Host}/{source.GetComponents(UriComponents.Path, UriFormat.UriEscaped)}"
            : null;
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
        if (!TryReadPath(registry, out string path, out ReadOnlySpan<string> feedPath))
        {
            return null;
        }

        bool valid = feedPath switch
        {
            ["_packaging", var feed, "npm", "registry", ""] => IsSafeSegment(feed),
            [var project, "_packaging", var feed, "npm", "registry", ""] =>
                IsSafeSegment(project) && IsSafeSegment(feed),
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

        return $"//{registry.Host}/{path[..^"registry/".Length]}";
    }

    private static bool TryReadPath(
        Uri source, out string path, out ReadOnlySpan<string> feedPath
    )
    {
        const string scheme = "https://";
        const string organizationHostSuffix = ".pkgs.visualstudio.com";
        path = "";
        feedPath = default;
        if (!source.IsAbsoluteUri
            || !source.OriginalString.StartsWith(scheme, StringComparison.OrdinalIgnoreCase))
        {
            return false;
        }

        // Check the original authority and path before Uri can normalize them.
        string original = source.OriginalString;
        int pathStart = original.IndexOf('/', scheme.Length);
        if (pathStart < 0)
        {
            return false;
        }

        string authority = original[scheme.Length..pathStart];
        if (!authority.All(char.IsAscii))
        {
            return false;
        }

        path = original[(pathStart + 1)..];
        feedPath = path.Split('/');
        if (authority.Equals("pkgs.dev.azure.com", StringComparison.OrdinalIgnoreCase))
        {
            bool hasOrganization = IsOrganization(feedPath[0]);
            feedPath = feedPath[1..];
            return hasOrganization;
        }

        return authority.EndsWith(organizationHostSuffix, StringComparison.OrdinalIgnoreCase)
            && IsOrganization(authority[..^organizationHostSuffix.Length]);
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
