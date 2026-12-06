using System.Text;
using System.Text.Json;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace DevCredentialBridge.Python.Tests;

[TestClass]
public sealed class PythonKeyringScenarios(TestContext testContext)
{
    private const string OrgIndex =
        "https://pkgs.dev.azure.com/sample-org/_packaging/feed/pypi/simple/";
    private const string ProjectIndex =
        "https://pkgs.dev.azure.com/sample-org/Project%20One/_packaging/feed/pypi/simple/";
    private const string ProjectUpload =
        "https://pkgs.dev.azure.com/sample-org/Project%20One/_packaging/feed/pypi/upload";
    private const string Alice = "alice@example.test";
    private const string Bob = "bob@example.test";
    private const string AliceProfile = @"C:\Bridge\alice.json";
    private const string BobProfile = @"C:\Bridge\bob.json";
    private const string Executable = @"C:\Bridge\entra.exe";
    private const string Token = "synthetic.+/token==";
    private static readonly Guid TenantA = new("11111111-1111-1111-1111-111111111111");
    private static readonly Guid TenantB = new("22222222-2222-2222-2222-222222222222");

    [TestMethod]
    [DataRow(false, DisplayName = "Without a transport username")]
    [DataRow(true, DisplayName = "With the explicit transport username")]
    public async Task PipReturnsJsonCredentialsForTheUniqueIndexBinding(bool explicitUsername)
    {
        BridgeConfiguration config = Configuration(
            new TestBinding(OrgIndex, Alice, TenantA, AliceProfile)
        );
        PythonKeyringCommand command = ForIdentity(config, null, new(Alice, TenantA, AliceProfile));
        using var output = new MemoryStream();

        int status = await command.RunAsync(
            PipArgs(OrgIndex.TrimEnd('/'), explicitUsername ? "EntraToken" : null),
            output,
            testContext.CancellationToken
        );

        Assert.AreEqual(0, status);
        Assert.AreEqual((byte)'\n', output.ToArray()[^1]);
        using JsonDocument credentials = JsonDocument.Parse(output.ToArray());
        Assert.AreEqual(2, credentials.RootElement.EnumerateObject().Count());
        Assert.AreEqual("EntraToken", credentials.RootElement.GetProperty("username").GetString());
        Assert.AreEqual(Token, credentials.RootElement.GetProperty("password").GetString());
    }

    [TestMethod]
    public async Task UvReturnsOnlyThePasswordForTheSelectedAccount()
    {
        BridgeConfiguration config = Configuration(
            new(ProjectIndex.TrimEnd('/'), Alice, TenantA, AliceProfile),
            new(ProjectIndex, Bob, TenantB, BobProfile)
        );
        PythonKeyringCommand command = ForIdentity(
            config, "BOB@example.test", new(Bob, TenantB, BobProfile)
        );
        using var output = new MemoryStream();

        int status = await command.RunAsync(
            ["get", ProjectIndex, "EntraToken"], output, testContext.CancellationToken
        );

        Assert.AreEqual(0, status);
        Assert.AreEqual(Token + "\n", Encoding.UTF8.GetString(output.ToArray()));
    }

    [TestMethod]
    public async Task UploadAndInstallUseDistinctBindings()
    {
        BridgeConfiguration config = Configuration(
            new(ProjectIndex, Alice, TenantA, AliceProfile),
            new(ProjectUpload, Bob, TenantB, BobProfile)
        );
        PythonKeyringCommand command = ForIdentity(config, null, new(Bob, TenantB, BobProfile));
        using var output = new MemoryStream();

        int status = await command.RunAsync(
            PipArgs(ProjectUpload + "/"), output, testContext.CancellationToken
        );

        Assert.AreEqual(0, status);
        using JsonDocument credentials = JsonDocument.Parse(output.ToArray());
        Assert.AreEqual(Token, credentials.RootElement.GetProperty("password").GetString());
    }

    [TestMethod]
    [DataRow(null, DisplayName = "No account selected")]
    [DataRow("out-of-scope@example.test", DisplayName = "Account outside the binding")]
    [DataRow("", DisplayName = "Explicitly empty account")]
    public async Task MissingOrAmbiguousAccountDeclinesWithoutAcquiring(string? account)
    {
        BridgeConfiguration config = Configuration(
            new(ProjectIndex, Alice, TenantA, AliceProfile),
            new(ProjectIndex, Bob, TenantB, BobProfile)
        );

        await AssertDeclinesAsync(WithoutProvider(config, account), PipArgs(ProjectIndex));
    }

