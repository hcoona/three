using System.Globalization;
using System.Text;
using System.Text.Json;
using DevCredentialBridge;
using Microsoft.VisualStudio.TestTools.UnitTesting;

[assembly: Parallelize(Scope = ExecutionScope.MethodLevel)]

namespace DevCredentialBridge.Tests;

[TestClass]
public sealed class GitCredentialScenarios
{
    private const string Executable = @"C:\Entra CLI\azureauth-unofficial.exe";
    private const string AliceEmail = "alice@example.test";
    private const string BobEmail = "bob@example.test";
    private const string SyntheticToken = "synthetic-A+B/_~.token==";
    private static readonly DateTimeOffset Now = new(2026, 12, 5, 1, 0, 0, TimeSpan.Zero);
    private static readonly Guid AliceTenant = new("11111111-2222-3333-4444-555555555555");
    private static readonly Guid BobTenant = new("66666666-7777-8888-9999-aaaaaaaaaaaa");
    private static readonly string[] ReportedScopes =
        ["499b84ac-1321-427f-aa17-267ca6975798/user_impersonation"];
    private static readonly string[] PersistenceWarnings = ["persistence_unconfirmed"];
    private static readonly BridgeConfiguration Configuration = BridgeConfiguration.Parse("""
        {
          "version": 1,
          "entraExecutable": "C:\\Entra CLI\\azureauth-unofficial.exe",
          "bindings": [
            {
              "organization": "shared",
              "accountEmail": "alice@example.test",
              "tenantId": "11111111-2222-3333-4444-555555555555",
              "profile": "C:\\Profiles\\Alice work.json"
            },
            {
              "organization": "shared",
              "accountEmail": "bob@example.test",
              "tenantId": "66666666-7777-8888-9999-aaaaaaaaaaaa",
              "profile": "C:\\Profiles\\Bob work.json"
            },
            {
              "organization": "solo",
              "accountEmail": "alice@example.test",
              "tenantId": "11111111-2222-3333-4444-555555555555",
              "profile": "C:\\Profiles\\Alice work.json"
            }
          ]
        }
        """u8.ToArray());

    [TestMethod]
    public async Task SelectedAccountProducesOneEphemeralBearerRecord()
    {
        string input = GitRequest(username: BobEmail);
        var result = await RunAsync("get", input, (executable, binding, _) =>
        {
            Assert.AreEqual(Executable, executable);
            Assert.AreEqual(BobEmail, binding.AccountEmail);
            Assert.AreEqual(BobTenant, binding.TenantId);
            CollectionAssert.AreEqual(
                new[]
                {
                    "authenticate", "--protocol", "1", "--profile", @"C:\Profiles\Bob work.json",
                    "--account-email", BobEmail, "--tenant", BobTenant.ToString("D"),
                    "--scope", "499b84ac-1321-427f-aa17-267ca6975798/.default",
                    "--interaction", "non-interactive-only", "--timeout-seconds", "30",
                    "--cancel-on-stdin-close", "--telemetry", "off",
                },
                EntraProcess.CreateStartInfo(
                    executable,
                    binding,
                    allowInteraction: false
                ).ArgumentList.ToArray()
            );
            return Task.FromResult(
                EntraProtocol.ReadResult(
                    0,
                    Success(binding),
                    binding,
                    allowInteraction: false,
                    Now
                )
            );
        });

        Assert.AreEqual(0, result.Exit);
        Assert.AreEqual(
            $"capability[]=authtype\nauthtype=Bearer\ncredential={SyntheticToken}\nephemeral=1\n\n",
            result.StandardOutput
        );
        Assert.AreEqual("", result.StandardError);
    }

    [TestMethod]
    public async Task OrganizationCloneUsernameUsesTheOnlyConfiguredAccount()
    {
        string input = GitRequest(path: "solo/My Project/_git/repo", username: "solo");
        var result = await RunAsync("get", input, (_, binding, _) =>
        {
            Assert.AreEqual(AliceEmail, binding.AccountEmail);
            Assert.AreEqual(AliceTenant, binding.TenantId);
            return Task.FromResult(
                EntraProtocol.ReadResult(
                    0,
                    Success(binding),
                    binding,
                    allowInteraction: false,
                    Now
                )
            );
        });

        Assert.Contains($"credential={SyntheticToken}\n", result.StandardOutput);
    }

