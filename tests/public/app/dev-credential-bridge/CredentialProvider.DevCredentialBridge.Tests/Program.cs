using System.Globalization;
using System.Text;
using System.Text.Json;

namespace DevCredentialBridge.NuGet.Tests;

internal static class Program
{
    internal const string Account = "alice@example.invalid";
    internal const string Tenant = "11111111-1111-1111-1111-111111111111";
    internal const string Token = "synthetic.windows.apphost.token";
    internal const string ProfileName = "synthetic-nuget-profile.json";
    internal const string ExpectedProfileVariable = "DCB_TEST_EXPECTED_PROFILE";
    private static readonly string[] Scopes = ["499b84ac-1321-427f-aa17-267ca6975798/.default"];

    private static Task<int> Main(string[] args) =>
        args is ["authenticate", ..]
            ? Task.FromResult(EmitSyntheticEntraResult(args))
            : MicrosoftTestingPlatformApplication.RunAsync(args);

    private static int EmitSyntheticEntraResult(string[] args)
    {
        string? profile = Environment.GetEnvironmentVariable(ExpectedProfileVariable);
        if (profile is null || !File.Exists(profile) || !args.SequenceEqual(new string[]
        {
            "authenticate", "--protocol", "1", "--profile", profile, "--account-email", Account,
            "--tenant", Tenant, "--scope", "499b84ac-1321-427f-aa17-267ca6975798/.default",
            "--interaction", "non-interactive-only", "--timeout-seconds", "30",
            "--cancel-on-stdin-close", "--telemetry", "off",
        }))
        {
            return 2;
        }

        byte[] response = Encoding.UTF8.GetBytes(JsonSerializer.Serialize(new
        {
            protocol = 1,
            outcome = "success",
            accessToken = Token,
            tokenType = "Bearer",
            expiresOn = DateTimeOffset.UtcNow.AddMinutes(10).ToString(
                "O",
                CultureInfo.InvariantCulture
            ),
            accountEmail = Account,
            tenantId = Tenant,
            authority = "https://login.microsoftonline.com/" + Tenant,
            scopes = Scopes,
            mechanism = "wam",
            interaction = "silent",
            warnings = Array.Empty<string>(),
        }) + "\n");
        Console.OpenStandardOutput().Write(response);
        return 0;
    }
}
