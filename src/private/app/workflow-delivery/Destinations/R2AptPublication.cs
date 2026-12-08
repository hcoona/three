using WorkflowDelivery.Platform;
using WorkflowDelivery.Release;

namespace WorkflowDelivery.Destinations;

internal sealed class R2AptPublication(
    string dotnet, string publisher, string keyring, Func<string, string?> environment)
{
    internal async Task<ReleaseWriteStep> PublishAsync(ReleaseFile file, string originals,
        CancellationToken token)
    {
        AptSuite suite = R2AptRepository.Suites.Single(s => s.Output == file.Output);
        string account = Required("R2_ACCOUNT_ID");
        string bucket = Required("R2_APT_BUCKET");
        string fingerprint = Required("APT_SIGNING_FINGERPRINT");
        if (account.Length != 32 ||
            !account.All(c => char.IsAsciiHexDigit(c) && !char.IsUpper(c)) ||
            fingerprint.Length is not (40 or 64) || !fingerprint.All(char.IsAsciiHexDigit) ||
            !Path.IsPathFullyQualified(dotnet) || !Path.IsPathFullyQualified(publisher) ||
            !Path.IsPathFullyQualified(keyring))
            throw new InvalidDataException("Invalid R2 APT publisher configuration.");
        string path = OwnedPath.ResolveWithin(originals, file.Path,
            "APT originals directory must be absolute.", "APT original leaves its root.");
        var permitted = new Dictionary<string, string?>(StringComparer.Ordinal)
        {
            ["PATH"] = Required("PATH"),
            ["HOME"] = Required("HOME"),
            ["GNUPGHOME"] = Required("GNUPGHOME"),
            ["AWS_ACCESS_KEY_ID"] = Required("AWS_ACCESS_KEY_ID"),
            ["AWS_SECRET_ACCESS_KEY"] = Required("AWS_SECRET_ACCESS_KEY"),
            ["AWS_SESSION_TOKEN"] = environment("AWS_SESSION_TOKEN"),
            ["APT_SIGNING_PASSPHRASE"] = environment("APT_SIGNING_PASSPHRASE"),
            ["DOTNET_ROOT"] = environment("DOTNET_ROOT"),
            ["TMPDIR"] = environment("RUNNER_TEMP"),
        };
        NativeCommandResult result = await NativeProcess.ExecuteAsync(new(dotnet,
            Path.GetDirectoryName(publisher)!,
            [publisher, "publish", "--endpoint", $"https://{account}.r2.cloudflarestorage.com",
                "--bucket", bucket, "--suite", suite.Codename, "--components", "main",
                "--component", "main", "--architectures", "amd64", "--signing-key", fingerprint,
                "--keyring", keyring, "--timeout-seconds", "900", "--", path],
            960, permitted, InheritEnvironment: false), token);
        // Native output is not needed for the receipt and must not retain runner data.
        result = result with
        {
            Stdout = "",
            Stderr = "",
            Error = result.Error is null ? null : "APT publisher did not complete cleanly.",
        };
        return ReleaseWriteStep.FromR2Apt(new(file.Output, result));
    }

    private string Required(string name) => environment(name) is { Length: > 0 } value ? value :
        throw new InvalidDataException("Missing R2 APT workflow setting: " + name);
}
