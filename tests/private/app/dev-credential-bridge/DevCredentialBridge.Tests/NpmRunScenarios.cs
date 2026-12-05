using System.Text;
using System.Text.Json;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace DevCredentialBridge.Tests;

[TestClass]
public sealed class NpmRunScenarios(TestContext testContext)
{
    private const string Source =
        "https://pkgs.dev.azure.com/example/project/_packaging/tools/npm/registry/";
    private const string Scope = "//pkgs.dev.azure.com/example/project/_packaging/tools/npm/";
    private const string SecondAccount = "second@example.test";
    private const string SyntheticToken = "synthetic.test.only";

    [TestMethod]
    [DataRow("http://pkgs.dev.azure.com/example/_packaging/tools/npm/registry/")]
    [DataRow("https://pkgs.dev.azure.com:443/example/_packaging/tools/npm/registry/")]
    [DataRow("https://pkgs.dev.azure.com/example/_packaging/tools/npm/registry/?")]
    [DataRow("https://pkgs.dev.azure.com/example/_packaging/tools/npm/registry/#")]
    [DataRow("https://pkgs.dev.azure.com/example/_packaging/tools/npm/registry")]
    [DataRow("https://pkgs.dev.azure.com/example/_packaging/tools/npm/")]
    [DataRow("https://pkgs.dev.azure.com/example/_packaging/%2e%2e/npm/registry/")]
    [DataRow("https://pkgs.dev.azure.com/example/_packaging/tools%2fother/npm/registry/")]
    [DataRow("https://pkgs.dev.azure.com/example/_packaging/%74ools/npm/registry/",
        DisplayName = "ParseRejectsEscapedUnreservedRegistryPath")]
    public void ParseRejectsAlternateAuthorityAndPaths(string registry) =>
        Assert.ThrowsExactly<InvalidDataException>(() => Configuration(registry));

    [TestMethod]
    public void ParsePreservesEscapedSpaceInProjectPath()
    {
        BridgeConfiguration configuration = Configuration(
            "https://pkgs.dev.azure.com/example/team%20project/_packaging/tools/npm/registry/"
        );
        Assert.AreEqual(
            "//pkgs.dev.azure.com/example/team%20project/_packaging/tools/npm/",
            configuration.SelectNpmBinding("first")?.RegistryScope
        );
    }

    [TestMethod]
    public void ParseDistinguishesNamedAccountsAndSupportsBothRegistryShapes()
    {
        BridgeConfiguration project = Configuration();
        BridgeConfiguration organization = Configuration(
            "https://pkgs.dev.azure.com/example/_packaging/tools/npm/registry/"
        );
        Assert.AreEqual(Scope, project.SelectNpmBinding("first")?.RegistryScope);
        Assert.AreEqual(
            "//pkgs.dev.azure.com/example/_packaging/tools/npm/",
            organization.SelectNpmBinding("second")?.RegistryScope
        );
        Assert.AreEqual(
            "first@example.test",
            project.SelectNpmBinding("first")?.Identity.AccountEmail
        );
        Assert.AreEqual(SecondAccount, project.SelectNpmBinding("second")?.Identity.AccountEmail);
        Assert.AreEqual(
            "nuget@example.test",
            project.SelectNuGetBinding(new(NuGetSource), null)?.AccountEmail
        );
        string pythonSourceKey = AzureArtifactsSource.ReadPythonKey(new(PythonSource))
            ?? throw new AssertFailedException("Expected a valid Python source.");
        Assert.AreEqual(
            "python@example.test",
            project.SelectPythonBinding(pythonSourceKey, null)?.AccountEmail
        );
        Assert.IsNull(project.SelectNpmBinding("Second"));
        Assert.ThrowsExactly<InvalidDataException>(() => Configuration(secondName: "first"));
    }

