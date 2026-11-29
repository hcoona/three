using PalLang;

namespace LiteAgensh;

// These operations are used at the durable transaction boundaries.
internal static class Transitions
{
    [Ensures("Result == (active && expected > 0 && presented == expected)")]
    public static bool CanDeliver(bool active, long expected, long presented) =>
        active && presented == expected && presented > 0;

    [Ensures("Result <= 0")]
    [Ensures("channel > 0 || Result == channel")]
    [Ensures("channel <= 0 || Result == -channel")]
    public static long Fence(long channel) => channel > 0 ? -channel : channel;

    [Ensures("committed >= 0 || Result == -1")]
    [Ensures("committed < 0 || commit || Result == committed")]
    [Ensures("committed < 0 || !commit || pending < committed || Result == pending")]
    [Ensures("!commit || pending >= committed || Result == -1")]
    public static long DeliveredThrough(long committed, long pending, bool commit)
    {
        if (committed < 0 || (commit && pending < committed))
            return -1;
        return commit ? pending : committed;
    }

    [Requires("channel > -9223372036854775807L && channel < 9223372036854775807L")]
    [Ensures("Result > 0 && Result > channel && Result > -channel")]
    [Ensures("channel >= 0 || Result == 1 - channel")]
    [Ensures("channel < 0 || Result == channel + 1")]
    public static long Reserve(long channel) => channel < 0 ? 1 - channel : channel + 1;

    [Ensures("Result == -1 || (Result >= total && Result - total == reading - baseline)")]
    [Ensures(
        """
        total < 0 || baseline < 0 || reading < baseline
        || total > 9223372036854775807L - (reading - baseline)
        || Result == total + (reading - baseline)
        """
    )]
    [Ensures(
        """
        (total >= 0 && baseline >= 0 && reading >= baseline
        && total <= 9223372036854775807L - (reading - baseline)) || Result == -1
        """
    )]
    public static long Account(long total, long baseline, long reading)
    {
        if (total < 0 || baseline < 0 || reading < baseline)
            return -1;
        long delta = reading - baseline;
        if (total > 9223372036854775807L - delta)
            return -1;
        return total + delta;
    }

    [Ensures("Result == (checksPassed && scopesStopped && peersIdle && exact && cleanStop)")]
    public static bool CanPublishSuccess(
        bool checksPassed,
        bool scopesStopped,
        bool peersIdle,
        bool exact,
        bool cleanStop
    ) => cleanStop && exact && peersIdle && scopesStopped && checksPassed;

    [Ensures(
        """
        Result == (open && beforeDeadline && channelReady && costsKnown && used >= 0
        && used < limit)
        """
    )]
    public static bool CanDispatch(
        bool open,
        bool beforeDeadline,
        bool channelReady,
        bool costsKnown,
        long used,
        long limit
    ) => open && beforeDeadline && channelReady && costsKnown && used >= 0 && used < limit;

    [Ensures(
        """
        Result == (currentRequest && acceptsResult && (!reviewRequired || approved)
        && checksPassed && verifyStopped)
        """
    )]
    public static bool CanPrecommit(
        bool currentRequest,
        bool acceptsResult,
        bool reviewRequired,
        bool approved,
        bool checksPassed,
        bool verifyStopped
    ) =>
        currentRequest
        && acceptsResult
        && (!reviewRequired || approved)
        && checksPassed
        && verifyStopped;
}
