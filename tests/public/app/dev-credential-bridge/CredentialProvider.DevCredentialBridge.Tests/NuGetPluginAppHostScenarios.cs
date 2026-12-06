using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text.Json;
using Microsoft.VisualStudio.TestTools.UnitTesting;
using NuGet.Protocol.Plugins;

namespace DevCredentialBridge.NuGet.Tests;

[TestClass]
[OSCondition(OperatingSystems.Windows)]
public sealed class NuGetPluginAppHostScenarios(TestContext testContext)
{
    private const string Feed =
        "https://pkgs.dev.azure.com/example/project/_packaging/team/nuget/v3/index.json";
    private const string ConfigName = "config.json";

    [TestMethod]
    public Task WindowsAppHostNegotiatesAuthenticationClaim() =>
        RunAppHostAsync(authenticate: false);

    [TestMethod]
    [DataRow(Feed, DisplayName = "Modern project feed uses the explicit operator config")]
    [DataRow(
        "https://example.pkgs.visualstudio.com/project/_packaging/team@Release/nuget/v3/index.json",
        DisplayName = "Legacy project feed view uses the explicit operator config"
    )]
    public async Task WindowsAppHostUsesAnExplicitOperatorConfig(string source)
    {
        RequireX64();
        DirectoryInfo directory = Directory.CreateTempSubdirectory("dcb-nuget-config-");
        try
        {
            string config = Path.Combine(directory.FullName, ConfigName);
            await WriteConfigurationAsync(directory.FullName, directory.FullName, source);
            await RunAppHostAsync(authenticate: true, config, source);
        }
        finally
        {
            directory.Delete(recursive: true);
        }
    }

    [TestMethod]
    public async Task HostedWindowsAppHostUsesDefaultConfigAndEntraProcess()
    {
        if (Environment.GetEnvironmentVariable("GITHUB_ACTIONS") != "true"
            || Environment.GetEnvironmentVariable("RUNNER_ENVIRONMENT") != "github-hosted")
        {
            Assert.Inconclusive(
                "Default-path credential acquisition runs on a fresh GitHub-hosted Windows runner."
            );
        }

        RequireX64();
        string directory = Path.GetDirectoryName(BridgeConfiguration.DefaultPath)!;
        string localAppData = Path.GetDirectoryName(directory)!;
        string staging = Path.Combine(localAppData, $"dcb-nuget-tests-{Guid.NewGuid():N}");
        Directory.CreateDirectory(staging);
        bool installed = false;
        try
        {
            await WriteConfigurationAsync(staging, directory);

            // Move into the default location only when the whole directory is vacant.
            Directory.Move(staging, directory);
            installed = true;
            await RunAppHostAsync(authenticate: true);
        }
        finally
        {
            string owned = installed ? directory : staging;
            File.Delete(Path.Combine(owned, ConfigName));
            File.Delete(Path.Combine(owned, Program.ProfileName));
            Directory.Delete(owned, recursive: false);
        }
    }

    private async Task WriteConfigurationAsync(
        string staging, string finalDirectory, string source = Feed
    )
    {
        await using var stream = new FileStream(
            Path.Combine(staging, ConfigName), FileMode.CreateNew, FileAccess.Write
        );
        await JsonSerializer.SerializeAsync(stream, new
        {
            version = 1,
            entraExecutable = Path.Combine(
                AppContext.BaseDirectory, "CredentialProvider.DevCredentialBridge.Tests.exe"
            ),
            bindings = Array.Empty<object>(),
            nugetBindings = new[]
            {
                new
                {
                    source,
                    accountEmail = Program.Account,
                    tenantId = Program.Tenant,
                    profile = Path.Combine(finalDirectory, Program.ProfileName),
                },
            },
        }, cancellationToken: testContext.CancellationToken);
        using FileStream profile = File.Create(Path.Combine(staging, Program.ProfileName));
    }

    private async Task RunAppHostAsync(
        bool authenticate, string? config = null, string source = Feed
    )
    {
        RequireX64();
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(
            testContext.CancellationToken
        );
        deadline.CancelAfter(TimeSpan.FromSeconds(15));
        var start = new ProcessStartInfo(Path.Combine(
            AppContext.BaseDirectory, "CredentialProvider.DevCredentialBridge.exe"
        ))
        {
            UseShellExecute = false,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
        };
        start.ArgumentList.Add("-Plugin");
        start.Environment.Remove("DEV_CREDENTIAL_BRIDGE_NUGET_ACCOUNT");
        if (config is not null)
        {
            start.Environment["DEV_CREDENTIAL_BRIDGE_CONFIG"] = config;
        }
        else
        {
            start.Environment.Remove("DEV_CREDENTIAL_BRIDGE_CONFIG");
        }

        if (authenticate)
        {
            string configDirectory =
                Path.GetDirectoryName(config ?? BridgeConfiguration.DefaultPath)!;
            start.Environment[Program.ExpectedProfileVariable] = Path.Combine(
                configDirectory, Program.ProfileName
            );
        }
        using Process? process = Process.Start(start);
        Assert.IsNotNull(process);
        try
        {
            Task<string> stderr = process.StandardError.ReadToEndAsync(deadline.Token);
            using var connection = new Connection(
                new MessageDispatcher(new RequestHandlers(), new RequestIdGenerator()),
                new Sender(process.StandardInput),
                new StandardInputReceiver(process.StandardOutput),
                ConnectionOptions.CreateDefault()
            );
            await connection.ConnectAsync(deadline.Token);
            var claims = await connection.SendRequestAndReceiveResponseAsync<
                GetOperationClaimsRequest, GetOperationClaimsResponse
            >(MessageMethod.GetOperationClaims, new(null, (string?)null), deadline.Token);
            Assert.IsNotNull(claims);
            Assert.AreEqual(OperationClaim.Authentication, claims.Claims.Single());

            if (authenticate)
            {
                foreach (bool isRetry in new[] { false, true })
                {
                    var credential = await connection.SendRequestAndReceiveResponseAsync<
                        GetAuthenticationCredentialsRequest, GetAuthenticationCredentialsResponse
                    >(
                        MessageMethod.GetAuthenticationCredentials,
                        new(new Uri(source), isRetry, isNonInteractive: true, canShowDialog: false),
                        deadline.Token
                    );
                    Assert.IsNotNull(credential);
                    Assert.AreEqual(MessageResponseCode.Success, credential.ResponseCode);
                    Assert.AreEqual("EntraToken", credential.Username);
                    Assert.AreEqual(Program.Token, credential.Password);
                    Assert.AreEqual("Basic", credential.AuthenticationTypes!.Single());
                }
            }

            await connection.SendAsync(
                connection.MessageDispatcher.CreateMessage(
                    MessageType.Request,
                    MessageMethod.Close
                ),
                deadline.Token
            );
            await process.WaitForExitAsync(deadline.Token);
            Assert.AreEqual(0, process.ExitCode);
            Assert.AreEqual("", await stderr);
        }
        finally
        {
            if (!process.HasExited)
            {
                process.Kill(entireProcessTree: true);
                await process.WaitForExitAsync(CancellationToken.None);
            }
        }
    }

    private static void RequireX64()
    {
        if (RuntimeInformation.ProcessArchitecture != Architecture.X64)
        {
            Assert.Inconclusive("The NuGet plugin apphost requires a Windows x64 process.");
        }
    }
}
