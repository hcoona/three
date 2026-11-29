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

internal sealed partial class CopilotRuntimeFactory
{
    private sealed partial class PeerSession
    {
        public async Task<long?> TurnAsync(string prompt, CancellationToken cancellationToken)
        {
            cancellationToken.ThrowIfCancellationRequested();
            ActiveTurn active;
            lock (gate)
            {
                RequireHealthy();
                if (boundChannel <= 0 || turn is not null)
                {
                    throw Unavailable("The peer has no settled channel for a new turn.");
                }

                active = new ActiveTurn();
                run.Store.Write(db =>
                {
                    if (
                        db.Text("SELECT phase FROM epochs ORDER BY epoch DESC LIMIT 1") != "Open"
                        || db.Number(
                            """
                            SELECT COUNT(*) FROM peers JOIN session_meters ON
                            session_id=saved_session_id
                            WHERE peers.peer=$1 AND saved_session_id=$2 AND chan_token=$3
                              AND turn_snap>=0 AND exec_state='Running'
                            """,
                            peer,
                            Id,
                            boundChannel
                        ) != 1
                        || db.Meta("native_dispatch:" + Id) is not null
                    )
                    {
                        throw Unavailable("Copilot has no fresh durable turn admission.");
                    }

                    db.SetMeta("native_dispatch:" + Id, active.ClientId);
                });
                turn = active;
                sent = true;
                active.Send = Session.SendAndWaitAsync(
                    new MessageOptions { Prompt = prompt, ClientTurnId = active.ClientId },
                    timeout: Timeout.InfiniteTimeSpan,
                    cancellationToken: CancellationToken.None
                );
                _ = active.Send.ContinueWith(
                    send => _ = send.Exception,
                    CancellationToken.None,
                    TaskContinuationOptions.OnlyOnFaulted
                        | TaskContinuationOptions.ExecuteSynchronously,
                    TaskScheduler.Default
                );
            }

            var response = await AwaitTurnAsync(active, active.Send, cancellationToken)
                .ConfigureAwait(false);
            var idle = await AwaitTurnAsync(active, active.Terminal.Task, cancellationToken)
                .ConfigureAwait(false);
            if (
                idle.Data.Aborted == true
                || idle.Data.Mode == SessionMode.Autopilot
                || !MatchesResponse(response, active.MessageId)
            )
            {
                throw Unavailable(
                    "Copilot did not report a completed response for the dispatched turn."
                );
            }

            using var deadline = Deadline(10, cancellationToken);
            return await ReadTerminalAsync(active, deadline.Token).ConfigureAwait(false);
        }

        private static bool MatchesResponse(AssistantMessageEvent? response, string? messageId) =>
            response is not null
            && string.IsNullOrEmpty(response.AgentId)
            && string.IsNullOrEmpty(response.Data.ParentToolCallId)
            && response.Data.OriginatingMessageId == messageId;

        private static async Task<T> AwaitTurnAsync<T>(
            ActiveTurn active,
            Task<T> wait,
            CancellationToken token
        )
        {
            var winner = await Task.WhenAny(wait, active.Interrupted.Task)
                .WaitAsync(token)
                .ConfigureAwait(false);
            if (winner == active.Interrupted.Task)
            {
                throw Unavailable(await active.Interrupted.Task.ConfigureAwait(false));
            }

            return await wait.ConfigureAwait(false);
        }

        public async Task<long?> AbortAsync(CancellationToken cancellationToken)
        {
            ActiveTurn? active;
            lock (gate)
            {
                active = turn;
                if (active is not null)
                {
                    active.Aborting = true;
                }
            }

            if (active is null)
            {
                return await ReadSettledAsync(cancellationToken).ConfigureAwait(false);
            }

            using var deadline = Deadline(8, cancellationToken);
            var token = deadline.Token;
            try
            {
                if (active.LimitRequest is { } request)
                {
                    await Session
                        .Rpc.Ui.HandlePendingSessionLimitsExhaustedAsync(
                            request,
                            new UISessionLimitsExhaustedResponse
                            {
                                Action = UISessionLimitsExhaustedResponseAction.Cancel,
                            },
                            token
                        )
                        .WaitAsync(token)
                        .ConfigureAwait(false);
                }

                var result = await Session
                    .Rpc.AbortAsync(cancellationToken: token)
                    .WaitAsync(token)
                    .ConfigureAwait(false);
                var idle = await active.Terminal.Task.WaitAsync(token).ConfigureAwait(false);
                if (
                    idle.Data.Mode == SessionMode.Autopilot
                    || (!result.Success && idle.Data.Aborted == true)
                )
                {
                    return null;
                }

                try
                {
                    var response = await active.Send.WaitAsync(token).ConfigureAwait(false);
                    if (idle.Data.Aborted != true && !MatchesResponse(response, active.MessageId))
                    {
                        return null;
                    }
                }
                catch (InvalidOperationException) when (idle.Data.Aborted == true && result.Success)
                {
                    // The SDK faults an aborted request after its event boundary.
                }

                return await ReadTerminalAsync(active, token).ConfigureAwait(false);
            }
            catch (Exception) when (!cancellationToken.IsCancellationRequested)
            {
                return null;
            }
        }