    [TestMethod]
    [DataRow("pkgs.dev.azure.com", DisplayName = "Host fallback")]
    [DataRow("https://pkgs.dev.azure.com", DisplayName = "Scheme and host fallback")]
    [DataRow("https://pkgs.dev.azure.com:443/sample-org/_packaging/feed/pypi/simple",
        DisplayName = "Explicit port")]
    [DataRow("https://EntraToken@pkgs.dev.azure.com/sample-org/_packaging/feed/pypi/simple",
        DisplayName = "Embedded username")]
    [DataRow("https://pkgs.dev.azure.com/sample-org/_packaging/feed/pypi/simple?page=1",
        DisplayName = "Query string")]
    [DataRow("https://pkgs.dev.azure.com/sample-org/_packaging/feed/pypi/simple#feed",
        DisplayName = "Fragment")]
    [DataRow("https://pkgs.dev.azure.com/sample-org/_packaging/feed/pypi/simple//",
        DisplayName = "Repeated trailing slash")]
    [DataRow("https://pkgs.dev.azure.com/sample-org/../sample-org/_packaging/feed/pypi/simple",
        DisplayName = "Dot segment")]
    [DataRow("https://pkgs.dev.azure.com/sample-org/_packaging/feed%2Fother/pypi/simple/",
        DisplayName = "Encoded slash")]
    [DataRow("https://pkgs.dev.azure.com/sample-org/_packaging/feed/pypi/simple/package/",
        DisplayName = "Package page")]
    [DataRow("https://other.example.test/sample-org/_packaging/feed/pypi/simple/",
        DisplayName = "Unrecognized artifact host")]
    public async Task InvalidSourceDeclinesBeforeReadingConfiguration(string source)
    {
        await AssertDeclinesAsync(WithoutConfiguration(), ["get", source, "EntraToken"]);
    }

    [TestMethod]
    [DataRow("https://pkgs.dev.azure.com/sample-org/Project%20One/_packaging/other/pypi/simple/",
        DisplayName = "Sibling feed")]
    [DataRow("https://pkgs.dev.azure.com/sample-org/Project%20Two/_packaging/feed/pypi/simple/",
        DisplayName = "Sibling project")]
    [DataRow("https://pkgs.dev.azure.com/sibling-org/Project%20One/_packaging/feed/pypi/simple/",
        DisplayName = "Sibling organization")]
    [DataRow(ProjectUpload, DisplayName = "Upload without an upload binding")]
    [DataRow(OrgIndex, DisplayName = "Organization scope for project binding")]
    public async Task WellFormedUnboundSourceDeclinesWithoutAcquiring(string source)
    {
        BridgeConfiguration config = Configuration(
            new TestBinding(ProjectIndex, Alice, TenantA, AliceProfile)
        );

        await AssertDeclinesAsync(WithoutProvider(config), PipArgs(source));
    }

    [TestMethod]
    public async Task UnsupportedArgumentsDeclineBeforeReadingConfiguration()
    {
        PythonKeyringCommand command = WithoutConfiguration();
        foreach (string[] arguments in new string[][]
        {
            ["get", ProjectIndex],
            ["get", ProjectIndex, "--mode", "creds"],
            ["get", ProjectIndex, "alice@example.test"],
            ["get", ProjectIndex, "entratoken"],
            ["get", ProjectIndex, "EntraToken", "--output=json"],
            PipArgs(ProjectIndex, Alice),
            ["set", ProjectIndex, "EntraToken"],
            ["del", ProjectIndex, "EntraToken"],
        })
        {
            await AssertDeclinesAsync(command, arguments);
        }
    }

    [TestMethod]
    [DataRow("interaction_required", DisplayName = "Interaction required")]
    [DataRow("invalid_result", DisplayName = "Protocol rejected the result")]
    [DataRow("transport_failure", DisplayName = "Transport failure")]
    [DataRow("timeout", DisplayName = "Provider deadline elapsed")]
    [DataRow("cancelled", DisplayName = "Provider canceled")]
    public async Task ProviderFailureDeclinesWithoutASecondCall(string outcome)
    {
        BridgeConfiguration config = Configuration(
            new TestBinding(ProjectIndex, Alice, TenantA, AliceProfile)
        );
        int calls = 0;
        var command = new PythonKeyringCommand(
            () => config,
            () => null,
            (_, _, _, _) =>
            {
                calls++;
                return Task.FromResult(new EntraResult(outcome));
            }
        );

        await AssertDeclinesAsync(command, PipArgs(ProjectIndex));
        Assert.AreEqual(1, calls);
    }