    [TestMethod]
    public void ParseRespectsTheSeparatorAndInteractionFlag()
    {
        var plain = NpmRunRequest.Parse(
            ["run", "--binding", "first", "--", @"C:\child.exe", "--interactive"]
        );
        var interactive = NpmRunRequest.Parse(
            ["run", "--binding", "first", "--interactive", "--", @"C:\child.exe"]
        );
        Assert.IsNotNull(plain);
        Assert.IsFalse(plain.AllowInteraction);
        Assert.HasCount(1, plain.Arguments);
        Assert.AreEqual("--interactive", plain.Arguments[0]);
        Assert.IsNotNull(interactive);
        Assert.IsTrue(interactive.AllowInteraction);
        Assert.IsNull(NpmRunRequest.Parse(["run", "--binding", "first", @"C:\child.exe"]));
        Assert.IsNull(NpmRunRequest.Parse(["run", "--binding", "first", "--"]));
        Assert.IsNull(
            NpmRunRequest.Parse(["run", "--binding", "first second", "--", @"C:\child.exe"])
        );
    }

    [TestMethod]
    public async Task RunAsyncRelativeCommandFailsBeforeConfigurationOrProvider()
    {
        var command = new NpmRunCommand(
            () => throw new AssertFailedException("Unexpected configuration read."),
            (_, _, _, _) => throw new AssertFailedException("Unexpected acquisition.")
        );
        using var errors = new StringWriter();
        int result = await command.RunAsync(
            new("first", false, "child.exe", []), errors, testContext.CancellationToken
        );
        Assert.AreEqual(2, result);
        StringAssert.Contains(errors.ToString(), "fully qualified");
    }

    [TestMethod]
    [OSCondition(OperatingSystems.Windows)]
    [DataRow(false)]
    [DataRow(true)]
    public async Task RunAsyncChildGetsOnlyTemplateAndItsEnvironmentAndExitCodeSurvives(
        bool allowInteraction
    )
    {
        DirectoryInfo scratch = Directory.CreateTempSubdirectory();
        string receipt = Path.Combine(scratch.FullName, "receipt.json");
        string argument = "space & quote \" | literal";
        var command = new NpmRunCommand(
            () => Configuration(),
            (executable, identity, interaction, _) =>
            {
                Assert.AreEqual(@"C:\Entra\azureauth-unofficial.exe", executable);
                Assert.AreEqual(SecondAccount, identity.AccountEmail);
                Assert.AreEqual(
                    Guid.Parse("33333333-4444-5555-6666-777777777777"),
                    identity.TenantId
                );
                Assert.AreEqual(@"C:\Profiles\second.json", identity.ProfilePath);
                Assert.AreEqual(allowInteraction, interaction);
                return Task.FromResult(new EntraResult("success", SyntheticToken));
            }
        );

        try
        {
            string? before = Environment.GetEnvironmentVariable(NpmRunCommand.TokenVariable);
            using var errors = new StringWriter();
            int exit = await command.RunAsync(
                new(
                    "second",
                    allowInteraction,
                    TestAppHost,
                    ["npm-wrapper-child", receipt, argument]
                ),
                errors,
                testContext.CancellationToken
            );
            Assert.AreEqual(47, exit, errors.ToString());
            var observed = JsonSerializer.Deserialize<Receipt>(File.ReadAllText(receipt));
            Assert.IsNotNull(observed);
            Assert.AreEqual(argument, observed.Argument);
            Assert.AreEqual(
                before,
                Environment.GetEnvironmentVariable(NpmRunCommand.TokenVariable)
            );
            Assert.IsTrue(observed.TokenMatches);
            Assert.AreEqual(3, observed.ArgumentCount);
            const string tokenReference = ":_authToken=${DEV_CREDENTIAL_BRIDGE_NPM_TOKEN}\n";
            Assert.AreEqual(
                Scope + tokenReference + Scope + "registry/" + tokenReference,
                observed.Template
            );
            Assert.AreEqual(observed.UserConfig, observed.PnpmConfig);
            Assert.IsFalse(Directory.Exists(Path.GetDirectoryName(observed.UserConfig)));
        }
        finally
        {
            scratch.Delete(recursive: true);
        }
    }

