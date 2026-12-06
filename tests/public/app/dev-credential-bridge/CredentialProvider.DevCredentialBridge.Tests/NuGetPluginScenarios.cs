using System.IO.Pipelines;
using System.Text;
using Microsoft.VisualStudio.TestTools.UnitTesting;
using NuGet.Protocol.Plugins;

[assembly: Parallelize(Scope = ExecutionScope.MethodLevel)]

namespace DevCredentialBridge.NuGet.Tests;

[TestClass]
public sealed class NuGetPluginScenarios(TestContext testContext)
{
    private const string Feed =
        "https://pkgs.dev.azure.com/example/project/_packaging/team/nuget/v3/index.json";
    private const string Shared =
        "https://pkgs.dev.azure.com/example/project/_packaging/shared/nuget/v3/index.json";
    private const string Sibling =
        "https://pkgs.dev.azure.com/example/project/_packaging/sibling/nuget/v3/index.json";
    private const string LegacyFeed =
        "https://example.pkgs.visualstudio.com/example/_packaging/team/nuget/v3/index.json";
    private const string Alice = "alice@example.invalid";
    private const string Bob = "bob@example.invalid";
    private const string SyntheticToken = "synthetic.token";

    [TestMethod]
    public async Task ClaimsAuthenticationOnlyForSourceAgnosticDiscovery()
    {
        await using var session = new Session(CreatePlugin(), testContext.CancellationToken);
        await session.ConnectAsync();
        var agnostic = await session.RequestAsync<
            GetOperationClaimsRequest,
            GetOperationClaimsResponse
        >(
            MessageMethod.GetOperationClaims, new(null, (string?)null)
        );
        var specific = await session.RequestAsync<
            GetOperationClaimsRequest,
            GetOperationClaimsResponse
        >(
            MessageMethod.GetOperationClaims, new(Feed, "{}")
        );
        CollectionAssert.AreEqual(
            new[] { OperationClaim.Authentication },
            agnostic.Claims.ToArray()
        );
        Assert.IsEmpty(specific.Claims);
        var monitor = await session.RequestAsync<
            MonitorNuGetProcessExitRequest,
            MonitorNuGetProcessExitResponse
        >(
            MessageMethod.MonitorNuGetProcessExit, new(Environment.ProcessId)
        );
        Assert.AreEqual(MessageResponseCode.Success, monitor.ResponseCode);
        await session.CloseAsync();
    }

    [TestMethod]
    public async Task RechecksExactSourceAndExplicitAccountInReusedSession()
    {
        string? account = null;
        int calls = 0;
        var plugin = CreatePlugin(
            () => account,
            (_, identity, _, _) =>
            {
                calls++;
                return Task.FromResult(new EntraResult("success", identity.AccountEmail == Alice
                    ? "synthetic.alice"
                    : "synthetic.bob"));
            }
        );
        await using var session = new Session(plugin, testContext.CancellationToken);
        await session.ConnectAsync();

        await AssertTokenAsync(Feed, "synthetic.alice");
        AssertRejected(
            MessageResponseCode.NotFound, await session.AuthenticateAsync(Sibling, isRetry: true)
        );
        AssertRejected(
            MessageResponseCode.NotFound, await session.AuthenticateAsync(Shared, isRetry: true)
        );

        account = "";
        AssertRejected(MessageResponseCode.NotFound, await session.AuthenticateAsync(Feed));
        account = "mallory@example.invalid";
        AssertRejected(
            MessageResponseCode.NotFound, await session.AuthenticateAsync(Feed, isRetry: true)
        );
        account = Alice;
        await AssertTokenAsync(Shared, "synthetic.alice");
        account = Bob;
        AssertRejected(MessageResponseCode.NotFound, await session.AuthenticateAsync(Feed));
        await AssertTokenAsync(Shared, "synthetic.bob", isRetry: true);
        Assert.AreEqual(3, calls);
        await session.CloseAsync();

        async Task AssertTokenAsync(string source, string expectedToken, bool isRetry = false)
        {
            var response = await session.AuthenticateAsync(source, isRetry: isRetry);
            Assert.AreEqual(MessageResponseCode.Success, response.ResponseCode);
            Assert.AreEqual("EntraToken", response.Username);
            Assert.AreEqual(expectedToken, response.Password);
            Assert.AreEqual("Basic", response.AuthenticationTypes!.Single());
            Assert.IsNull(response.Message);
        }
    }

