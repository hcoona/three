using PalLang;

namespace LiteAgensh;

// These operations are used at the durable transaction boundaries.
internal static class Transitions
{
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
}
