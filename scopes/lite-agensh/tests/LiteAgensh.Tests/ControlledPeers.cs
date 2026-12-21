using System.Collections.Concurrent;

namespace LiteAgensh.Tests;

internal sealed class ControlledPeers(Func<string, string?, ControlledPeer> open)
    : IPeerRuntimeFactory
{
    public ConcurrentQueue<(string Peer, string? SavedSession)> Opened { get; } = new();

    public Task<IPeerRuntime> StartAsync(RunContext run, CancellationToken token)
    {
        run.Store.Write(db =>
            db.Execute(
                """
                INSERT INTO effect_scopes(scope_id, kind, state)
                VALUES('runtime', 'runtime', 'Active')
                ON CONFLICT(scope_id) DO UPDATE SET state = 'Active'
                """
            )
        );
        return Task.FromResult<IPeerRuntime>(new Runtime(this, run));
    }

    private sealed class Runtime(ControlledPeers factory, RunContext run) : IPeerRuntime
    {
        public string Identity => "fixture-sdk";

        public string Version => "fixture-runtime";

        public Task<IPeerSession> OpenAsync(
            string peer,
            string? savedSession,
            CancellationToken token
        )
        {
            factory.Opened.Enqueue((peer, savedSession));
            var session = factory.CreateSession(peer, savedSession);
            // The controlled runtime has no process group. Record its helper boundary
            // after the production reservation and preserve the same scope hierarchy.
            session.Register = channel =>
                run.Store.Write(db =>
                {
                    if (
                        db.Number(
                            "SELECT COUNT(*) FROM peers WHERE peer = $1 AND chan_token = $2",
                            peer,
                            channel
                        ) != 1
                    )
                    {
                        throw new InvalidOperationException(
                            "The peer has no matching reservation."
                        );
                    }

                    db.Execute(
                        """
                        INSERT INTO effect_scopes(scope_id, parent_id, kind, state)
                        VALUES($1, 'runtime', 'channel', 'Active')
                        ON CONFLICT(scope_id) DO UPDATE SET state = 'Active'
                        """,
                        $"channel:{peer}"
                    );
                });
            return Task.FromResult<IPeerSession>(session);
        }

        public ValueTask DisposeAsync()
        {
            run.Store.Write(db =>
                db.Execute(
                    """
                    UPDATE effect_scopes SET state = 'Stopped'
                    WHERE scope_id = 'runtime' OR parent_id = 'runtime'
                    """
                )
            );
            return ValueTask.CompletedTask;
        }
    }

    private ControlledPeer CreateSession(string peer, string? savedSession) =>
        open(peer, savedSession);
}

internal sealed class ControlledPeer(string id, long? settled = 0, long? aborted = 0) : IPeerSession
{
    public string Id => id;

    public Action<long>? Register { get; set; }

    public TaskCompletionSource<long> Bound { get; } =
        new(TaskCreationOptions.RunContinuationsAsynchronously);

    public TaskCompletionSource<string> Started { get; } =
        new(TaskCreationOptions.RunContinuationsAsynchronously);

    public TaskCompletionSource<long?> Completion { get; } =
        new(TaskCreationOptions.RunContinuationsAsynchronously);

    public TaskCompletionSource<string> FollowUp { get; } =
        new(TaskCreationOptions.RunContinuationsAsynchronously);

    private TaskCompletionSource<long?> FollowUpCompletion { get; } =
        new(TaskCreationOptions.RunContinuationsAsynchronously);

    public Task<long?> ReadSettledAsync(CancellationToken token) => Task.FromResult(settled);

    public Task BindAsync(long channel, CancellationToken token)
    {
        Register!(channel);
        Bound.SetResult(channel);
        return Task.CompletedTask;
    }

    public Task<long?> TurnAsync(string prompt, CancellationToken token)
    {
        if (Started.TrySetResult(prompt))
        {
            return Completion.Task.WaitAsync(token);
        }

        FollowUp.SetResult(prompt);
        return FollowUpCompletion.Task.WaitAsync(token);
    }

    public Task<long?> AbortAsync(CancellationToken token)
    {
        Completion.TrySetCanceled(CancellationToken.None);
        FollowUpCompletion.TrySetCanceled(CancellationToken.None);
        return Task.FromResult(aborted);
    }
}

internal sealed class NoChecks : IVerificationRunnerFactory
{
    public Task<IVerificationRunner> StartAsync(
        long epoch,
        string workingDirectory,
        CancellationToken token
    ) => throw new InvalidOperationException("This scenario configured no checks.");
}