    [TestMethod]
    [DataRow("no-capability")]
    [DataRow("non-https")]
    [DataRow("wrong-host")]
    [DataRow("unbound-organization")]
    [DataRow("missing-project")]
    [DataRow("duplicate-host")]
    [DataRow("ambiguous-account")]
    [DataRow("unlisted-account")]
    public async Task IneligibleGitRequestDoesNotLaunchProvider(string variation)
    {
        string input = variation switch
        {
            "no-capability" => GitRequest(username: AliceEmail, capability: false),
            "non-https" => GitRequest(username: AliceEmail, protocol: "http"),
            "wrong-host" => GitRequest(username: AliceEmail, host: "other.example.test"),
            "unbound-organization" =>
                GitRequest(username: AliceEmail, path: "unbound/project/_git/repository"),
            "missing-project" => GitRequest(username: AliceEmail, path: "shared/_git/repository"),
            "duplicate-host" => "host=other.example.test\n" + GitRequest(username: AliceEmail),
            "unlisted-account" => GitRequest(username: "other@example.test"),
            _ => GitRequest(),
        };

        var result = await RunAsync("get", input, UnexpectedProviderCall);
        Assert.AreEqual(0, result.Exit);
        Assert.AreEqual("", result.StandardOutput);
        if (variation == "ambiguous-account")
        {
            Assert.Contains("explicit Git username", result.StandardError);
        }
    }

    [TestMethod]
    [DataRow("wrong-exit")]
    [DataRow("partial-output")]
    [DataRow("duplicate-result")]
    [DataRow("wrong-account")]
    [DataRow("wrong-tenant")]
    [DataRow("expired")]
    [DataRow("missing-expiry-offset")]
    [DataRow("interactive")]
    [DataRow("wrong-token-type")]
    [DataRow("line-break")]
    [DataRow("nul")]
    [DataRow("padding-in-middle")]
    public async Task UnsafeProviderResponseNeverProducesGitCredential(string variation)
    {
        var result = await RunAsync("get", GitRequest(username: AliceEmail), (_, binding, _) =>
        {
            byte[] payload = variation switch
            {
                "wrong-account" => Success(binding, account: BobEmail),
                "wrong-tenant" => Success(binding, tenant: BobTenant),
                "expired" =>
                    Success(binding, expires: Now.ToString("O", CultureInfo.InvariantCulture)),
                "missing-expiry-offset" => Success(binding, expires: "2026-12-05T01:15:00"),
                "interactive" => Success(binding, interaction: "interactive"),
                "wrong-token-type" => Success(binding, tokenType: "Basic"),
                "line-break" => Success(binding, token: "synthetic\nusername=extra"),
                "nul" => Success(binding, token: "synthetic\0token"),
                "padding-in-middle" => Success(binding, token: "synthetic=token"),
                "partial-output" => Success(binding)[..^1],
                "duplicate-result" => Encoding.UTF8.GetBytes("{\"protocol\":1,\"protocol\":1,")
                    .Concat(Success(binding)[1..]).ToArray(),
                _ => Success(binding),
            };
            return Task.FromResult(EntraProtocol.ReadResult(
                variation == "wrong-exit" ? 2 : 0, payload, binding, allowInteraction: false, Now
            ));
        });

        Assert.AreEqual(0, result.Exit);
        Assert.AreEqual("", result.StandardOutput);
        Assert.DoesNotContain(SyntheticToken, result.StandardError);
        Assert.DoesNotContain(AliceEmail, result.StandardError);
    }

    [TestMethod]
    public async Task TypedInteractionRequiredIsReportedWithoutRetry()
    {
        int calls = 0;
        var result = await RunAsync("get", GitRequest(username: AliceEmail), (_, binding, _) =>
        {
            calls++;
            const string reply =
                """{"protocol":1,"outcome":"interaction_required","reason":"synthetic_marker"}""";
            return Task.FromResult(EntraProtocol.ReadResult(
                1, Encoding.UTF8.GetBytes(reply + "\n"), binding, allowInteraction: false, Now
            ));
        });

        Assert.AreEqual(1, calls);
        Assert.AreEqual("", result.StandardOutput);
        Assert.Contains("interaction_required", result.StandardError);
        Assert.DoesNotContain("synthetic_marker", result.StandardError);
    }

