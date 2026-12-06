using System.Text;

namespace DevCredentialBridge;

internal sealed record GitCredentialRequest(string Organization, string? Username)
{
    private const int MaxRequestCharacters = 64 * 1024;

    internal bool Matches(EntraBinding binding) =>
        string.Equals(Organization, binding.Organization, StringComparison.OrdinalIgnoreCase)
        && (Username is null
            || StringComparer.OrdinalIgnoreCase.Equals(Username, binding.Identity.AccountEmail));

    internal static async Task<GitCredentialRequest?> ReadAsync(
        TextReader input,
        CancellationToken cancellationToken
    )
    {
        var record = new StringBuilder();
        char[] buffer = new char[1024];
        int count;
        int consecutiveNewlines = 0;
        while ((count = await input.ReadAsync(buffer, cancellationToken)
            .ConfigureAwait(false)) > 0)
        {
            for (int index = 0; index < count; index++)
            {
                char character = buffer[index];
                if (character == '\n')
                {
                    consecutiveNewlines++;
                    if (consecutiveNewlines == 2)
                    {
                        return Parse(record.ToString());
                    }
                }
                else if (character != '\r')
                {
                    consecutiveNewlines = 0;
                }

                if (record.Length == MaxRequestCharacters)
                {
                    return null;
                }

                record.Append(character);
            }
        }

        return Parse(record.ToString());
    }

    private static GitCredentialRequest? Parse(string record)
    {
        var fields = new Dictionary<string, string>(StringComparer.Ordinal);
        bool supportsBearer = false;
        foreach (string rawLine in record.Split('\n'))
        {
            string line = rawLine.EndsWith('\r') ? rawLine[..^1] : rawLine;
            if (line.Length == 0)
            {
                break;
            }

            int delimiter = line.IndexOf('=', StringComparison.Ordinal);
            if (delimiter <= 0 || line.Any(char.IsControl))
            {
                return null;
            }

            string key = line[..delimiter];
            string value = line[(delimiter + 1)..];
            if (key == "capability[]")
            {
                supportsBearer |= value == "authtype";
            }
            else if (key is "protocol" or "host" or "path" or "username"
                && !fields.TryAdd(key, value))
            {
                return null;
            }
        }

        if (!supportsBearer
            || !StringComparer.OrdinalIgnoreCase.Equals(
                fields.GetValueOrDefault("protocol"), "https")
            || !IsAzureReposHost(fields.GetValueOrDefault("host"))
            || fields.GetValueOrDefault("path") is not { } path
            || path.Split('/') is not [var organization, var project, "_git", var repository]
            || !BridgeConfiguration.IsOrganization(organization)
            || !IsPathSegment(project)
            || !IsPathSegment(repository))
        {
            return null;
        }

        string? username = fields.GetValueOrDefault("username");
        if (string.IsNullOrEmpty(username)
            || StringComparer.OrdinalIgnoreCase.Equals(username, organization))
        {
            username = null;
        }

        return new(organization, username);
    }

    private static bool IsAzureReposHost(string? host) =>
        string.Equals(host, "dev.azure.com", StringComparison.OrdinalIgnoreCase)
        || string.Equals(host, "dev.azure.com:443", StringComparison.OrdinalIgnoreCase);

    private static bool IsPathSegment(string segment) =>
        segment is not ("" or "." or "..") && !segment.Contains('\\');
}
