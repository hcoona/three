using System.Diagnostics;
using System.Globalization;

namespace LiteAgensh;

internal static class ProcessIdentity
{
    internal static string? BootId { get; } =
        OperatingSystem.IsLinux()
            ? File.ReadAllText("/proc/sys/kernel/random/boot_id").Trim()
            : null;

    internal static long StartTicks(Process process)
    {
        if (!OperatingSystem.IsLinux())
            return process.StartTime.ToUniversalTime().Ticks;

        // Field 22 is the kernel start tick since boot. The parenthesized
        // command name in field 2 can contain spaces and closing parentheses.
        string stat = File.ReadAllText($"/proc/{process.Id}/stat");
        int end = stat.LastIndexOf(')');
        if (end < 0)
            throw new InvalidDataException("Invalid kernel process record.");
        string[] fields = stat[(end + 1)..].Split(' ', StringSplitOptions.RemoveEmptyEntries);
        return long.Parse(fields[19], CultureInfo.InvariantCulture);
    }
}
