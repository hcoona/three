using System.Diagnostics;
using System.IO.Pipes;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace LiteAgensh;

internal static class EffectScopes
{
    internal static async Task<ScopedProcess> LaunchAsync(
        RunContext run,
        string kind,
        ProcessStartInfo start,
        CancellationToken cancellationToken
    )
    {
        if (kind is not ("runtime" or "verify"))
        {
            throw new ArgumentOutOfRangeException(nameof(kind));
        }

        GitWorkspace.ClearRepositoryOverrides(start);
        var request = LaunchRequest.From(start);
        cancellationToken.ThrowIfCancellationRequested();
        var child = new ScopedProcess();
        try
        {
            run.Store.Write(db =>
            {
                if (
                    db.Text("SELECT state FROM effect_scopes WHERE scope_id=$1", kind)
                    is "Active"
                        or "Ambiguous"
                )
                {
                    throw Unsettled(kind);
                }

                db.Execute(
                    """
                    INSERT INTO effect_scopes(scope_id, parent_id, kind, pid, start_ticks, state)
                    VALUES($1, NULL, $1, NULL, NULL, 'Ambiguous')
                    ON CONFLICT(scope_id) DO UPDATE SET pid=NULL, start_ticks=NULL, boot_id=NULL,
                    state='Ambiguous'
                    """,
                    kind
                );
            });

            try
            {
                await child
                    .StartAsync(
                        request,
                        (pid, ticks) =>
                            run.Store.Write(db =>
                                db.Execute(
                                    """
                                    UPDATE effect_scopes SET pid=$2, start_ticks=$3, boot_id=$4,
                                    state='Active'
                                    WHERE scope_id=$1 AND state='Ambiguous'
                                    """,
                                    kind,
                                    pid,
                                    ticks,
                                    ProcessIdentity.BootId
                                )
                            ),
                        cancellationToken
                    )
                    .ConfigureAwait(false);
            }
            catch
            {
                if (!child.CreationUncertain)
                {
                    if (child.Pid != 0)
                    {
                        await child.StopAsync().ConfigureAwait(false);
                    }

                    await MarkStoppedAsync(run, kind, CancellationToken.None).ConfigureAwait(false);
                }

                throw;
            }

            child.OnStopped = () => MarkStoppedAsync(run, kind, CancellationToken.None);
            return child;
        }
        catch
        {
            child.Release();
            throw;
        }
    }

    internal static Task RecoverAsync(
        RunContext run,
        CancellationToken cancellationToken = default
    ) => RecoverCoreAsync(run, cancellationToken);

    private static async Task RecoverCoreAsync(RunContext run, CancellationToken cancellationToken)
    {
        foreach (string kind in new[] { "runtime", "verify" })
        {
            var scope = run
                .Store.Read(db =>
                    db.Rows(
                        """
                        SELECT pid, start_ticks, boot_id FROM effect_scopes WHERE scope_id=$1
                        AND state<>'Stopped'
                        """,
                        kind
                    )
                )
                .SingleOrDefault();
            if (scope is null)
            {
                continue;
            }

            if (scope["pid"] is null || scope["start_ticks"] is null)
            {
                throw Unsettled(kind);
            }

            int pid = checked((int)scope["pid"]!.GetValue<long>());
            long ticks = scope["start_ticks"]!.GetValue<long>();
            if (pid <= 1 || pid == Environment.ProcessId || ticks <= 0)
            {
                throw Unsettled(kind);
            }

            using var wait = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
            wait.CancelAfter(TimeSpan.FromSeconds(5));
            var boot = scope.Str("boot_id");
            bool previousBoot = boot != null && boot != ProcessIdentity.BootId;

            try
            {
                // Only the creating coordinator may terminate its owned process group.
                // A later process cannot establish ownership of a reused group number.
                while (
                    !previousBoot
                    && (
                        IsAlive(pid, ticks)
                        || (!OperatingSystem.IsWindows() && !PosixScope.IsEmpty(pid))
                    )
                )
                {
                    await Task.Delay(25, wait.Token).ConfigureAwait(false);
                }

                await MarkStoppedAsync(run, kind, wait.Token).ConfigureAwait(false);
            }
            catch (OperationCanceledException) when (!cancellationToken.IsCancellationRequested)
            {
                throw Unsettled(kind);
            }
        }
    }

