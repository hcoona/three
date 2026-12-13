using System.IO.Pipes;
using System.Reflection.PortableExecutable;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;

namespace DevCredentialBridge;

internal static class BridgeRuntime
{
    internal const string Requirement =
        "Dev Credential Bridge requires Windows x64 or WSL 2 x64 with Windows interop.";

    internal static bool IsSupported =>
        RuntimeInformation.ProcessArchitecture == Architecture.X64
        && (OperatingSystem.IsWindows() || (OperatingSystem.IsLinux() && HasWslInterop()));

    internal static Stream OpenCredentialPipe(SafeFileHandle stdout)
    {
        // Validate the descriptor before acquisition. On Linux a redirected
        // stdout is a file descriptor, not a managed pipe endpoint. Write
        // through FileStream so a cancellable write cannot stall on flush.
        var handle = new SafePipeHandle(stdout.DangerousGetHandle(), ownsHandle: false);
        var pipe = new AnonymousPipeClientStream(PipeDirection.Out, handle);
        if (OperatingSystem.IsWindows())
        {
            return pipe;
        }

        pipe.Dispose();
        return new FileStream(stdout, FileAccess.Write, bufferSize: 1);
    }

    private static bool HasWslInterop()
    {
        try
        {
            return File.ReadAllText("/proc/sys/kernel/osrelease")
                .Contains("WSL2", StringComparison.OrdinalIgnoreCase)
                && File.ReadLines("/proc/sys/fs/binfmt_misc/WSLInterop").FirstOrDefault()
                    == "enabled";
        }
        catch (Exception exception) when (exception is IOException or UnauthorizedAccessException)
        {
            return false;
        }
    }

    // Version 1 uses Windows drive paths for both inputs. Only the executable
    // is opened by Linux. The CLI opens the original profile on Windows.
    internal static string? WslExecutable(string path)
    {
        if (!BridgeConfiguration.IsWindowsPath(path)
            || !path.EndsWith(".exe", StringComparison.OrdinalIgnoreCase))
        {
            return null;
        }

        string relative = path[3..].Replace('\\', '/');
        if (relative.Contains(':')
            || relative.Split('/').Any(segment => segment is "" or "." or ".."))
        {
            return null;
        }

        return $"/mnt/{char.ToLowerInvariant(path[0])}/{relative}";
    }

    internal static bool IsWindowsExecutable(string path)
    {
        try
        {
            using FileStream file = File.OpenRead(path);
            using var image = new PEReader(file);
            const Characteristics mask = Characteristics.ExecutableImage | Characteristics.Dll;
            return image.PEHeaders.PEHeader is not null
                && (image.PEHeaders.CoffHeader.Characteristics & mask)
                    == Characteristics.ExecutableImage;
        }
        catch (Exception exception) when (
            exception is IOException or UnauthorizedAccessException or BadImageFormatException
        )
        {
            return false;
        }
    }
}