        public async Task<long?> ReadSettledAsync(CancellationToken cancellationToken)
        {
            // The reopened session is idle even if a crashed predecessor
            // left unobserved spend. Require original-turn terminal evidence.
            if (
                !created
                && original is null
                && run.Store.Read(db =>
                    db.Text(
                        "SELECT exec_state FROM session_meters WHERE session_id=$1 AND peer=$2",
                        Id,
                        peer
                    )
                ) != "Idle"
            )
            {
                return null;
            }

            using var deadline = Deadline(10, cancellationToken);
            var reading = await ReadTerminalAsync(null, deadline.Token).ConfigureAwait(false);
            return original is not null && reading < original.MinimumNanoAiu ? null : reading;
        }

        private async Task<long?> ReadTerminalAsync(ActiveTurn? completed, CancellationToken token)
        {
            long before;
            lock (gate)
            {
                if (
                    failure is not null
                    || turn != completed
                    || (
                        completed is not null
                        && (
                            !completed.Terminal.Task.IsCompletedSuccessfully
                            || completed.Tools.Count != 0
                        )
                    )
                )
                {
                    return null;
                }

                before = revision;
            }

            if (!await IsIdleAsync(token).ConfigureAwait(false))
            {
                return null;
            }

            var metrics = await Session
                .Rpc.Usage.GetMetricsAsync(token)
                .WaitAsync(token)
                .ConfigureAwait(false);
            if (!await IsIdleAsync(token).ConfigureAwait(false))
            {
                return null;
            }

            lock (gate)
            {
                if (failure is not null || revision != before || turn != completed)
                {
                    return null;
                }

                long? value = ExactUsage(metrics, fresh: created && !sent);
                if (value is null || value < lastReading)
                {
                    return null;
                }

                if (completed is not null)
                {
                    var receipt = new TerminalReceipt(
                        completed.ClientId,
                        completed.MessageId!,
                        completed.Terminal.Task.Result.Id,
                        value.Value
                    );
                    if (receipt.IdleId == Guid.Empty)
                    {
                        return null;
                    }

                    run.Store.Write(db =>
                    {
                        if (
                            db.Meta("native_dispatch:" + Id) != completed.ClientId
                            || db.Text(
                                """
                                SELECT exec_state FROM session_meters WHERE session_id=$1
                                AND peer=$2
                                """,
                                Id,
                                peer
                            ) != "Running"
                        )
                        {
                            throw Unavailable(
                                "The turn changed before Copilot reported terminal accounting."
                            );
                        }

                        db.SetMeta(
                            "native_terminal:" + Id,
                            JsonSerializer.Serialize(receipt, Wire.Json)
                        );
                    });
                }

                lastReading = value;
                turn = null;
                return value;
            }
        }

        private async Task<bool> IsIdleAsync(CancellationToken token)
        {
            var active = await Session
                .Rpc.Metadata.ActivityAsync(token)
                .WaitAsync(token)
                .ConfigureAwait(false);
            var loop = await Session
                .Rpc.Metadata.IsProcessingAsync(token)
                .WaitAsync(token)
                .ConfigureAwait(false);
            var queued = await Session
                .Rpc.Queue.PendingItemsAsync(token)
                .WaitAsync(token)
                .ConfigureAwait(false);
            var tools = await Session
                .Rpc.Tools.ListPendingRequestsAsync(token)
                .WaitAsync(token)
                .ConfigureAwait(false);
            var prompts = await Session
                .Rpc.Permissions.PendingRequestsAsync(token)
                .WaitAsync(token)
                .ConfigureAwait(false);
            return !active.HasActiveWork
                && !loop.Processing
                && queued.Items.Count == 0
                && queued.SteeringMessages.Count == 0
                && queued.InFlightSteeringCount.GetValueOrDefault() == 0
                && tools.Items.Count == 0
                && prompts.Items.Count == 0;
        }

        private Task<PermissionDecision> DecidePermissionAsync(
            PermissionRequest request,
            PermissionInvocation invocation
        )
        {
            lock (gate)
            {
                bool approve =
                    boundChannel > 0
                    && turn is { Aborting: false } active
                    && !active.Terminal.Task.IsCompleted
                    && failure is null
                    && request.ManagedApprovalRequired != true
                    && (
                        request is PermissionRequestMcp { ServerName: ServerName }
                        || (
                            trusted
                            && request
                                is PermissionRequestShell
                                    or PermissionRequestRead
                                    or PermissionRequestWrite
                                    or PermissionRequestUrl
                        )
                    )
                    && run.Store.Read(db =>
                        db.Number(
                            """
                            SELECT COUNT(*) FROM peers
                            WHERE peer=$1 AND saved_session_id=$2 AND chan_token=$3 AND turn_snap>=0
                              AND (SELECT phase FROM epochs ORDER BY epoch DESC LIMIT 1) IN ('Open',
                              'Draining')
                            """,
                            peer,
                            Id,
                            boundChannel
                        )
                    ) == 1;
                return Task.FromResult<PermissionDecision>(
                    approve
                        ? new PermissionDecisionApproveOnce { ApprovedInteractively = false }
                        : new PermissionDecisionReject()
                );
            }
        }
    }
}

#pragma warning restore GHCP001