    internal static void RegisterChannel(RunContext run, string peer, long token)
    {
        using var self = Process.GetCurrentProcess();
        int pid = self.Id;
        long ticks = ProcessIdentity.StartTicks(self);
        string scope = "channel:" + peer;

        run.Store.Write(db =>
        {
            long root = db.Number(
                """
                SELECT COALESCE(MAX(pid), 0) FROM effect_scopes WHERE scope_id='runtime'
                AND state='Active'
                """
            );
            if (
                root <= 1
                || (!OperatingSystem.IsWindows() && !PosixScope.IsMember(pid, checked((int)root)))
                || db.Text("SELECT phase FROM epochs ORDER BY epoch DESC LIMIT 1") != "Open"
                || db.Text("SELECT state FROM effect_scopes WHERE scope_id=$1", scope)
                    is not (null or "Stopped")
                || db.Number(
                    "SELECT COUNT(*) FROM peers WHERE peer=$1 AND chan_token=$2",
                    peer,
                    token
                ) != 1
                || db.Number(
                    """
                    SELECT COUNT(*) FROM session_meters JOIN peers ON session_id=saved_session_id
                    WHERE peers.peer=$1 AND exec_state='Idle'
                    """,
                    peer
                ) != 1
                || token <= 0
            )
            {
                throw new RunError(
                    "fenced",
                    "The peer channel is not admitted by the running epoch."
                );
            }

            db.Execute(
                """
                INSERT INTO effect_scopes(scope_id, parent_id, kind, pid, start_ticks, boot_id,
                state)
                VALUES($1, 'runtime', 'channel', $2, $3, $4, 'Active')
                ON CONFLICT(scope_id) DO UPDATE SET pid=$2, start_ticks=$3, boot_id=$4,
                state='Active'
                """,
                scope,
                pid,
                ticks,
                ProcessIdentity.BootId
            );
        });
    }

    private static async Task MarkStoppedAsync(
        RunContext run,
        string kind,
        CancellationToken cancellationToken
    )
    {
        using var wait = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        wait.CancelAfter(TimeSpan.FromSeconds(5));
        try
        {
            while (
                !run.Store.Write(db =>
                {
                    List<JsonObject> children = db.Rows(
                        """
                        SELECT pid, start_ticks, boot_id FROM effect_scopes WHERE parent_id=$1
                        AND state<>'Stopped'
                        """,
                        kind
                    );
                    if (
                        children.Any(child =>
                            child["pid"] is not { } pid
                            || child["start_ticks"] is not { } ticks
                            || (
                                child.Str("boot_id") == null
                                || child.Str("boot_id") == ProcessIdentity.BootId
                            ) && IsAlive(checked((int)pid.GetValue<long>()), ticks.GetValue<long>())
                        )
                    )
                    {
                        return false;
                    }

                    db.Execute(
                        """
                        UPDATE effect_scopes SET state='Stopped', pid=NULL, start_ticks=NULL,
                        boot_id=NULL
                        WHERE parent_id=$1 AND state<>'Stopped'
                        """,
                        kind
                    );
                    db.Execute(
                        """
                        UPDATE effect_scopes SET state='Stopped', pid=NULL, start_ticks=NULL,
                        boot_id=NULL WHERE scope_id=$1
                        """,
                        kind
                    );
                    return true;
                })
            )
            {
                await Task.Delay(25, wait.Token).ConfigureAwait(false);
            }
        }
        catch (OperationCanceledException) when (!cancellationToken.IsCancellationRequested)
        {
            throw Unsettled(kind);
        }
    }

    private static bool IsAlive(int pid, long startTicks)
    {
        using var process = FindProcess(pid);
        if (process is null)
        {
            return false;
        }

        try
        {
            return !process.HasExited && ProcessIdentity.StartTicks(process) == startTicks;
        }
        catch (InvalidOperationException) when (process.HasExited)
        {
            return false;
        }
        catch (FileNotFoundException) when (process.HasExited)
        {
            return false;
        }
        catch (DirectoryNotFoundException) when (process.HasExited)
        {
            return false;
        }
    }

    private static Process? FindProcess(int pid)
    {
        try
        {
            return Process.GetProcessById(pid);
        }
        catch (ArgumentException)
        {
            return null;
        }
    }

    internal static RunError Unsettled(string scope) =>
        new("scope_unsettled", $"The {scope} effect scope has no conclusive exit evidence.");
}

internal sealed class ScopedProcess : IAsyncDisposable
{
    private readonly string endpoint = Guid.NewGuid().ToString("N");
    private readonly LocalPipeName pipes;
    private readonly NamedPipeServerStream stdin;
    private readonly NamedPipeServerStream stdout;
    private readonly NamedPipeServerStream stderr;
    private Process? process;
    private WindowsJob? job;
    private bool posixGroupReady;
    private bool stopped;

    internal ScopedProcess()
    {
        pipes = LocalPipeName.Child(endpoint);
        try
        {
            stdin = Server(pipes.Name + "-i", PipeDirection.Out);
            stdout = Server(pipes.Name + "-o", PipeDirection.In);
            stderr = Server(pipes.Name + "-e", PipeDirection.In);
            StandardInput = new StreamWriter(stdin, PlatformChild.Utf8);
            StandardOutput = new StreamReader(stdout, PlatformChild.Utf8, leaveOpen: true);
            StandardError = new StreamReader(stderr, PlatformChild.Utf8, leaveOpen: true);
        }
        catch
        {
            Release();
            throw;
        }
    }

