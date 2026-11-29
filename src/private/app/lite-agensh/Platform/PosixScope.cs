using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;

namespace LiteAgensh;

internal static partial class PosixScope
{
    private const int NoProcess = 3;
    private const int NoChildren = 10;
    private const int Interrupted = 4;
    private const int KillSignal = 9;

    internal static void CreateSession()
    {
        if (SetSession() < 0)
        {
            throw new Win32Exception(Marshal.GetLastPInvokeError());
        }
    }

    internal static bool IsMember(int pid, int root)
    {
        int group = GetGroup(pid);
        if (group < 0 && Marshal.GetLastPInvokeError() != NoProcess)
        {
            throw new Win32Exception(Marshal.GetLastPInvokeError());
        }

        return group == root;
    }

    internal static bool IsEmpty(int pid)
    {
        if (Kill(-pid, 0) == 0)
        {
            return false;
        }

        var error = Marshal.GetLastPInvokeError();
        if (error != NoProcess)
        {
            throw new Win32Exception(error);
        }

        return true;
    }

    internal static void Terminate(int pid) => SignalKill(-pid);

    internal static void SetChildSubreaper()
    {
        if (Prctl(36, 1, 0, 0, 0) < 0)
        {
            throw new Win32Exception(Marshal.GetLastPInvokeError());
        }
    }

    internal static async Task ClearDescendantsAsync(int root, CancellationToken token)
    {
        // The runner is the only process allowed to survive between commands.
        // Use the session's original group, including reparented children.
        while (true)
        {
            token.ThrowIfCancellationRequested();
            bool childrenReaped =
                root != Environment.ProcessId || !OperatingSystem.IsLinux() || ReapChildren();
            var children = await GroupMembersAsync(root, token).ConfigureAwait(false);
            if (children.Count == 0 && childrenReaped)
            {
                return;
            }

            foreach (int child in children)
            {
                if (IsMember(child, root))
                {
                    SignalKill(child);
                }
            }

            await Task.Delay(25, token).ConfigureAwait(false);
        }
    }

    private static bool ReapChildren()
    {
        while (true)
        {
            int reaped = WaitPid(-1, out _, 1);
            if (reaped == 0)
            {
                return false;
            }

            if (reaped < 0)
            {
                int error = Marshal.GetLastPInvokeError();
                if (error == NoChildren)
                {
                    return true;
                }

                if (error != Interrupted)
                {
                    throw new Win32Exception(error);
                }
            }
        }
    }

    private static async Task<List<int>> GroupMembersAsync(int root, CancellationToken token)
    {
        if (OperatingSystem.IsLinux())
        {
            return Directory
                .EnumerateDirectories("/proc")
                .Select(Path.GetFileName)
                .Where(name => int.TryParse(name, out _))
                .Select(name => int.Parse(name!, System.Globalization.CultureInfo.InvariantCulture))
                .Where(pid => pid != root && IsMember(pid, root))
                .ToList();
        }

        var start = new ProcessStartInfo("/bin/ps")
        {
            RedirectStandardOutput = true,
            UseShellExecute = false,
        };
        start.Environment["LC_ALL"] = "C";
        start.ArgumentList.Add("-axo");
        start.ArgumentList.Add("pid=,pgid=");
        using var ps = Process.Start(start)
            ?? throw new InvalidOperationException("Could not enumerate process groups.");
        var result = new List<int>();
        while (await ps.StandardOutput.ReadLineAsync(token).ConfigureAwait(false) is { } line)
        {
            var fields = line.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);
            if (
                fields is [var pidField, var groupField]
                && int.TryParse(pidField, out var pid)
                && int.TryParse(groupField, out var group)
                && group == root
                && pid != root
                && pid != ps.Id
            )
            {
                result.Add(pid);
            }
        }

        await ps.WaitForExitAsync(token).ConfigureAwait(false);
        if (ps.ExitCode != 0)
        {
            throw new InvalidOperationException("Could not enumerate process groups.");
        }

        return result;
    }

    private static void SignalKill(int target)
    {
        if (Kill(target, KillSignal) != 0 && Marshal.GetLastPInvokeError() != NoProcess)
        {
            throw new Win32Exception(Marshal.GetLastPInvokeError());
        }
    }

    [LibraryImport("libc", EntryPoint = "prctl", SetLastError = true)]
    private static partial int Prctl(int option, nuint arg2, nuint arg3, nuint arg4, nuint arg5);

    [LibraryImport("libc", EntryPoint = "waitpid", SetLastError = true)]
    private static partial int WaitPid(int pid, out int status, int options);

    [LibraryImport("libc", EntryPoint = "setsid", SetLastError = true)]
    private static partial int SetSession();

    [LibraryImport("libc", EntryPoint = "getpgid", SetLastError = true)]
    private static partial int GetGroup(int pid);

    [LibraryImport("libc", EntryPoint = "kill", SetLastError = true)]
    private static partial int Kill(int pid, int signal);
}
