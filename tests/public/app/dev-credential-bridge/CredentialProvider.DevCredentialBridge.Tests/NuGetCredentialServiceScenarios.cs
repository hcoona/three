using System.IO.Pipelines;
using System.Text;
using Microsoft.VisualStudio.TestTools.UnitTesting;
using NuGet.Common;
using NuGet.Configuration;
using NuGet.Credentials;
using NuGet.Protocol.Core.Types;
using NuGet.Protocol.Plugins;

namespace DevCredentialBridge.NuGet.Tests;

[TestClass]
public sealed class NuGetCredentialServiceScenarios(TestContext testContext)
{
    private const string DeclinedSource =
        "https://pkgs.dev.azure.com/example/_packaging/first/nuget/v3/index.json";
    private const string BoundSource =
        "https://pkgs.dev.azure.com/example/_packaging/second/nuget/v3/index.json";
    private const string DeclinedAccount = "first@example.invalid";
    private const string BoundAccount = "second@example.invalid";
    private const string Token = "synthetic.second.feed";

    [TestMethod]
    [DataRow("unbound", 0, DisplayName = "An unbound source does not suppress the bound source")]
    [DataRow("provider", 1, DisplayName = "Provider failure does not suppress the bound source")]
    [DataRow("configuration", 0, DisplayName = "Config failure does not suppress the bound source")]
    public async Task SiblingFeedAuthenticatesAndReacquiresAfterFirstSourceDecline(
        string decline, int expectedDeclinedCalls
    )
    {
        int loads = 0;
        var accounts = new List<string>();
        var plugin = new NuGetPlugin(
            () => ++loads == 1 && decline == "configuration"
                ? throw new InvalidDataException("synthetic configuration failure")
                : Configuration(includeDeclinedBinding: decline != "unbound"),
            () => null,
            (_, identity, _, _) =>
            {
                accounts.Add(identity.AccountEmail);
                return Task.FromResult(identity.AccountEmail == DeclinedAccount
                    ? new EntraResult("timeout", "synthetic.unusable.token")
                    : new EntraResult("success", Token));
            }
        );

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(
            testContext.CancellationToken
        );
        deadline.CancelAfter(TimeSpan.FromSeconds(20));
        var requests = new Pipe();
        var responses = new Pipe();
        Task<int> exit = plugin.RunAsync(
            requests.Reader.AsStream(leaveOpen: true),
            responses.Writer.AsStream(leaveOpen: true),
            deadline.Token
        );

        var timeout = TimeSpan.FromSeconds(5);
        var connection = new Connection(
            new MessageDispatcher(new RequestHandlers(), new RequestIdGenerator()),
            new Sender(new StreamWriter(
                requests.Writer.AsStream(leaveOpen: true),
                new UTF8Encoding(false)
            )),
            new StandardInputReceiver(
                new StreamReader(responses.Reader.AsStream(leaveOpen: true))
            ),
            new ConnectionOptions(
                ProtocolConstants.CurrentVersion, ProtocolConstants.CurrentVersion, timeout, timeout
            )
        );
        string filePath = Environment.ProcessPath!;
        using var connected = new Plugin(
            filePath, connection, new PluginProcess(),
            isOwnProcess: true, idleTimeout: Timeout.InfiniteTimeSpan
        );
        var manager = new ConnectedPluginManager(connected);

        try
        {
            await connection.ConnectAsync(deadline.Token);
            var initialized = await connection.SendRequestAndReceiveResponseAsync<
                InitializeRequest,
                InitializeResponse
            >(MessageMethod.Initialize, new("8.0.0", "en-US", timeout), deadline.Token);
            Assert.IsNotNull(initialized);
            Assert.AreEqual(MessageResponseCode.Success, initialized.ResponseCode);

            var provider = new SecurePluginCredentialProvider(
                manager, new(new PluginFile(filePath, new(() => PluginFileState.Valid))),
                canShowDialog: false, NullLogger.Instance
            );
            var service = new CredentialService(
                new AsyncLazy<IEnumerable<ICredentialProvider>>(
                    () => Task.FromResult<IEnumerable<ICredentialProvider>>([provider])
                ),
                nonInteractive: true,
                handlesDefaultCredentials: false
            );

            // Reuse the actual client credential service and provider adapter for both
            // sources. A cacheable response to the first would suppress the second.
            Assert.IsNull(await service.GetCredentialsAsync(
                new Uri(DeclinedSource), proxy: null, CredentialRequestType.Unauthorized,
                message: "Synthetic source", deadline.Token
            ));
            Assert.AreEqual(expectedDeclinedCalls, accounts.Count);

            var source = new Uri(BoundSource);
            var credentials = await service.GetCredentialsAsync(
                source, proxy: null, CredentialRequestType.Unauthorized,
                message: "Synthetic source", deadline.Token
            );
            Assert.IsNotNull(credentials);
            var basic = credentials.GetCredential(source, "Basic");
            Assert.IsNotNull(basic);
            Assert.AreEqual("EntraToken", basic.UserName);
            Assert.AreEqual(Token, basic.Password);
            Assert.IsNull(credentials.GetCredential(source, "Bearer"));
            Assert.AreEqual(2, loads);
            CollectionAssert.AreEqual(
                expectedDeclinedCalls == 0
                    ? new[] { BoundAccount }
                    : [DeclinedAccount, BoundAccount],
                accounts
            );

            // NuGet will issue a retry for this source because the provider already
            // returned credentials. A new acquisition can return the same token.
            var retryCredentials = await service.GetCredentialsAsync(
                source, proxy: null, CredentialRequestType.Unauthorized,
                message: "Synthetic source retry", deadline.Token
            );
            Assert.IsNotNull(retryCredentials);
            var retryBasic = retryCredentials.GetCredential(source, "Basic");
            Assert.IsNotNull(retryBasic);
            Assert.AreEqual("EntraToken", retryBasic.UserName);
            Assert.AreEqual(Token, retryBasic.Password);
            Assert.IsNull(retryCredentials.GetCredential(source, "Bearer"));
            Assert.AreEqual(3, loads);
            CollectionAssert.AreEqual(
                expectedDeclinedCalls == 0
                    ? new[] { BoundAccount, BoundAccount }
                    : [DeclinedAccount, BoundAccount, BoundAccount],
                accounts
            );
        }
        finally
        {
            await requests.Writer.CompleteAsync();
            try
            {
                Assert.AreEqual(0, await exit.WaitAsync(deadline.Token));
            }
            finally
            {
                await requests.Reader.CompleteAsync();
                await responses.Writer.CompleteAsync();
                await responses.Reader.CompleteAsync();
            }
        }
    }