    [TestMethod]
    [OSCondition(OperatingSystems.Windows)]
    public async Task RunAsyncMalformedExeStopsBeforeAcquisition()
    {
        DirectoryInfo scratch = Directory.CreateTempSubdirectory();
        try
        {
            string executable = Path.Combine(scratch.FullName, "script.exe");
            File.WriteAllText(executable, "This is not an executable image.");
            var command = new NpmRunCommand(
                () => throw new AssertFailedException("Unexpected configuration read."),
                (_, _, _, _) => throw new AssertFailedException("Unexpected acquisition.")
            );
            using var errors = new StringWriter();
            Assert.AreEqual(
                2,
                await command.RunAsync(
                    new("first", false, executable, []),
                    errors,
                    testContext.CancellationToken
                )
            );
            StringAssert.Contains(errors.ToString(), "fully qualified");
        }
        finally
        {
            scratch.Delete(recursive: true);
        }
    }

    [TestMethod]
    [OSCondition(OperatingSystems.Windows)]
    public async Task RunAsyncUnknownBindingStopsBeforeAcquisition()
    {
        var command = new NpmRunCommand(
            () => Configuration(),
            (_, _, _, _) => throw new AssertFailedException("Unexpected acquisition.")
        );
        using var errors = new StringWriter();
        Assert.AreEqual(
            2,
            await command.RunAsync(
                new("absent", false, TestAppHost, []),
                errors,
                testContext.CancellationToken
            )
        );
        StringAssert.Contains(errors.ToString(), "No npm binding");
    }

    [TestMethod]
    [OSCondition(OperatingSystems.Windows)]
    public async Task RunAsyncLoneSurrogateInRegistryRefusesBeforeAcquisition()
    {
        const string json = """
            {
                "version": 1,
                "entraExecutable": "C:/entra.exe",
                "bindings": [],
                "npmBindings": [{
                    "name": "first",
                    "registry":
                        "https://pkgs.dev.azure.com/example/_packaging/\uD800/npm/registry/",
                    "accountEmail": "first@example.test",
                    "tenantId": "11111111-2222-3333-4444-555555555555",
                    "profile": "C:/profile.json"
                }]
            }
            """;
        var command = new NpmRunCommand(
            () => BridgeConfiguration.Parse(Encoding.UTF8.GetBytes(json)),
            (_, _, _, _) => throw new AssertFailedException("Unexpected acquisition.")
        );
        using var errors = new StringWriter();
        int exit = await command.RunAsync(
            new("first", false, TestAppHost, []), errors, testContext.CancellationToken
        );
        Assert.AreEqual(2, exit);
        Assert.AreEqual(
            "Dev Credential Bridge: Could not prepare or run the configured command."
                + Environment.NewLine,
            errors.ToString()
        );
    }

    [TestMethod]
    [OSCondition(OperatingSystems.Windows)]
    public async Task RunAsyncProviderDeclineDoesNotRunChild()
    {
        DirectoryInfo scratch = Directory.CreateTempSubdirectory();
        string receipt = Path.Combine(scratch.FullName, "receipt.json");
        try
        {
            var command = new NpmRunCommand(
                () => Configuration(),
                (_, _, _, _) => Task.FromResult(new EntraResult("interaction_required"))
            );
            using var errors = new StringWriter();
            Assert.AreEqual(2, await command.RunAsync(
                new("first", false, TestAppHost, ["npm-wrapper-child", receipt, "decline"]),
                errors,
                testContext.CancellationToken
            ));
            Assert.IsFalse(File.Exists(receipt));
            StringAssert.Contains(errors.ToString(), "Credential acquisition failed.");
        }
        finally
        {
            scratch.Delete(recursive: true);
        }
    }

