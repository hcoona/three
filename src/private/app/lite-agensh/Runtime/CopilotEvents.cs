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
        private void Observe(SessionEvent update)
        {
            lock (gate)
            {
                var active = turn;
                switch (update)
                {
                    case SessionLimitsExhaustedRequestedEvent needLimit
                        when active is not null && !active.Terminal.Task.IsCompleted:
                        active.LimitRequest = needLimit.Data.RequestId;
                        active.Interrupted.TrySetResult("Copilot requested a limit increase.");
                        break;
                    case SessionErrorEvent error
                        when active is not null && !active.Terminal.Task.IsCompleted:
                        active.Interrupted.TrySetResult(
                            $"Copilot reported a session error ({error.Data.ErrorType})."
                        );
                        break;
                    case SessionErrorEvent
                    or SessionShutdownEvent
                    or SessionLimitsExhaustedRequestedEvent:
                        Invalidate("Copilot closed or faulted its session.");
                        break;
                    case SessionPermissionsChangedEvent permission
                        when permission.Data.Mode != PermissionMode.Manual:
                        Invalidate("Copilot changed its effective permission mode.");
                        break;
                    case SessionResumeEvent resume
                        when resume.Data.AlreadyInUse == true
                            || resume.Data.ContinuePendingWork == true:
                        Invalidate("Copilot resumed an active session or continued pending work.");
                        break;
                    case UserMessageEvent user:
                        if (
                            active is null
                            || user.AgentId is { Length: > 0 }
                            || user.Data.ClientTurnId != active.ClientId
                            || active.MessageId is not null
                            || string.IsNullOrWhiteSpace(user.Data.MessageId)
                        )
                        {
                            Invalidate("Copilot reported an unowned user message.");
                            break;
                        }

                        active.MessageId = user.Data.MessageId;
                        revision++;
                        break;
                    case ToolExecutionStartEvent start:
                        var server = start.Data.McpConfigServerName ?? start.Data.McpServerName;
                        bool allowedTool = !string.IsNullOrEmpty(server)
                            ? server == ServerName
                            : trusted
                                || WorktreeTools.Contains(
                                    start.Data.ToolName,
                                    StringComparer.Ordinal
                                );
                        if (
                            !ExpectWork(active)
                            || !active!.Tools.Add(start.Data.ToolCallId)
                            || !allowedTool
                        )
                        {
                            Invalidate("Copilot started an unexpected tool call.");
                        }

                        break;
                    case ToolExecutionCompleteEvent complete:
                        if (!ExpectWork(active) || !active!.Tools.Remove(complete.Data.ToolCallId))
                        {
                            Invalidate("Copilot completed an unexpected tool call.");
                        }

                        break;
                    case SessionCompactionStartEvent start:
                        if (!ExpectWork(active) || active!.Compaction is not null)
                        {
                            Invalidate("Copilot started unexpected compaction.");
                            break;
                        }

                        active.Compaction = start.Data.CompactionAttemptId;
                        break;
                    case SessionCompactionCompleteEvent complete:
                        if (
                            !ExpectWork(active)
                            || active!.Compaction is null
                            || complete.Data.CompactionAttemptId != active.Compaction
                            || !complete.Data.Success
                        )
                        {
                            Invalidate("Copilot could not settle compaction.");
                            break;
                        }

                        active.Compaction = null;
                        break;
                    case AssistantUsageEvent
                    or AssistantTurnStartEvent
                    or AssistantTurnEndEvent
                    or AssistantMessageEvent:
                        if (!ExpectWork(active))
                        {
                            Invalidate("Copilot reported work outside the active turn.");
                        }

                        break;
                    case SessionIdleEvent idle
                        when string.IsNullOrEmpty(idle.AgentId) && active?.MessageId is not null:
                        if (
                            active.Tools.Count != 0
                            || active.Compaction is not null
                            || !active.Terminal.TrySetResult(idle)
                        )
                        {
                            Invalidate("Copilot reported an invalid or duplicate turn end.");
                        }

                        revision++;
                        break;
                }
            }
        }

        private bool ExpectWork(ActiveTurn? active)
        {
            revision++;
            return active?.MessageId is not null && !active.Terminal.Task.IsCompleted;
        }

        private void Invalidate(string reason)
        {
            failure ??= reason;
            revision++;
            turn?.Interrupted.TrySetResult(failure);
        }

        private void RequireHealthy()
        {
            if (failure is { } reason)
            {
                throw Unavailable(reason);
            }
        }

        private sealed class ActiveTurn
        {
            internal string ClientId { get; } = Guid.NewGuid().ToString("N");
            internal Task<AssistantMessageEvent?> Send { get; set; } = null!;
            internal string? MessageId { get; set; }
            internal string? LimitRequest { get; set; }
            internal string? Compaction { get; set; }
            internal bool Aborting { get; set; }
            internal HashSet<string> Tools { get; } = new(StringComparer.Ordinal);
            internal TaskCompletionSource<SessionIdleEvent> Terminal { get; } =
                new(TaskCreationOptions.RunContinuationsAsynchronously);
            internal TaskCompletionSource<string> Interrupted { get; } =
                new(TaskCreationOptions.RunContinuationsAsynchronously);
        }
    }
}

#pragma warning restore GHCP001
