using System.Collections;
using System.Diagnostics;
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
    private const string OrganizationHostSource =
        "HTTPS://EXAMPLE.PKGS.VISUALSTUDIO.COM/Team%20Project/_packaging/tools/npm/registry/";
    private const string OrganizationHostScope =
        "//example.pkgs.visualstudio.com/Team%20Project/_packaging/tools/npm/";
    private const string SecondAccount = "second@example.test";
    private const string SyntheticToken = "synthetic.test.only";
    private static readonly Dictionary<string, string> CallerSettings = new()
    {
        ["NPM_CONFIG_USERCONFIG"] = @"C:\Caller\.npmrc",
        ["PNPM_CONFIG_NPMRC_AUTH_FILE"] = @"C:\Caller\auth.ini",
        ["npm_config_registry"] = "https://registry.example.test/",
        ["npm_config_proxy"] = "http://proxy.example.test:8080",
        ["pnpm_config_cafile"] = @"C:\Caller\ca.pem",
        ["npm_config_//pkgs.dev.azure.com/example/_packaging/sibling/npm/:_authToken"] =
            "synthetic-sibling",
    };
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
    [DataRow("https://example.pkgs.visualstudio.com/_packaging/%74ools/npm/registry/",
        DisplayName = "ParseRejectsEscapedUnreservedRegistryPathOnOrganizationHost")]
    [DataRow("https://pkgs.visualstudio.com/_packaging/tools/npm/registry/")]
    [DataRow("https://-example.pkgs.visualstudio.com/_packaging/tools/npm/registry/")]
    [DataRow("https://example.extra.pkgs.visualstudio.com/_packaging/tools/npm/registry/")]
    [DataRow("https://example.pkgs.visualstudio.com.evil.test/_packaging/tools/npm/registry/")]
    [DataRow("https://example.pkgs.visualstudio.com./_packaging/tools/npm/registry/")]
    [DataRow("https://example.pkgs.visualstudio.com:443/_packaging/tools/npm/registry/")]
    [DataRow("https://operator@example.pkgs.visualstudio.com/_packaging/tools/npm/registry/")]
    [DataRow("https://example.p\u212Ags.visualstudio.com/_packaging/tools/npm/registry/",
        DisplayName = "ParseRejectsNonAsciiOrganizationHost")]
    public void ParseRejectsAlternateAuthorityAndPaths(string registry) =>
        Assert.ThrowsExactly<InvalidDataException>(() => Configuration(registry));

    [TestMethod]
    [DataRow("https://pkgs.dev.azure.com/example/team%20project/_packaging/tools/npm/registry/",
        "//pkgs.dev.azure.com/example/team%20project/_packaging/tools/npm/",
        DisplayName = "ParsePreservesEscapedSpaceInSharedHostProjectPath")]
    [DataRow(OrganizationHostSource, OrganizationHostScope,
        DisplayName = "ParsePreservesEscapedSpaceInOrganizationHostProjectPath")]
    public void ParsePreservesEscapedSpaceInProjectPath(string registry, string expectedScope)
    {
        BridgeConfiguration configuration = Configuration(registry);
        Assert.AreEqual(expectedScope, configuration.SelectNpmBinding("first")?.RegistryScope);
    }

    [TestMethod]
    public void ParseDistinguishesTheTwoRegistryAuthorities()
    {
        BridgeConfiguration shared = Configuration(
            "https://pkgs.dev.azure.com/example/_packaging/tools/npm/registry/"
        );
        BridgeConfiguration organization = Configuration(
            "https://example.pkgs.visualstudio.com/_packaging/tools/npm/registry/"
        );
        Assert.AreEqual(
            "//pkgs.dev.azure.com/example/_packaging/tools/npm/",
            shared.SelectNpmBinding("first")?.RegistryScope
        );
        Assert.AreEqual(
            "//example.pkgs.visualstudio.com/_packaging/tools/npm/",
            organization.SelectNpmBinding("first")?.RegistryScope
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
    [OSCondition(OperatingSystems.Windows | OperatingSystems.Linux)]
    [DataRow(false, Source, Scope, DisplayName = "RunAsyncSuppliesSharedHostCredentialsSilently")]
    [DataRow(
        true, Source, Scope, DisplayName = "RunAsyncSuppliesSharedHostCredentialsInteractively"
    )]
    [DataRow(false, OrganizationHostSource, OrganizationHostScope,
        DisplayName = "RunAsyncSuppliesOrganizationHostCredentialsSilently")]
    [DoNotParallelize]
    public async Task RunAsyncSuppliesScopedCredentialsAndPreservesSettingsAndExitCode(
        bool allowInteraction, string registry, string expectedScope
    )
    {
        DirectoryInfo scratch = Directory.CreateTempSubdirectory();
        string receipt = Path.Combine(scratch.FullName, "receipt.json");
        string argument = "space & quote \" | literal";
        string alternateKey = $"npm_config_{expectedScope}:_authToken".ToUpperInvariant();
        string[] expectedCredentialKeys =
        [
            "npm_config_" + expectedScope + ":_authToken",
            "npm_config_" + expectedScope + "registry/:_authToken",
            "pnpm_config_" + expectedScope + ":_authToken",
            "pnpm_config_" + expectedScope + "registry/:_authToken",
        ];
        var command = new NpmRunCommand(
            () => Configuration(registry),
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

        var previous = CallerSettings.Keys.Append(alternateKey).ToDictionary(
            key => key,
            Environment.GetEnvironmentVariable,
            StringComparer.OrdinalIgnoreCase
        );
        try
        {
            foreach ((string key, string value) in CallerSettings)
            {
                Environment.SetEnvironmentVariable(key, value);
            }

            Environment.SetEnvironmentVariable(alternateKey, null);
            Environment.SetEnvironmentVariable(alternateKey, "synthetic-overwritten");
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
            Assert.AreEqual(3, observed.ArgumentCount);
            CollectionAssert.AreEquivalent(expectedCredentialKeys, observed.CredentialKeys);
            Assert.IsTrue(observed.CallerSettingsMatch);
            Assert.IsTrue(observed.ReplacedAlternateKey);
            Assert.AreEqual(
                "synthetic-overwritten", Environment.GetEnvironmentVariable(alternateKey)
            );
            Assert.IsFalse(Environment.GetEnvironmentVariables().Values.Cast<object>()
                .Any(value => Equals(value, SyntheticToken)));
        }
        finally
        {
            foreach ((string key, string? value) in previous)
            {
                Environment.SetEnvironmentVariable(key, value);
            }

            scratch.Delete(recursive: true);
        }
    }

    [TestMethod]
    [OSCondition(OperatingSystems.Windows | OperatingSystems.Linux)]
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
    [OSCondition(OperatingSystems.Windows | OperatingSystems.Linux)]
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
    [OSCondition(OperatingSystems.Windows | OperatingSystems.Linux)]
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
    [OSCondition(OperatingSystems.Windows | OperatingSystems.Linux)]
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
    [OSCondition(OperatingSystems.Windows | OperatingSystems.Linux)]
    public async Task RunAsyncCancellationAfterLaunchStopsTheChild()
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
            using Process child = Process.GetProcessById(observed.ProcessId);
            Assert.IsFalse(child.HasExited);
            cancellation.Cancel();
            Assert.AreEqual(130, await running.WaitAsync(deadline.Token));
            Assert.IsTrue(child.HasExited);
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
        string[] credentialKeys = Environment.GetEnvironmentVariables().Cast<DictionaryEntry>()
            .Where(entry => entry.Value is string value && value == SyntheticToken)
            .Select(entry => (string)entry.Key)
            .ToArray();
        bool settingsMatch = CallerSettings.All(setting =>
            Environment.GetEnvironmentVariable(setting.Key) == setting.Value);
        File.WriteAllText(
            args[1],
            JsonSerializer.Serialize(new Receipt(
                Environment.ProcessId, args[2], args.Length, credentialKeys, settingsMatch,
                !Environment.GetEnvironmentVariables().Values.Cast<object>()
                    .Contains("synthetic-overwritten")
            ))
        );
        if (args[2] == "wait")
        {
            File.WriteAllText(args[1] + ".ready", "");
            await Task.Delay(TimeSpan.FromSeconds(30));
        }

        return 47;
    }

    private static string TestAppHost =>
        Path.Combine(
            AppContext.BaseDirectory,
            OperatingSystem.IsWindows()
                ? "DevCredentialBridge.Tests.exe"
                : "DevCredentialBridge.Tests"
        );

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
        int ProcessId,
        string Argument,
        int ArgumentCount,
        string[] CredentialKeys,
        bool CallerSettingsMatch,
        bool ReplacedAlternateKey
    );
}