    [TestMethod]
    public async Task CancellationAfterAcquisitionPreventsCredentialDelivery()
    {
        using var cancellation = CancellationTokenSource.CreateLinkedTokenSource(
            testContext.CancellationToken
        );
        BridgeConfiguration config = Configuration(
            new TestBinding(ProjectIndex, Alice, TenantA, AliceProfile)
        );
        var command = new PythonKeyringCommand(
            () => config,
            () => null,
            (_, _, _, token) =>
            {
                Assert.AreEqual(cancellation.Token, token);
                cancellation.Cancel();
                return Task.FromResult(new EntraResult("success", Token));
            }
        );
        using var output = new MemoryStream();

        int status = await command.RunAsync(PipArgs(ProjectIndex), output, cancellation.Token);

        Assert.AreEqual(1, status);
        Assert.AreEqual(0, output.Length);
    }

    [TestMethod]
    public async Task ConfigurationWithoutPythonBindingsDeclines()
    {
        BridgeConfiguration config = BridgeConfiguration.Parse("""
            {"version":1,"entraExecutable":"C:\\Bridge\\entra.exe","bindings":[],"nugetBindings":[]}
            """u8.ToArray());

        await AssertDeclinesAsync(WithoutProvider(config), PipArgs(ProjectIndex));
    }

    [TestMethod]
    public async Task DuplicateCanonicalBindingMakesConfigurationUnusable()
    {
        var command = new PythonKeyringCommand(
            () => Configuration(
                new(ProjectIndex, Alice, TenantA, AliceProfile),
                new(ProjectIndex.TrimEnd('/'), "ALICE@example.test", TenantB, BobProfile)
            ),
            () => null,
            (_, _, _, _) => throw new AssertFailedException("The provider must not run.")
        );

        await AssertDeclinesAsync(command, PipArgs(ProjectIndex));
    }

    [TestMethod]
    public async Task MalformedConfigurationDeclinesWithoutAcquiring()
    {
        var command = new PythonKeyringCommand(
            () => BridgeConfiguration.Parse("""
                {"version":1,"entraExecutable":"C:\\Bridge\\\uD800.exe","bindings":[]}
                """u8.ToArray()),
            () => null,
            (_, _, _, _) => throw new AssertFailedException("The provider must not run.")
        );

        await AssertDeclinesAsync(command, PipArgs(ProjectIndex));
    }

    private async Task AssertDeclinesAsync(PythonKeyringCommand command, string[] args)
    {
        using var output = new MemoryStream();

        int status = await command.RunAsync(args, output, testContext.CancellationToken);

        Assert.AreEqual(1, status);
        Assert.AreEqual(0, output.Length);
    }

    private PythonKeyringCommand ForIdentity(
        BridgeConfiguration config,
        string? selectedAccount,
        EntraIdentity identity
    ) =>
        new(
            () => config,
            () => selectedAccount,
            (executable, actual, allowInteraction, cancellation) =>
            {
                Assert.AreEqual(Executable, executable);
                Assert.AreEqual(identity, actual);
                Assert.IsFalse(allowInteraction);
                Assert.AreEqual(testContext.CancellationToken, cancellation);
                return Task.FromResult(new EntraResult("success", Token));
            }
        );

    private static PythonKeyringCommand WithoutConfiguration() =>
        new(
            () => throw new AssertFailedException("Configuration must not be read."),
            () => throw new AssertFailedException("The account selector must not be read."),
            (_, _, _, _) => throw new AssertFailedException("The provider must not run.")
        );

    private static PythonKeyringCommand WithoutProvider(
        BridgeConfiguration config,
        string? account = null
    ) =>
        new(
            () => config,
            () => account,
            (_, _, _, _) => throw new AssertFailedException("The provider must not run.")
        );

    private static string[] PipArgs(string source, string? username = null) =>
        username is null
            ? ["--mode=creds", "--output=json", "get", source]
            : ["--mode=creds", "--output=json", "get", source, username];

    private static BridgeConfiguration Configuration(params TestBinding[] bindings) =>
        BridgeConfiguration.Parse(JsonSerializer.SerializeToUtf8Bytes(new
        {
            version = 1,
            entraExecutable = Executable,
            bindings = Array.Empty<object>(),
            nugetBindings = Array.Empty<object>(),
            pythonBindings = bindings.Select(binding => new
            {
                source = binding.Source,
                accountEmail = binding.AccountEmail,
                tenantId = binding.TenantId,
                profile = binding.Profile,
            }),
        }));

    private sealed record TestBinding(
        string Source,
        string AccountEmail,
        Guid TenantId,
        string Profile
    );
}
