using System.Globalization;
using System.Text.RegularExpressions;

namespace AptRepositoryPublisher;

internal sealed partial record RepositoryOptions(
    Uri Endpoint, string Bucket, string Suite, string[] Components, string Component,
    string[] Architectures, string SigningKey, string Keyring, TimeSpan Timeout, string[] Files)
{
    internal const string Usage = """
        Publish one or more DEBs, in order, to a signed By-Hash APT repository.
        AptRepositoryPublisher publish --endpoint URL --bucket NAME --suite NAME
          --components main,contrib --component main --architectures amd64,arm64
          --signing-key FINGERPRINT --keyring PUBLIC.gpg [--timeout-seconds SECONDS]
          -- FILE.deb [FILE.deb ...]
        """;

    internal static RepositoryOptions Parse(string[] args)
    {
        int separator = Array.IndexOf(args, "--");
        if (args.Length == 0 || args[0] != "publish" || separator < 1 ||
            separator % 2 == 0 || separator == args.Length - 1)
        {
            throw new ArgumentException(Usage);
        }

        var values = new Dictionary<string, string>(StringComparer.Ordinal);
        for (int i = 1; i < separator; i += 2)
        {
            if (!values.TryAdd(args[i], args[i + 1]) || string.IsNullOrWhiteSpace(args[i + 1]))
            {
                throw new ArgumentException($"Duplicate or empty option {args[i]}.");
            }
        }

        string Take(string flag) => values.Remove(flag, out string? value)
            ? value : throw new ArgumentException($"Missing option {flag}.");

        string endpoint = Take("--endpoint");
        if (!Uri.TryCreate(endpoint, UriKind.Absolute, out Uri? uri) ||
            !(uri.Scheme == Uri.UriSchemeHttps && R2Host().IsMatch(uri.IdnHost) && uri.IsDefaultPort
              || uri.IsLoopback && (uri.Scheme == Uri.UriSchemeHttp
                                    || uri.Scheme == Uri.UriSchemeHttps)) ||
            uri.UserInfo.Length != 0 || uri.AbsolutePath != "/" ||
            uri.Query.Length != 0 || uri.Fragment.Length != 0)
        {
            throw new ArgumentException("Use an HTTPS R2 endpoint or an HTTP(S) loopback fixture.");
        }

        string bucket = Take("--bucket");
        if (!BucketName().IsMatch(bucket))
        {
            throw new ArgumentException("Invalid R2 bucket name.");
        }

        string suite = CheckName(Take("--suite"));
        string[] components = ParseNames(Take("--components"));
        string component = CheckName(Take("--component"));
        string[] architectures = ParseNames(Take("--architectures"));
        if (!components.Contains(component, StringComparer.Ordinal) ||
            architectures.Any(a => !ArchitectureName().IsMatch(a)
                || a is "all" or "any" or "source"))
        {
            throw new ArgumentException("Select an advertised component and binary architectures.");
        }

        string key = Take("--signing-key");
        if (key.Length is not (40 or 64) || !key.All(char.IsAsciiHexDigit))
        {
            throw new ArgumentException("Use the full hexadecimal fingerprint of the signing key.");
        }

        const int maxSeconds = (int)((uint.MaxValue - 1) / 1000); // CancellationTokenSource timer.
        int seconds = 3600;
        if (values.Remove("--timeout-seconds", out string? timeout) &&
            (!int.TryParse(timeout, NumberStyles.None, CultureInfo.InvariantCulture, out seconds)
             || seconds <= 0 || seconds > maxSeconds))
        {
            throw new ArgumentException($"Use a timeout from 1 to {maxSeconds} seconds.");
        }

        var options = new RepositoryOptions(uri, bucket, suite, components, component,
            architectures, key, Path.GetFullPath(Take("--keyring")), TimeSpan.FromSeconds(seconds),
            args[(separator + 1)..]);
        if (values.Count != 0)
        {
            throw new ArgumentException($"Unknown option {values.Keys.First()}.");
        }

        return options;
    }

    private static string[] ParseNames(string value)
    {
        string[] names = [.. value.Split(',').Select(CheckName).Order(StringComparer.Ordinal)];
        if (names.Length != names.Distinct(StringComparer.Ordinal).Count())
        {
            throw new ArgumentException("Repeated name in repository layout.");
        }

        return names;
    }

    private static string CheckName(string value) => PathSegment().IsMatch(value)
        ? value : throw new ArgumentException($"Invalid repository name '{value}'.");

    [GeneratedRegex(@"\A[0-9a-f]{32}(?:\.(?:eu|fedramp))?\.r2\.cloudflarestorage\.com\z")]
    private static partial Regex R2Host();

    [GeneratedRegex(@"\A[a-z0-9][a-z0-9-]{1,61}[a-z0-9]\z")]
    private static partial Regex BucketName();

    [GeneratedRegex(@"\A[a-z0-9][a-z0-9.+-]*\z")]
    private static partial Regex PathSegment();

    [GeneratedRegex(@"\A[a-z0-9][a-z0-9-]*\z")]
    internal static partial Regex ArchitectureName();
}