    [TestMethod]
    [OSCondition(OperatingSystems.Windows)]
    public async Task RunAsyncCancellationAfterLaunchRemovesTemporaryTemplate()
    {
        DirectoryInfo scratch = Directory.CreateTempSubdirectory();
        string receipt = Path.Combine(scratch.FullName, "receipt.json");
        string ready = receipt + ".ready";
        using var cancellation = CancellationTokenSource.CreateLinkedTokenSource(
            testContext.CancellationToken
        );
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(20));
        var command = new NpmRunCommand(
            () => Configuration(),
            (_, _, _, _) => Task.FromResult(new EntraResult("success", SyntheticToken))
        );
        using var errors = new StringWriter();
        Task<int> running = command.RunAsync(
            new("first", false, TestAppHost, ["npm-wrapper-child", receipt, "wait"]),
            errors,
            cancellation.Token
        );
        try
        {
            while (!File.Exists(ready) && !running.IsCompleted)
            {
                await Task.Delay(50, deadline.Token);
            }

            Assert.IsTrue(File.Exists(ready), errors.ToString());
            var observed = JsonSerializer.Deserialize<Receipt>(File.ReadAllText(receipt));
            Assert.IsNotNull(observed);
            Assert.IsTrue(File.Exists(observed.UserConfig));
            cancellation.Cancel();
            Assert.AreEqual(130, await running.WaitAsync(deadline.Token));
            Assert.IsFalse(Directory.Exists(Path.GetDirectoryName(observed.UserConfig)));
        }
        finally
        {
            await cancellation.CancelAsync();
            await running.WaitAsync(TimeSpan.FromSeconds(5));
            scratch.Delete(recursive: true);
        }
    }

    internal static async Task<int> RunChildAsync(string[] args)
    {
        string userConfig = Environment.GetEnvironmentVariable("NPM_CONFIG_USERCONFIG")!;
        string pnpmConfig = Environment.GetEnvironmentVariable("PNPM_CONFIG_NPMRC_AUTH_FILE")!;
        string token = Environment.GetEnvironmentVariable(NpmRunCommand.TokenVariable)!;
        File.WriteAllText(
            args[1],
            JsonSerializer.Serialize(
                new Receipt(
                    args[2],
                    args.Length,
                    userConfig,
                    pnpmConfig,
                    token == SyntheticToken,
                    File.ReadAllText(userConfig)
                )
            )
        );
        if (args[2] == "wait")
        {
            File.WriteAllText(args[1] + ".ready", "");
            await Task.Delay(TimeSpan.FromSeconds(30));
        }

        return 47;
    }

    private static string TestAppHost =>
        Path.Combine(AppContext.BaseDirectory, "DevCredentialBridge.Tests.exe");

    private static BridgeConfiguration Configuration(
        string registry = Source,
        string secondName = "second"
    ) =>
        BridgeConfiguration.Parse(Encoding.UTF8.GetBytes(JsonSerializer.Serialize(new
        {
            version = 1,
            entraExecutable = @"C:\Entra\azureauth-unofficial.exe",
            bindings = Array.Empty<object>(),
            nugetBindings = new[] { FeedBinding(NuGetSource, "nuget@example.test") },
            pythonBindings = new[] { FeedBinding(PythonSource, "python@example.test") },
            npmBindings = new[]
            {
                new
                {
                    name = "first",
                    registry,
                    accountEmail = "first@example.test",
                    tenantId = "11111111-2222-3333-4444-555555555555",
                    profile = @"C:\Profiles\first.json",
                },
                new
                {
                    name = secondName,
                    registry,
                    accountEmail = SecondAccount,
                    tenantId = "33333333-4444-5555-6666-777777777777",
                    profile = @"C:\Profiles\second.json",
                },
            },
        })));

    private const string NuGetSource =
        "https://pkgs.dev.azure.com/example/_packaging/tools/nuget/v3/index.json";
    private const string PythonSource =
        "https://pkgs.dev.azure.com/example/_packaging/tools/pypi/simple/";

    private static object FeedBinding(string source, string accountEmail) => new
    {
        source,
        accountEmail,
        tenantId = "33333333-4444-5555-6666-777777777777",
        profile = @"C:\Profiles\second.json",
    };

    private sealed record Receipt(
        string Argument,
        int ArgumentCount,
        string UserConfig,
        string PnpmConfig,
        bool TokenMatches,
        string Template
    );
}