    [TestMethod]
    public async Task CancellationBeforeDeliveryDiscardsSuccess()
    {
        using var cancellation = new CancellationTokenSource();
        var result = await RunAsync("get", GitRequest(username: AliceEmail), (_, binding, token) =>
        {
            Assert.AreEqual(cancellation.Token, token);
            cancellation.Cancel();
            return Task.FromResult(
                EntraProtocol.ReadResult(
                    0,
                    Success(binding),
                    binding,
                    allowInteraction: false,
                    Now
                )
            );
        }, cancellationToken: cancellation.Token);

        Assert.AreEqual(0, result.Exit);
        Assert.AreEqual("", result.StandardOutput);
        Assert.AreEqual("", result.StandardError);
    }

    [TestMethod]
    [DataRow("store", "")]
    [DataRow("erase", "")]
    [DataRow("capability", "version 0\ncapability authtype\n")]
    public async Task NonAcquisitionCommandsSkipConfiguration(string operation, string expected)
    {
        string input = GitRequest(username: AliceEmail);
        var result = await RunAsync(operation, input, UnexpectedProviderCall,
            load: () => throw new AssertFailedException("Configuration must not be loaded."));

        Assert.AreEqual(0, result.Exit);
        Assert.AreEqual(expected, result.StandardOutput);
        Assert.AreEqual("", result.StandardError);
    }

    [TestMethod]
    public async Task MalformedConfigurationHasOnlyASanitizedDiagnostic()
    {
        byte[] invalid = """{"unknown":"synthetic-private-marker"}"""u8.ToArray();
        var result = await RunAsync(
            "get", GitRequest(username: AliceEmail), UnexpectedProviderCall,
            load: () => BridgeConfiguration.Parse(invalid)
        );

        Assert.AreEqual(2, result.Exit);
        Assert.AreEqual("", result.StandardOutput);
        Assert.Contains("local configuration", result.StandardError);
        Assert.DoesNotContain("synthetic-private-marker", result.StandardError);
    }

    private static Task<EntraResult> UnexpectedProviderCall(
        string executable,
        EntraIdentity binding,
        CancellationToken token
    ) =>
        throw new AssertFailedException("The provider must not be launched.");

    private static async Task<(int Exit, string StandardOutput, string StandardError)> RunAsync(
        string operation,
        string input,
        Func<string, EntraIdentity, CancellationToken, Task<EntraResult>> acquire,
        Func<BridgeConfiguration>? load = null,
        CancellationToken cancellationToken = default
    )
    {
        using var reader = new StringReader(input);
        using var stdout = new StringWriter(CultureInfo.InvariantCulture);
        using var stderr = new StringWriter(CultureInfo.InvariantCulture);
        var command = new GitCredentialCommand(load ?? (() => Configuration), acquire);
        int exit = await command.RunAsync(operation, reader, stdout, stderr, cancellationToken);
        return (exit, stdout.ToString(), stderr.ToString());
    }

    private static string GitRequest(
        string? username = null,
        bool capability = true,
        string protocol = "https",
        string host = "dev.azure.com",
        string path = "shared/project/_git/repository"
    ) =>
        (capability ? "capability[]=authtype\r\n" : "")
        + $"protocol={protocol}\r\nhost={host}\r\npath={path}\r\n"
        + (username is not null ? $"username={username}\r\n" : "")
        + "\r\n";

    private static byte[] Success(
        EntraIdentity binding,
        string? account = null,
        Guid? tenant = null,
        string? expires = null,
        string interaction = "silent",
        string token = SyntheticToken,
        string tokenType = "Bearer"
    )
    {
        return Encoding.UTF8.GetBytes(JsonSerializer.Serialize(new
        {
            protocol = 1,
            outcome = "success",
            accessToken = token,
            tokenType,
            expiresOn = expires ?? Now.AddMinutes(15).ToString("O", CultureInfo.InvariantCulture),
            accountEmail = account ?? binding.AccountEmail,
            tenantId = tenant ?? binding.TenantId,
            authority = $"https://login.microsoftonline.com/{tenant ?? binding.TenantId:D}",
            scopes = ReportedScopes,
            mechanism = "wam",
            interaction,
            warnings = PersistenceWarnings,
        }) + "\n");
    }
}
