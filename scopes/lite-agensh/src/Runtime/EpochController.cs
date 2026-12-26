using System.Text.Json.Nodes;

namespace LiteAgensh;

internal interface IPeerRuntimeFactory
{
    Task<IPeerRuntime> StartAsync(RunContext run, CancellationToken token);
}

internal interface IPeerRuntime : IAsyncDisposable
{
    string Identity { get; }
    string Version { get; }
    Task<IPeerSession> OpenAsync(string peer, string? savedSession, CancellationToken token);
}

internal interface IPeerSession
{
    string Id { get; }
    Task<long?> ReadSettledAsync(CancellationToken token);
    Task BindAsync(long channel, CancellationToken token);
    Task<long?> TurnAsync(string prompt, CancellationToken token);
    Task<long?> AbortAsync(CancellationToken token);
}

internal sealed class EpochController(
    RunContext run,
    IPeerRuntimeFactory runtimes,
    IVerificationRunnerFactory runners
)
{
    private static readonly TimeSpan PollInterval = TimeSpan.FromMilliseconds(100);
    private readonly EpochState state = new(run);
    private readonly WorkspaceIntegrator integrator = new(
        run,
        new GitWorkspace(run.Config.RepositoryPath),
        runners
    );

    private sealed record Attachment(IPeerSession Session, long Channel);

    private sealed record Active(EpochState.Turn Turn, Task<long?> Result);

    private sealed class Peer(string name, int index)
    {
        internal readonly string Name = name;
        internal readonly int Index = index;
        internal Task<Attachment?>? Opening;
        internal Attachment? Bound;
        internal Active? Active;
        internal long NextWake;
        internal long ExaminedThrough = -1;
    }

    internal async Task RunAsync(CancellationToken token)
    {
        using var ownership = run.AcquireController();
        await EffectScopes.RecoverAsync(run, token).ConfigureAwait(false);
        integrator.Reconcile();
        await using var forwarder = new CoordinatorPipe(run);
        var epoch = state.Activate();
        using var lifetime = new CancellationTokenSource();
        var peers = run.Config.PeerIds.Select((name, index) => new Peer(name, index)).ToList();
        var started = run.Now;
        IPeerRuntime? runtime = null;
        Task<IPeerRuntime>? startup = null;
        Task? evaluation = null;
        long lastProposal = 0;
        bool fault = false;
        try
        {
            var serving = forwarder.Start();
            // Only outstanding activities keep a draining epoch alive. Probe the stop
            // boundary during host/session startup just as during normal execution.
            while (true)
            {
                if (serving.IsCompleted)
                    await serving.ConfigureAwait(false);
                bool busy = evaluation != null || peers.Any(p => p.Active != null);
                var observation = state.Observe(busy, token.IsCancellationRequested);
                if (observation.Phase == "Settling")
                    break;
                startup ??= runtimes.StartAsync(run, lifetime.Token);
                if (runtime == null && startup.IsCompleted)
                {
                    runtime = await startup.ConfigureAwait(false);
                    run.Store.Write(db => db.SetMeta("native_version", runtime.Version));
                }
                if (evaluation?.IsCompleted == true)
                {
                    await evaluation.ConfigureAwait(false);
                    evaluation = null;
                }
                if (runtime != null)
                {
                    foreach (var peer in peers)
                    {
                        if (peer.Opening?.IsCompleted == true)
                        {
                            peer.Bound = await peer.Opening.ConfigureAwait(false);
                            peer.Opening = null;
                        }
                        if (peer.Active is { Result.IsCompleted: true } active)
                        {
                            await FinishAsync(peer, active).ConfigureAwait(false);
                            peer.Active = null;
                            peer.ExaminedThrough = -1;
                            peer.NextWake = run.Now + (long)run.Config.IdleWakeSeconds * 1000;
                        }
                    }
                    if (
                        observation.Phase == "Open"
                        && run.Store.Read(db => EpochState.Current(db).Phase) == "Open"
                    )
                    {
                        long high = run.Store.Read(db =>
                            db.Number("SELECT max(seq) FROM causal_log")
                        );
                        foreach (var peer in peers)
                        {
                            if (
                                peer.Bound == null
                                && peer.Opening == null
                                && (
                                    state.Previous(peer.Name).Execution == "Unmeasured"
                                    || run.Now - started
                                        >= (long)peer.Index
                                            * run.Config.WorkerStartIntervalSeconds
                                            * 1000
                                )
                            )
                                peer.Opening = AttachAsync(runtime, peer.Name, lifetime.Token);
                            if (
                                peer.Bound is { } bound
                                && peer.Active == null
                                && (peer.ExaminedThrough != high || run.Now >= peer.NextWake)
                            )
                            {
                                peer.ExaminedThrough = high;
                                if (
                                    state.Begin(
                                        peer.Name,
                                        bound.Session.Id,
                                        bound.Channel,
                                        run.Now >= peer.NextWake
                                    ) is
                                    { } turn
                                )
                                    peer.Active = new Active(
                                        turn,
                                        SendAsync(bound.Session, turn.Prompt, lifetime.Token)
                                    );
                            }
                        }
                        if (evaluation == null)
                        {
                            long next = run.Store.Read(db =>
                                db.Number(
                                    """
                                    SELECT id FROM proposals WHERE requested=1 AND status='open'
                                    ORDER BY (id<=$1),id LIMIT 1
                                    """,
                                    lastProposal
                                )
                            );
                            if (next > 0)
                            {
                                lastProposal = next;
                                evaluation = integrator.EvaluateAsync(epoch, next, lifetime.Token);
                            }
                        }
                    }
                }
                var pending = new List<Task> { serving };
                if (runtime == null)
                    pending.Add(startup);
                if (evaluation != null)
                    pending.Add(evaluation);
                foreach (var p in peers)
                {
                    if (p.Opening != null)
                        pending.Add(p.Opening);
                    if (p.Active != null)
                        pending.Add(p.Active.Result);
                }
                pending.Add(Task.Delay(PollInterval, CancellationToken.None));
                await Task.WhenAny(pending).ConfigureAwait(false);
            }
        }
        catch (Exception error) when (error is not OutOfMemoryException)
        {
            fault = true;
            run.Store.Write(db =>
            {
                db.SetMeta("last_fault", error.Message);
                EpochState.Stop(db, "FaultedClosed");
            });
        }
        finally
        {
            await lifetime.CancelAsync().ConfigureAwait(false);
            // Cancel the provider operation, then obtain the original terminal usage while the host
            // is alive.
            await Task.WhenAll(
                    peers
                        .Where(p => p.Active != null)
                        .Select(p => FinishAsync(p, p.Active!, aborting: true))
                )
                .ConfigureAwait(false);
            foreach (var opening in peers.Select(p => p.Opening).OfType<Task<Attachment?>>())
            {
                try
                {
                    await opening
                        .WaitAsync(TimeSpan.FromSeconds(10), CancellationToken.None)
                        .ConfigureAwait(false);
                }
                catch (OperationCanceledException) { }
                catch (Exception error)
                {
                    fault = true;
                    run.Store.Write(db => db.SetMeta("last_fault", error.Message));
                }
            }
            if (evaluation != null)
            {
                try
                {
                    await evaluation.ConfigureAwait(false);
                }
                catch (OperationCanceledException) { }
                catch (Exception error)
                {
                    fault = true;
                    run.Store.Write(db => db.SetMeta("last_fault", error.Message));
                }
            }
            if (startup != null && runtime == null)
            {
                try
                {
                    runtime = await startup
                        .WaitAsync(TimeSpan.FromSeconds(35), CancellationToken.None)
                        .ConfigureAwait(false);
                }
                catch (OperationCanceledException) { }
                catch (Exception error)
                {
                    fault = true;
                    run.Store.Write(db => db.SetMeta("last_fault", error.Message));
                }
            }
            if (runtime != null)
                await runtime.DisposeAsync().ConfigureAwait(false);
            try
            {
                await forwarder.StopAsync().ConfigureAwait(false);
            }
            catch (Exception error) when (error is not OutOfMemoryException)
            {
                fault = true;
                run.Store.Write(db => db.SetMeta("last_fault", error.Message));
            }
            integrator.Reconcile();
            state.Settle(fault);
        }
    }

    private async Task<Attachment?> AttachAsync(
        IPeerRuntime runtime,
        string peer,
        CancellationToken token
    )
    {
        var saved = state.Previous(peer);
        if (saved.Id != null && saved.Identity != runtime.Identity)
            throw new RunError(
                "sdk_identity",
                "The saved SDK identity differs from the active SDK."
            );
        bool fresh = saved.Id == null;
        IPeerSession session;
        try
        {
            session = await runtime.OpenAsync(peer, saved.Id, token).ConfigureAwait(false);
        }
        catch (RunError error)
            when (error.Code == "session_load_failed"
                && saved.Id != null
                && saved.Execution == "Idle"
            )
        {
            fresh = true;
            session = await runtime.OpenAsync(peer, null, token).ConfigureAwait(false);
        }
        if (!fresh && session.Id != saved.Id)
            throw new RunError("sdk_identity", "Cold resume returned a different session.");
        var reading =
            saved.Execution == "Unmeasured"
                ? await session.ReadSettledAsync(token).ConfigureAwait(false)
                : null;
        token.ThrowIfCancellationRequested();
        var channel = state.Reserve(peer, session.Id, runtime.Identity, saved, reading, fresh);
        if (channel == null)
            return null;
        await session.BindAsync(channel.Value, token).ConfigureAwait(false);
        if (
            run.Store.Read(db =>
                db.Text("SELECT state FROM effect_scopes WHERE scope_id=$1", "channel:" + peer)
            ) != "Active"
        )
            throw new RunError("registration", "The reserved helper failed to register.");
        return new(session, channel.Value);
    }

    private static async Task<long?> SendAsync(
        IPeerSession session,
        string prompt,
        CancellationToken token
    ) => await session.TurnAsync(prompt, token).ConfigureAwait(false);

    private async Task FinishAsync(Peer peer, Active active, bool aborting = false)
    {
        bool acknowledged = false;
        long? reading = null;
        string? fault = null;
        if (!aborting)
        {
            try
            {
                reading = await active.Result.ConfigureAwait(false);
                acknowledged = reading.HasValue;
            }
            catch (Exception error) when (error is OperationCanceledException or TimeoutException)
            { }
            catch (Exception error)
            {
                fault = error.Message;
            }
        }
        if (!acknowledged)
        {
            using var wait = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            try
            {
                reading = await peer.Bound!.Session.AbortAsync(wait.Token)
                    .WaitAsync(wait.Token)
                    .ConfigureAwait(false);
            }
            catch (Exception)
            {
                reading = null;
            }
        }
        state.Complete(peer.Name, active.Turn, reading, acknowledged, fault);
    }

    internal async Task<JsonObject> PreflightAsync(CancellationToken token)
    {
        using var ownership = run.AcquireController();
        await EffectScopes.RecoverAsync(run, token).ConfigureAwait(false);
        run.Store.Read(db =>
        {
            EpochState.RequireUsable(db);
            var current = EpochState.Current(db);
            if (
                db.Meta("final_verdict") != "Unverified"
                || !(current.Phase == "Idle" || current is { Phase: "Quiescent", Reason: "Paused" })
            )
                throw new RunError("unavailable", "Preflight requires an idle or paused run.");
            return true;
        });
        new GitWorkspace(run.Config.RepositoryPath).ValidateWorkspace(run);
        var status = run.Status();
        await using var host = await runtimes.StartAsync(run, token).ConfigureAwait(false);
        var ids = new HashSet<string>(StringComparer.Ordinal);
        foreach (var peer in run.Config.PeerIds)
        {
            var session = await host.OpenAsync(peer, null, token).ConfigureAwait(false);
            if (
                !ids.Add(session.Id)
                || await session.ReadSettledAsync(token).ConfigureAwait(false) != 0
            )
                throw new RunError(
                    "preflight",
                    "Expected a separate, unused session for each peer."
                );
        }
        return new()
        {
            ["runtimeVersion"] = host.Version,
            ["sdkIdentity"] = host.Identity,
            ["targetOid"] = status["targetOid"]?.DeepClone(),
        };
    }

    internal async Task<JsonObject> FinalizeAsync(CancellationToken token)
    {
        using var ownership = run.AcquireController();
        await EffectScopes.RecoverAsync(run, token).ConfigureAwait(false);
        integrator.Reconcile();
        var current = run.Store.Read(EpochState.Current);
        if (current.Phase is "Open" or "Draining" or "Settling")
        {
            run.Store.Write(db => EpochState.Stop(db, "FaultedClosed"));
            state.Settle(forceFault: true);
        }
        return await integrator.FinalizeAsync(current.Epoch, token).ConfigureAwait(false);
    }
}