    [TestMethod]
    public async Task LegacyBindingStaysOnItsExactAuthority()
    {
        int calls = 0;
        var plugin = CreatePlugin(
            acquire: (_, identity, _, _) =>
            {
                calls++;
                Assert.AreEqual(Alice, identity.AccountEmail);
                return Task.FromResult(new EntraResult("success", SyntheticToken));
            },
            feed: LegacyFeed
        );
        await using var session = new Session(plugin, testContext.CancellationToken);
        await session.ConnectAsync();

        var response = await session.AuthenticateAsync(LegacyFeed);
        Assert.AreEqual(MessageResponseCode.Success, response.ResponseCode);
        Assert.AreEqual("EntraToken", response.Username);
        Assert.AreEqual(SyntheticToken, response.Password);
        Assert.AreEqual("Basic", response.AuthenticationTypes!.Single());

        // These first two sources have the same path as the bound legacy source.
        foreach (string other in new[]
        {
            "https://pkgs.dev.azure.com/example/_packaging/team/nuget/v3/index.json",
            "https://other.pkgs.visualstudio.com/example/_packaging/team/nuget/v3/index.json",
            "https://pkgs.dev.azure.com/example/example/_packaging/team/nuget/v3/index.json",
        })
        {
            AssertRejected(MessageResponseCode.NotFound, await session.AuthenticateAsync(other));
        }

        Assert.AreEqual(1, calls);
        await session.CloseAsync();
    }

    [TestMethod]
    [DataRow(false, false, false, DisplayName = "Interactive command without dialog")]
    [DataRow(false, true, true, DisplayName = "Interactive command with dialog")]
    [DataRow(true, false, false, DisplayName = "Silent command without dialog")]
    [DataRow(true, true, false, DisplayName = "Silent command with dialog capability")]
    public async Task CombinesNoninteractiveAndDialogFlags(
        bool nonInteractive, bool canShowDialog, bool expectedPermission
    )
    {
        var permissions = new List<bool>();
        var plugin = CreatePlugin(acquire: (_, _, allowInteraction, _) =>
        {
            permissions.Add(allowInteraction);
            return Task.FromResult(new EntraResult("success", SyntheticToken));
        });
        await using var session = new Session(plugin, testContext.CancellationToken);
        await session.ConnectAsync();

        var response = await session.AuthenticateAsync(Feed, nonInteractive, canShowDialog);
        Assert.AreEqual(MessageResponseCode.Success, response.ResponseCode);
        var retry = await session.AuthenticateAsync(
            Feed, nonInteractive, canShowDialog, isRetry: true
        );
        Assert.AreEqual(MessageResponseCode.Success, retry.ResponseCode);
        CollectionAssert.AreEqual(new[] { expectedPermission, expectedPermission }, permissions);
        await session.CloseAsync();
    }

    [TestMethod]
    public async Task RetryRejectsAProviderResultThatFailedIdentityValidation()
    {
        int calls = 0;
        var plugin = CreatePlugin(acquire: (_, _, _, _) =>
        {
            calls++;
            return Task.FromResult(new EntraResult("identity_validation_failed", SyntheticToken));
        });
        await using var session = new Session(plugin, testContext.CancellationToken);
        await session.ConnectAsync();

        AssertRejected(
            MessageResponseCode.NotFound,
            await session.AuthenticateAsync(Feed, isRetry: true)
        );
        Assert.AreEqual(1, calls);
        await session.CloseAsync();
    }

