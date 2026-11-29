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
    private static async Task<bool> HasOriginalTerminalAsync(
        CopilotClient client,
        string sessionId,
        string dispatch,
        CancellationToken token
    )
    {
        // Query the original, pinned journal before resume can modify it.
        // Ephemeral idle events may not be present. A turn-end or usage
        // record by itself does not prove that work stopped.
        string? cursor = null;
        string? message = null;
        Guid previous = Guid.Empty;
        var cursors = new HashSet<string>(StringComparer.Ordinal);
        var tools = new HashSet<string>(StringComparer.Ordinal);
        string? compaction = null;
        bool response = false;
        bool terminal = false;
        try
        {
            do
            {
                var page = await client
                    .Rpc.Sessions.ReadPersistedEventsAsync(
                        sessionId,
                        cursor,
                        max: 200,
                        direction: EventsReadDirection.Forward,
                        cancellationToken: token
                    )
                    .WaitAsync(token)
                    .ConfigureAwait(false);
                if (
                    page.CursorStatus != EventsCursorStatus.Ok
                    || (
                        page.HasMore
                        && (string.IsNullOrWhiteSpace(page.Cursor) || !cursors.Add(page.Cursor))
                    )
                )
                {
                    return false;
                }

                foreach (var update in page.Events)
                {
                    if (message is null)
                    {
                        if (
                            update is UserMessageEvent user
                            && string.IsNullOrEmpty(user.AgentId)
                            && user.Data.ClientTurnId == dispatch
                            && user.Checkpoint != true
                            && user.Ephemeral != true
                            && !string.IsNullOrWhiteSpace(user.Data.MessageId)
                            && user.Id != Guid.Empty
                        )
                        {
                            message = user.Data.MessageId;
                            previous = user.Id;
                        }

                        continue;
                    }

                    if (
                        !terminal
                        && (
                            update.Id == Guid.Empty
                            || update.ParentId != previous
                            || update.Checkpoint == true
                            || update.Ephemeral == true
                        )
                    )
                    {
                        return false;
                    }

                    previous = update.Id;
                    switch (update)
                    {
                        case UserMessageEvent
                        or SessionErrorEvent
                        or SessionResumeEvent when !terminal:
                            return false;
                        case UserMessageEvent
                        or AssistantUsageEvent
                        or AssistantTurnStartEvent
                        or AssistantTurnEndEvent
                        or AssistantMessageEvent
                        or ToolExecutionStartEvent
                        or ToolExecutionCompleteEvent
                        or SessionCompactionStartEvent
                        or SessionCompactionCompleteEvent when terminal:
                            return false;
                        case ToolExecutionStartEvent start when !tools.Add(start.Data.ToolCallId):
                        case ToolExecutionCompleteEvent complete
                            when !tools.Remove(complete.Data.ToolCallId):
                            return false;
                        case SessionCompactionStartEvent start:
                            if (compaction is not null)
                            {
                                return false;
                            }

                            compaction = start.Data.CompactionAttemptId;
                            break;
                        case SessionCompactionCompleteEvent complete:
                            if (
                                compaction is null
                                || compaction != complete.Data.CompactionAttemptId
                                || !complete.Data.Success
                            )
                            {
                                return false;
                            }

                            compaction = null;
                            break;
                        case AssistantMessageEvent assistant
                            when string.IsNullOrEmpty(assistant.AgentId)
                                && string.IsNullOrEmpty(assistant.Data.ParentToolCallId)
                                && assistant.Data.OriginatingMessageId == message:
                            response = true;
                            break;
                        case SessionIdleEvent idle when string.IsNullOrEmpty(idle.AgentId):
                            if (
                                terminal
                                || idle.Checkpoint == true
                                || idle.Ephemeral == true
                                || idle.Id == Guid.Empty
                                || idle.Data.Mode == SessionMode.Autopilot
                                || tools.Count != 0
                                || compaction is not null
                                || (!response && idle.Data.Aborted != true)
                            )
                            {
                                return false;
                            }

                            terminal = true;
                            break;
                    }
                }

                cursor = page.HasMore ? page.Cursor : null;
            } while (cursor is not null);
        }
        catch (Exception) when (!token.IsCancellationRequested)
        {
            // Unsupported, missing or unreadable evidence does not qualify.
            return false;
        }

        return terminal;
    }

    private sealed record RecoveryBoundary(long MinimumNanoAiu);

    private sealed record TerminalReceipt(
        string ClientId,
        string MessageId,
        Guid IdleId,
        long NanoAiu
    );

    internal static long? ExactUsage(UsageGetMetricsResult metrics, bool fresh)
    {
        if (fresh)
        {
            return
                metrics.TotalUserRequests == 0
                && metrics.TotalNanoAiu is null or 0
                && (
                    metrics.AiCreditsStatus is null
                    || metrics.AiCreditsStatus == AiCreditsStatus.Complete
                )
                ? 0
                : null;
        }

        // A binary64 value above 2^53 - 1 has no unambiguous integral wire value.
        return
            metrics.AiCreditsStatus == AiCreditsStatus.Complete
            && metrics.TotalNanoAiu is >= 0 and <= 9_007_199_254_740_991d and var amount
            && Math.Truncate(amount) == amount
            ? (long)amount
            : null;
    }

    private static double NativeCap(decimal allowance)
    {
        // Floor exactly to the binary64 grid so the native cap cannot exceed
        // the configured decimal allowance through conversion rounding.
        Span<int> bits = stackalloc int[4];
        decimal.GetBits(allowance, bits);
        var numerator =
            ((BigInteger)unchecked((uint)bits[2]) << 64)
            | ((BigInteger)unchecked((uint)bits[1]) << 32)
            | unchecked((uint)bits[0]);
        var denominator = BigInteger.Pow(10, (bits[3] >> 16) & 0xff);
        int exponent = (int)(numerator.GetBitLength() - denominator.GetBitLength());
        if (
            exponent >= 0
                ? numerator < (denominator << exponent)
                : (numerator << -exponent) < denominator
        )
        {
            exponent--;
        }

        int shift = 52 - exponent;
        var significand =
            shift >= 0 ? (numerator << shift) / denominator : numerator / (denominator << -shift);
        return Math.ScaleB((double)significand, -shift);
    }
}

#pragma warning restore GHCP001