    internal StreamWriter StandardInput { get; }
    internal StreamReader StandardOutput { get; }
    internal StreamReader StandardError { get; }
    internal int Pid => process?.Id ?? 0;
    internal long StartTicks { get; private set; }
    internal bool CreationUncertain { get; private set; }
    internal Func<Task>? OnStopped { get; set; }

    internal Task WaitForExitAsync(CancellationToken token) => process!.WaitForExitAsync(token);

    internal int ExitCode => process!.ExitCode;

    internal async Task StartAsync(
        LaunchRequest request,
        Action<int, long> register,
        CancellationToken token
    )
    {
        token.ThrowIfCancellationRequested();
        var start = PlatformChild.Self(PlatformChild.BootstrapArgument, endpoint);
        if (OperatingSystem.IsWindows())
        {
            job = new WindowsJob();
        }

        CreationUncertain = true;
        try
        {
            process = job is null ? Process.Start(start) : job.Start(start);
        }
        catch (System.ComponentModel.Win32Exception)
        {
            // Native creation failure guarantees there is no admitted child.
            CreationUncertain = false;
            throw;
        }

        if (process is null)
        {
            throw new InvalidOperationException("Process creation returned no root.");
        }

        CreationUncertain = false;
        // Keep the Windows process handle available even if it exits before the next wait.
        _ = process.Handle;
        StartTicks = ProcessIdentity.StartTicks(process);
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(token);
        deadline.CancelAfter(TimeSpan.FromSeconds(15));
        await Task.WhenAll(
                stdin.WaitForConnectionAsync(deadline.Token),
                stdout.WaitForConnectionAsync(deadline.Token),
                stderr.WaitForConnectionAsync(deadline.Token)
            )
            .ConfigureAwait(false);

        StandardInput.AutoFlush = true;
        var acknowledgement = new byte[1];
        await stdout.ReadExactlyAsync(acknowledgement, deadline.Token).ConfigureAwait(false);
        if (acknowledgement[0] != 1)
        {
            throw new InvalidDataException("Invalid root startup acknowledgement.");
        }

        if (!OperatingSystem.IsWindows())
        {
            if (!PosixScope.IsMember(Pid, Pid))
            {
                throw new InvalidOperationException(
                    "The process did not establish its own session."
                );
            }

            posixGroupReady = true;
        }

        register(Pid, StartTicks);
        await StandardInput
            .WriteLineAsync(JsonSerializer.Serialize(request).AsMemory(), deadline.Token)
            .ConfigureAwait(false);
        await stdout.ReadExactlyAsync(acknowledgement, deadline.Token).ConfigureAwait(false);
        if (acknowledgement[0] != 1)
        {
            throw new CommandLaunchException(
                await StandardError.ReadLineAsync(deadline.Token).ConfigureAwait(false)
                    ?? "Could not start the scoped command."
            );
        }
    }

    internal async Task StopAsync()
    {
        if (stopped)
        {
            return;
        }

        using var wait = new CancellationTokenSource(TimeSpan.FromSeconds(5));
        if (process is not null)
        {
            try
            {
                if (job is not null)
                {
                    job.Terminate();
                }
                else if (posixGroupReady)
                {
                    // Give the session leader time to reap children before
                    // SIGKILL removes it, even on hosts with a non-reaping PID 1.
                    using var grace = new CancellationTokenSource(TimeSpan.FromSeconds(1));
                    try
                    {
                        await PosixScope
                            .ClearDescendantsAsync(Pid, grace.Token)
                            .ConfigureAwait(false);
                    }
                    catch (OperationCanceledException) when (grace.IsCancellationRequested) { }

                    PosixScope.Terminate(Pid);
                }
                else if (!process.HasExited)
                {
                    process.Kill();
                }

                await process.WaitForExitAsync(wait.Token).ConfigureAwait(false);
                while (job is not null ? !job.IsEmpty : posixGroupReady && !PosixScope.IsEmpty(Pid))
                {
                    await Task.Delay(25, wait.Token).ConfigureAwait(false);
                }
            }
            catch (OperationCanceledException)
            {
                throw EffectScopes.Unsettled("process");
            }
        }

        if (OnStopped is not null)
        {
            await OnStopped().ConfigureAwait(false);
        }

        stopped = true;
    }

    internal void Release()
    {
        // Closing the job first also terminates any process left by a failed stop.
        // Partial construction may leave streams null. Release the address last.
        using (pipes)
        using (stderr)
        using (stdout)
        using (stdin)
        using (process)
        {
            job?.Dispose();
        }
    }

    public async ValueTask DisposeAsync()
    {
        try
        {
            await StopAsync().ConfigureAwait(false);
        }
        finally
        {
            Release();
        }
    }

    private static NamedPipeServerStream Server(string name, PipeDirection direction) =>
        new(
            name,
            direction,
            1,
            PipeTransmissionMode.Byte,
            PipeOptions.Asynchronous | PipeOptions.CurrentUserOnly
        );
}