    [TestMethod]
    [DataRow(
        "interaction_required",
        MessageResponseCode.NotFound,
        DisplayName = "Sign-in required"
    )]
    [DataRow("cancelled", MessageResponseCode.NotFound, DisplayName = "Sign-in cancelled")]
    [DataRow("timeout", MessageResponseCode.NotFound, DisplayName = "Provider timeout")]
    [DataRow(
        "transport_failure",
        MessageResponseCode.NotFound,
        DisplayName = "Provider transport failure"
    )]
    public async Task ProviderFailuresReturnFixedCredentialFreeResponses(
        string outcome, MessageResponseCode expectedCode
    )
    {
        var plugin = CreatePlugin(acquire: (_, _, _, _) =>
            Task.FromResult(new EntraResult(outcome, SyntheticToken)));
        await using var session = new Session(plugin, testContext.CancellationToken);
        await session.ConnectAsync();

        AssertRejected(expectedCode, await session.AuthenticateAsync(Feed));
        await session.CloseAsync();
    }

    [TestMethod]
    [DataRow(false, DisplayName = "NuGet cancels one request")]
    [DataRow(true, DisplayName = "NuGet closes its input stream")]
    public async Task SlowSilentRequestReportsProgressAndIsCancelledOnTransportSignal(
        bool endOfInput
    )
    {
        var stopped = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var plugin = CreatePlugin(acquire: async (_, _, _, token) =>
        {
            try
            {
                await Task.Delay(Timeout.InfiniteTimeSpan, token);
                throw new InvalidOperationException();
            }
            finally
            {
                stopped.TrySetResult();
            }
        });
        using var requestCancellation = CancellationTokenSource.CreateLinkedTokenSource(
            testContext.CancellationToken
        );
        await using var session = new Session(plugin, testContext.CancellationToken);
        await session.ConnectAsync();
        Task<GetAuthenticationCredentialsResponse> pending = session.AuthenticateAsync(
            Feed, cancellationToken: requestCancellation.Token
        );
        await session.Progress.Task.WaitAsync(
            TimeSpan.FromSeconds(10),
            testContext.CancellationToken
        );

        if (endOfInput)
        {
            await session.DisconnectAsync();
            await Assert.ThrowsAsync<OperationCanceledException>(async () =>
                await pending.WaitAsync(
                    TimeSpan.FromSeconds(10),
                    testContext.CancellationToken
                )
            );
        }
        else
        {
            await requestCancellation.CancelAsync();
            await Assert.ThrowsAsync<OperationCanceledException>(async () =>
                await pending.WaitAsync(
                    TimeSpan.FromSeconds(10),
                    testContext.CancellationToken
                )
            );
            await session.CloseAsync();
        }

        await stopped.Task.WaitAsync(TimeSpan.FromSeconds(10), testContext.CancellationToken);
    }

    private static NuGetPlugin CreatePlugin(
        Func<string?>? readAccount = null,
        Func<string, EntraIdentity, bool, CancellationToken, Task<EntraResult>>?
            acquire = null,
        string feed = Feed
    ) => new(
        () => BridgeConfiguration.Parse(Encoding.UTF8.GetBytes($$"""
            {
                "version": 1,
                "entraExecutable": "C:/tools/entra.exe",
                "bindings": [],
                "nugetBindings": [
                    {
                        "source": "{{feed}}",
                        "accountEmail": "{{Alice}}",
                        "tenantId": "11111111-1111-1111-1111-111111111111",
                        "profile": "C:/profiles/alice.json"
                    },
                    {
                        "source": "{{Shared}}",
                        "accountEmail": "{{Alice}}",
                        "tenantId": "11111111-1111-1111-1111-111111111111",
                        "profile": "C:/profiles/alice.json"
                    },
                    {
                        "source": "{{Shared}}",
                        "accountEmail": "{{Bob}}",
                        "tenantId": "22222222-2222-2222-2222-222222222222",
                        "profile": "C:/profiles/bob.json"
                    }
                ]
            }
            """)),
        readAccount ?? (() => null),
        acquire ?? ((_, _, _, _) => throw new InvalidOperationException())
    );

    private static void AssertRejected(
        MessageResponseCode expected, GetAuthenticationCredentialsResponse response
    )
    {
        Assert.AreEqual(expected, response.ResponseCode);
        Assert.IsNull(response.Username);
        Assert.IsNull(response.Password);
        Assert.IsNull(response.AuthenticationTypes);
        Assert.IsNotNull(response.Message);
        Assert.DoesNotContain(SyntheticToken, response.Message);
    }

