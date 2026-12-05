using System.Text;
using NuGet.Protocol.Plugins;

namespace DevCredentialBridge.NuGet;

internal sealed class NuGetPlugin(
    Func<BridgeConfiguration> loadConfiguration,
    Func<string?> readAccount,
    Func<string, EntraIdentity, bool, bool, CancellationToken, Task<EntraResult>> acquire
)
{
    internal async Task<int> RunAsync(
        Stream input,
        Stream output,
        CancellationToken cancellationToken
    )
    {
        using var session = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        using var acquisition = new SemaphoreSlim(1);
        var finished = new TaskCompletionSource<int>(
            TaskCreationOptions.RunContinuationsAsynchronously
        );
        using var reader = new PluginInput(input, () => finished.TrySetResult(0));
        using var writer = new StreamWriter(output, new UTF8Encoding(false), leaveOpen: true);

        // Wire up the NuGet protocol primitives before connecting, including EOF notification.
        var handlers = new RequestHandlers();
        var defaults = ConnectionOptions.CreateDefault();
        var options = new ConnectionOptions(
            ProtocolConstants.CurrentVersion, ProtocolConstants.CurrentVersion,
            defaults.HandshakeTimeout, defaults.RequestTimeout
        );
        var connection = new Connection(
            new MessageDispatcher(handlers, new RequestIdGenerator()),
            new Sender(writer),
            new StandardInputReceiver(reader),
            options
        );
        using var plugin = new Plugin(
            Environment.ProcessPath!, connection, new PluginProcess(),
            isOwnProcess: true, idleTimeout: Timeout.InfiniteTimeSpan
        );
        using var monitor = new MonitorNuGetProcessExitRequestHandler(plugin);
        handlers.TryAdd(MessageMethod.MonitorNuGetProcessExit, new RequestHandler(
            monitor.HandleResponseAsync, session.Token
        ));
        handlers.TryAdd(MessageMethod.Close, new CloseRequestHandler(plugin));
        plugin.Closed += (_, _) => finished.TrySetResult(0);
        plugin.Faulted += (_, _) => finished.TrySetResult(2);

        Register<InitializeRequest, InitializeResponse>(MessageMethod.Initialize, (request, _) =>
        {
            options.SetRequestTimeout(request.RequestTimeout);
            return Task.FromResult(new InitializeResponse(MessageResponseCode.Success));
        });
        Register<GetOperationClaimsRequest, GetOperationClaimsResponse>(
            MessageMethod.GetOperationClaims,
            (request, _) => Task.FromResult(new GetOperationClaimsResponse(
                request.PackageSourceRepository is null && request.ServiceIndexJson is null
                    ? [OperationClaim.Authentication]
                    : []
            ))
        );
        Register<SetLogLevelRequest, SetLogLevelResponse>(MessageMethod.SetLogLevel,
            (_, _) => Task.FromResult(new SetLogLevelResponse(MessageResponseCode.Success)));
        Register<SetCredentialsRequest, SetCredentialsResponse>(MessageMethod.SetCredentials,
            (_, _) => Task.FromResult(new SetCredentialsResponse(MessageResponseCode.Success)));
        Register<GetAuthenticationCredentialsRequest, GetAuthenticationCredentialsResponse>(
            MessageMethod.GetAuthenticationCredentials,
            async (request, token) =>
            {
                // Allow at most one Entra child at a time and check current config after waiting.
                await acquisition.WaitAsync(token).ConfigureAwait(false);
                try
                {
                    token.ThrowIfCancellationRequested();
                    return await AuthenticateAsync(request, token).ConfigureAwait(false);
                }
                finally
                {
                    acquisition.Release();
                }
            },
            () => TimeSpan.FromTicks(Math.Max(
                TimeSpan.TicksPerMillisecond,
                Math.Min(PluginConstants.ProgressInterval.Ticks, options.RequestTimeout.Ticks / 3)
            ))
        );

        Task handshake = connection.ConnectAsync(session.Token);
        try
        {
            Task first = await Task.WhenAny(handshake, finished.Task)
                .WaitAsync(cancellationToken).ConfigureAwait(false);
            if (first == handshake)
            {
                await handshake.ConfigureAwait(false);
            }

            return await finished.Task.WaitAsync(cancellationToken).ConfigureAwait(false);
        }
        finally
        {
            await session.CancelAsync().ConfigureAwait(false);
            // EntraProcess bounds cancellation cleanup, including closing its lifetime pipe.
            await acquisition.WaitAsync(CancellationToken.None).ConfigureAwait(false);

            // A transport can end during the handshake. Observe its result before disposal.
            try
            {
                await handshake.ConfigureAwait(false);
            }
            catch (Exception)
            {
                // The result above already accounts for a handshake failure or transport end.
            }
        }

        void Register<TRequest, TResponse>(
            MessageMethod method,
            Func<TRequest, CancellationToken, Task<TResponse>> respond,
            Func<TimeSpan>? progressInterval = null
        )
            where TRequest : class
            where TResponse : class
        {
            handlers.TryAdd(method, new RequestHandler(
                async (connection, message, responseHandler, token) =>
                {
                    TRequest request = MessageUtilities.DeserializePayload<TRequest>(message)
                        ?? throw new InvalidDataException();
                    TResponse response;
                    using (progressInterval is null
                        ? null
                        : AutomaticProgressReporter.Create(
                            connection,
                            message,
                            progressInterval(),
                            token
                        )
                    )
                    {
                        response = await respond(request, token).ConfigureAwait(false);
                    }

                    await responseHandler.SendResponseAsync(message, response, token)
                        .ConfigureAwait(false);
                },
                session.Token
            ));
        }
    }

    private async Task<GetAuthenticationCredentialsResponse> AuthenticateAsync(
        GetAuthenticationCredentialsRequest request,
        CancellationToken cancellationToken
    )
    {
        try
        {
            BridgeConfiguration configuration = loadConfiguration();
            EntraIdentity? identity = configuration.SelectNuGetBinding(request.Uri, readAccount());
            if (identity is null)
            {
                return Failure(
                    MessageResponseCode.Error,
                    "No unique Dev Credential Bridge binding for this source."
                );
            }

            EntraResult result = await acquire(
                configuration.EntraExecutable,
                identity,
                !request.IsNonInteractive && request.CanShowDialog,
                request.IsRetry,
                cancellationToken
            ).ConfigureAwait(false);
            cancellationToken.ThrowIfCancellationRequested();

            return result switch
            {
                { Outcome: "success", AccessToken.Length: > 0 } => new(
                    "EntraToken", result.AccessToken, message: null,
                    authenticationTypes: ["Basic"], MessageResponseCode.Success
                ),
                { Outcome: "interaction_required" } => Failure(
                    MessageResponseCode.NotFound,
                    "Dev Credential Bridge requires interactive sign-in."
                ),
                { Outcome: "cancelled" } => Failure(
                    MessageResponseCode.NotFound, "Dev Credential Bridge sign-in was cancelled."
                ),
                _ => Failure(
                    MessageResponseCode.Error,
                    "Dev Credential Bridge could not obtain an Entra credential."
                ),
            };
        }
        catch (Exception)
        {
            cancellationToken.ThrowIfCancellationRequested();
            return Failure(
                MessageResponseCode.Error,
                "Dev Credential Bridge could not process the credential request."
            );
        }
    }

    private static GetAuthenticationCredentialsResponse Failure(
        MessageResponseCode code, string message
    ) => new(username: null, password: null, message, authenticationTypes: null, code);

    private sealed class RequestHandler(
        Func<IConnection, Message, IResponseHandler, CancellationToken, Task> respond,
        CancellationToken sessionToken
    ) : IRequestHandler
    {
        public CancellationToken CancellationToken => sessionToken;

        public async Task HandleResponseAsync(
            IConnection connection,
            Message request,
            IResponseHandler responseHandler,
            CancellationToken cancellationToken
        )
        {
            try
            {
                await respond(connection, request, responseHandler, cancellationToken)
                    .ConfigureAwait(false);
            }
            catch (Exception)
            {
                cancellationToken.ThrowIfCancellationRequested();
                // NuGet serializes exception messages into fault frames.
                throw new InvalidDataException(
                    "Dev Credential Bridge could not handle the NuGet request."
                );
            }
        }
    }

    private sealed class PluginInput(Stream input, Action onEnd)
        : StreamReader(input, new UTF8Encoding(false, true), leaveOpen: true)
    {
        public override string? ReadLine()
        {
            string? line = base.ReadLine();
            if (line is null)
            {
                onEnd();
            }

            return line;
        }
    }
}
