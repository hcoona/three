using System.Diagnostics;
using System.Globalization;
using System.Numerics;
using System.Reflection;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.RegularExpressions;
using GitHub.Copilot;
using GitHub.Copilot.Rpc;

namespace LiteAgensh;

// The pinned SDK marks the typed metadata, usage and native limits APIs experimental.
#pragma warning disable GHCP001

internal sealed partial class CopilotRuntimeFactory : IPeerRuntimeFactory
{
    public async Task<IPeerRuntime> StartAsync(RunContext run, CancellationToken cancellationToken)
    {
        var ready = new TaskCompletionSource<int>(
            TaskCreationOptions.RunContinuationsAsynchronously
        );
        string secret = Convert.ToHexString(RandomNumberGenerator.GetBytes(32));
        var start = new ProcessStartInfo(run.Config.NativeExecutable)
        {
            WorkingDirectory = run.Config.RepositoryPath,
        };
        start.ArgumentList.Add("--headless");
        start.ArgumentList.Add("--no-auto-update");
        start.Environment["COPILOT_CONNECTION_TOKEN"] = secret;
        start.Environment.Remove("NODE_DEBUG");

        using var deadline = Deadline(30, cancellationToken);
        var scope = await EffectScopes
            .LaunchAsync(run, "runtime", start, deadline.Token)
            .ConfigureAwait(false);
        CopilotClient? client = null;
        try
        {
            scope.StandardInput.Close();
            var output = ObserveReadinessAsync(scope.StandardOutput, ready);
            // Drain stderr without returning unmanaged CLI diagnostics or credentials.
            var error = DrainAsync(scope.StandardError);
            int port = await ready.Task.WaitAsync(deadline.Token).ConfigureAwait(false);
            client = new CopilotClient(
                new CopilotClientOptions
                {
                    Mode = CopilotClientMode.Empty,
                    Connection = RuntimeConnection.ForUri(
                        $"http://127.0.0.1:{port.ToString(CultureInfo.InvariantCulture)}",
                        secret
                    ),
                }
            );
            await client.StartAsync(deadline.Token).WaitAsync(deadline.Token).ConfigureAwait(false);
            var status = await client
                .GetStatusAsync(deadline.Token)
                .WaitAsync(deadline.Token)
                .ConfigureAwait(false);
            if (string.IsNullOrWhiteSpace(status.Version))
            {
                throw Unavailable("The owned Copilot runtime did not report its version.");
            }

            return new Runtime(run, scope, client, status.Version, Task.WhenAll(output, error));
        }
        catch
        {
            await scope.DisposeAsync().ConfigureAwait(false);
            if (client is not null)
            {
                await DisposeClientAsync(client).ConfigureAwait(false);
            }

            throw;
        }
    }

    private static async Task ObserveReadinessAsync(
        StreamReader output,
        TaskCompletionSource<int> ready
    )
    {
        try
        {
            while (await output.ReadLineAsync().ConfigureAwait(false) is { } line)
            {
                Match listener = ListeningPort().Match(line);
                if (
                    listener.Success
                    && int.TryParse(
                        listener.Groups[1].Value,
                        NumberStyles.None,
                        CultureInfo.InvariantCulture,
                        out int port
                    )
                    && port is > 0 and <= 65535
                )
                {
                    ready.TrySetResult(port);
                }
            }
        }
        catch (IOException) { }
        finally
        {
            ready.TrySetException(
                Unavailable("Copilot exited before publishing its loopback listener.")
            );
        }
    }

    private static async Task DrainAsync(StreamReader stream)
    {
        try
        {
            await stream.BaseStream.CopyToAsync(Stream.Null).ConfigureAwait(false);
        }
        catch (IOException) { }
    }

    private static async Task DisposeClientAsync(CopilotClient client)
    {
        try
        {
            // Scope exit owns teardown. A disconnected RPC transport cannot
            // delay controller settlement or supply usage evidence.
            await client
                .DisposeAsync()
                .AsTask()
                .WaitAsync(TimeSpan.FromSeconds(2))
                .ConfigureAwait(false);
        }
        catch (Exception) { }
    }

    private static CancellationTokenSource Deadline(int seconds, CancellationToken token)
    {
        var deadline = CancellationTokenSource.CreateLinkedTokenSource(token);
        deadline.CancelAfter(TimeSpan.FromSeconds(seconds));
        return deadline;
    }

    private static RunError Unavailable(string reason) => new("native_unavailable", reason);