    private static BridgeConfiguration Configuration(bool includeDeclinedBinding) =>
        BridgeConfiguration.Parse(Encoding.UTF8.GetBytes($$"""
            {
              "version": 1,
              "entraExecutable": "C:/tools/entra.exe",
              "bindings": [],
              "nugetBindings": [
                {{(includeDeclinedBinding ? Binding(DeclinedSource, DeclinedAccount) + "," : "")}}
                {{Binding(BoundSource, BoundAccount)}}
              ]
            }
            """));

    private static string Binding(string source, string account) => $$"""
        {
          "source": "{{source}}",
          "accountEmail": "{{account}}",
          "tenantId": "11111111-1111-1111-1111-111111111111",
          "profile": "C:/profiles/synthetic.json"
        }
        """;

    private sealed class ConnectedPluginManager(IPlugin plugin) : IPluginManager
    {
        private readonly PluginCreationResult result = new(
            plugin, new PluginMulticlientUtilities(), [OperationClaim.Authentication]
        );

        public Task<Tuple<bool, PluginCreationResult?>> TryGetSourceAgnosticPluginAsync(
            PluginDiscoveryResult pluginDiscoveryResult,
            OperationClaim claim,
            CancellationToken cancellationToken
        )
        {
            cancellationToken.ThrowIfCancellationRequested();
            return Task.FromResult(new Tuple<bool, PluginCreationResult?>(true, result));
        }

        public Task<IEnumerable<PluginCreationResult>> CreatePluginsAsync(
            SourceRepository source, CancellationToken cancellationToken
        ) => throw new NotSupportedException();

        public Task<IEnumerable<PluginDiscoveryResult>> FindAvailablePluginsAsync(
            CancellationToken cancellationToken
        ) => throw new NotSupportedException();
    }
}
