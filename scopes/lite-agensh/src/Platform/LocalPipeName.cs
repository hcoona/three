using System.ComponentModel;
using System.Runtime.InteropServices;
using System.Text;
using Microsoft.Win32.SafeHandles;

namespace LiteAgensh;

// Keep the same .NET socket leaf, even when the directory needs a short
// spelling. The server owns one spelling across accepts and through unlink.
internal sealed partial class LocalPipeName : IDisposable
{
    private const string UnixPrefix = "CoreFxPipe_";
    private const int LinuxPathCapacity = 108;
    private const int PathOnly = 0x200000; // Linux O_PATH
    private const int CloseOnExec = 0x80000; // Linux O_CLOEXEC
    private readonly SafeFileHandle? directory;

    private LocalPipeName(string stem, int suffixBytes)
    {
        Name = stem;
        if (!OperatingSystem.IsLinux())
            return;

        // GetTempPath includes a final slash. Reserve the terminating NUL.
        // Socket cleanup also uses GetFullPath, which can change the directory
        // for paths containing a symbolic link followed by "..".
        var temp = Path.GetTempPath();
        var leafBytes = UnixPrefix.Length + Encoding.UTF8.GetByteCount(stem) + suffixBytes;
        if (
            Encoding.UTF8.GetByteCount(temp) < LinuxPathCapacity - leafBytes
            && temp == Path.GetFullPath(temp)
        )
            return;

        int fd = Open(temp, PathOnly | CloseOnExec);
        if (fd < 0)
            throw new IOException(
                "Cannot open the local pipe directory.",
                new Win32Exception(Marshal.GetLastPInvokeError())
            );
        directory = new SafeFileHandle(fd, ownsHandle: true);
        var alias = FormattableString.Invariant($"/proc/self/fd/{fd}");
        if (!Directory.Exists(alias))
        {
            directory.Dispose();
            throw new IOException("Local pipe addressing requires access to /proc/self/fd.");
        }
        Name = $"{alias}/{UnixPrefix}{stem}";
    }

    internal string Name { get; }

    internal static LocalPipeName Coordinator(RunContext run) => new("lite-agensh-" + run.Id, 0);

    internal static LocalPipeName Child(string id) => new(id, "-i".Length);

    public void Dispose() => directory?.Dispose();

    [LibraryImport(
        "libc",
        EntryPoint = "open",
        SetLastError = true,
        StringMarshalling = StringMarshalling.Utf8
    )]
    private static partial int Open(string path, int flags);
}