    [GeneratedRegex(
        @"\blistening on port ([0-9]+)\b",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant
    )]
    private static partial Regex ListeningPort();

    private sealed class Runtime(
        RunContext run,
        ScopedProcess scope,
        CopilotClient client,
        string version,
        Task pipes
    ) : IPeerRuntime
    {
        public string Identity { get; } = SdkIdentity();
        public string Version => version;

        public async Task<IPeerSession> OpenAsync(
            string peer,
            string? savedSession,
            CancellationToken cancellationToken
        )
        {
            using var deadline = Deadline(20, cancellationToken);
            RecoveryBoundary? original = null;
            long? expectedBaseline = 0;
            if (savedSession is not null)
            {
                var saved = run.Store.Read(db =>
                    (
                        Identity: db.Text(
                            """
                            SELECT sdk_identity FROM session_meters WHERE session_id=$1 AND peer=$2
                            """,
                            savedSession,
                            peer
                        ),
                        Execution: db.Text(
                            "SELECT exec_state FROM session_meters WHERE session_id=$1 AND peer=$2",
                            savedSession,
                            peer
                        ),
                        Baseline: db.Number(
                            """
                            SELECT cumulative_nano_aiu FROM session_meters WHERE session_id=$1
                            AND peer=$2
                            """,
                            savedSession,
                            peer
                        ),
                        Dispatch: db.Meta("native_dispatch:" + savedSession),
                        Receipt: db.Meta("native_terminal:" + savedSession)
                    )
                );
                if (saved.Identity != Identity)
                {
                    throw Unavailable(
                        "The saved Copilot session belongs to a different SDK artifact."
                    );
                }

                expectedBaseline = saved.Execution == "Idle" ? saved.Baseline : null;
                var entry = await client
                    .GetSessionMetadataAsync(savedSession, deadline.Token)
                    .WaitAsync(deadline.Token)
                    .ConfigureAwait(false);
                if (entry is null)
                {
                    throw new RunError(
                        "session_load_failed",
                        "The original Copilot session no longer exists."
                    );
                }

                if (saved.Execution is "Running" or "Unmeasured" && saved.Dispatch is { } dispatch)
                {
                    var receipt = saved.Receipt is { } evidence
                        ? JsonSerializer.Deserialize<TerminalReceipt>(evidence, Wire.Json)
                        : null;
                    if (
                        receipt is { NanoAiu: >= 0 }
                        && receipt.ClientId == dispatch
                        && !string.IsNullOrWhiteSpace(receipt.MessageId)
                        && receipt.IdleId != Guid.Empty
                    )
                    {
                        original = new RecoveryBoundary(receipt.NanoAiu);
                    }
                    else if (
                        await HasOriginalTerminalAsync(
                                dispatch,
                                (cursor, token) =>
                                    client.Rpc.Sessions.ReadPersistedEventsAsync(
                                        savedSession,
                                        cursor,
                                        max: 200,
                                        direction: EventsReadDirection.Forward,
                                        cancellationToken: token
                                    ),
                                deadline.Token
                            )
                            .ConfigureAwait(false)
                    )
                    {
                        original = new RecoveryBoundary(0);
                    }
                }
            }

            var session = new PeerSession(
                run,
                peer,
                savedSession ?? Guid.NewGuid().ToString("D"),
                savedSession is null,
                original
            );
            await session.OpenAsync(client, deadline.Token).ConfigureAwait(false);
            if (
                expectedBaseline is long baseline
                && await session.ReadSettledAsync(deadline.Token).ConfigureAwait(false) != baseline
            )
            {
                throw Unavailable("Copilot did not confirm its idle cumulative baseline.");
            }

            return session;
        }

        public async ValueTask DisposeAsync()
        {
            await scope.DisposeAsync().ConfigureAwait(false);
            await DisposeClientAsync(client).ConfigureAwait(false);
            try
            {
                await pipes.WaitAsync(TimeSpan.FromSeconds(2)).ConfigureAwait(false);
            }
            catch (Exception)
            {
                // Pipe activity is diagnostic. Scope termination is proved by the OS.
            }
        }

        private static string SdkIdentity()
        {
            Assembly sdk = typeof(CopilotClient).Assembly;
            string version =
                sdk.GetCustomAttribute<AssemblyInformationalVersionAttribute>()
                    ?.InformationalVersion
                ?? throw Unavailable("The Copilot SDK identity is unavailable.");
            return $"sdk:{version}:{sdk.ManifestModule.ModuleVersionId:D}";
        }
    }
}

#pragma warning restore GHCP001