    private sealed class Session(NuGetPlugin plugin, CancellationToken testToken) : IAsyncDisposable
    {
        private static readonly TimeSpan RequestTimeout = TimeSpan.FromSeconds(3);
        private readonly Pipe requests = new();
        private readonly Pipe responses = new();
        private readonly CancellationTokenSource deadline =
            CancellationTokenSource.CreateLinkedTokenSource(testToken);
        private Connection? connection;
        private Task<int>? exit;

        internal TaskCompletionSource Progress { get; } = new(
            TaskCreationOptions.RunContinuationsAsynchronously
        );

        internal async Task ConnectAsync()
        {
            deadline.CancelAfter(TimeSpan.FromSeconds(12));
            exit = plugin.RunAsync(
                requests.Reader.AsStream(leaveOpen: true),
                responses.Writer.AsStream(leaveOpen: true),
                deadline.Token
            );
            var options = new ConnectionOptions(
                ProtocolConstants.CurrentVersion,
                ProtocolConstants.CurrentVersion,
                RequestTimeout,
                RequestTimeout
            );
            connection = new Connection(
                new MessageDispatcher(new RequestHandlers(), new RequestIdGenerator()),
                new Sender(
                    new StreamWriter(
                        requests.Writer.AsStream(leaveOpen: true),
                        new UTF8Encoding(false)
                    )
                ),
                new StandardInputReceiver(
                    new StreamReader(responses.Reader.AsStream(leaveOpen: true))
                ),
                options
            );
            connection.MessageReceived += (_, args) =>
            {
                if (args.Message.Method == MessageMethod.GetAuthenticationCredentials
                    && args.Message.Type == MessageType.Progress)
                {
                    Progress.TrySetResult();
                }
            };
            await connection.ConnectAsync(deadline.Token);
            var initialized = await RequestAsync<InitializeRequest, InitializeResponse>(
                MessageMethod.Initialize, new("8.0.0", "en-US", RequestTimeout));
            Assert.AreEqual(MessageResponseCode.Success, initialized.ResponseCode);
        }

        internal Task<GetAuthenticationCredentialsResponse> AuthenticateAsync(
            string source,
            bool nonInteractive = true,
            bool canShowDialog = false,
            bool isRetry = false,
            CancellationToken cancellationToken = default
        ) => RequestAsync<
            GetAuthenticationCredentialsRequest,
            GetAuthenticationCredentialsResponse
        >(
            MessageMethod.GetAuthenticationCredentials,
            new(new Uri(source), isRetry, nonInteractive, canShowDialog),
            cancellationToken
        );

        internal async Task<TResponse> RequestAsync<TRequest, TResponse>(
            MessageMethod method,
            TRequest payload,
            CancellationToken cancellationToken = default
        )
            where TRequest : class
            where TResponse : class
        {
            using var request = CancellationTokenSource.CreateLinkedTokenSource(
                deadline.Token,
                cancellationToken
            );
            var response = await connection!.SendRequestAndReceiveResponseAsync<
                TRequest,
                TResponse
            >(
                method, payload, request.Token
            );
            Assert.IsNotNull(response);
            return response;
        }

        internal async Task CloseAsync()
        {
            var request = connection!.MessageDispatcher.CreateMessage(
                MessageType.Request,
                MessageMethod.Close
            );
            await connection.SendAsync(request, deadline.Token);
            Assert.AreEqual(0, await exit!.WaitAsync(deadline.Token));
        }

        internal async Task DisconnectAsync()
        {
            connection!.Dispose();
            connection = null;
            await requests.Writer.CompleteAsync();
            Assert.AreEqual(0, await exit!.WaitAsync(deadline.Token));
        }

        public async ValueTask DisposeAsync()
        {
            await deadline.CancelAsync();
            connection?.Dispose();
            await requests.Writer.CompleteAsync();

            try
            {
                if (exit is not null)
                {
                    await exit.WaitAsync(TimeSpan.FromSeconds(5));
                }
            }
            catch (OperationCanceledException) when (deadline.IsCancellationRequested)
            {
            }
            finally
            {
                await responses.Writer.CompleteAsync();
                await requests.Reader.CompleteAsync();
                await responses.Reader.CompleteAsync();
                deadline.Dispose();
            }
        }
    }
}
