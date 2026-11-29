using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;

namespace LiteAgensh;

internal sealed partial class WindowsJob : IDisposable
{
    private readonly SafeFileHandle job = CreateJobObject(0, 0);

    internal WindowsJob()
    {
        try
        {
            var limits = new ExtendedLimits { Basic = new BasicLimits { Flags = 0x2000 } };
            if (
                job.IsInvalid
                || SetInformationJobObject(job, 9, in limits, Marshal.SizeOf<ExtendedLimits>()) == 0
            )
            {
                throw Error();
            }
        }
        catch
        {
            job.Dispose();
            throw;
        }
    }

    internal Process Start(ProcessStartInfo start)
    {
        // Atomic job enrollment also covers coordinator death inside CreateProcess.
        nint size = 0;
        _ = InitializeProcThreadAttributeList(0, 1, 0, ref size);
        if (size <= 0)
        {
            throw Error();
        }

        nint attributes = Marshal.AllocHGlobal(size);
        nint jobList = Marshal.AllocHGlobal(IntPtr.Size);
        try
        {
            if (InitializeProcThreadAttributeList(attributes, 1, 0, ref size) == 0)
            {
                throw Error();
            }

            try
            {
                Marshal.WriteIntPtr(jobList, job.DangerousGetHandle());
                if (
                    UpdateProcThreadAttribute(attributes, 0, 0x2000d, jobList, IntPtr.Size, 0, 0)
                    == 0
                )
                {
                    throw Error();
                }

                var startup = new StartupInfoEx
                {
                    Size = Marshal.SizeOf<StartupInfoEx>(),
                    Attributes = attributes,
                };
                string commandLine = string.Join(
                    ' ',
                    new[] { start.FileName }.Concat(start.ArgumentList).Select(Quote)
                );
                char[] command = (commandLine + '\0').ToCharArray();
                if (
                    CreateProcess(
                        start.FileName,
                        command,
                        0,
                        0,
                        0,
                        0x08080000,
                        0,
                        null,
                        in startup,
                        out var info
                    ) == 0
                )
                {
                    throw Error();
                }

                using var processHandle = new SafeFileHandle(info.Process, ownsHandle: true);
                using var threadHandle = new SafeFileHandle(info.Thread, ownsHandle: true);
                return Process.GetProcessById(info.ProcessId);
            }
            finally
            {
                DeleteProcThreadAttributeList(attributes);
                GC.KeepAlive(job);
            }
        }
        finally
        {
            Marshal.FreeHGlobal(jobList);
            Marshal.FreeHGlobal(attributes);
        }
    }

    internal bool IsEmpty
    {
        get
        {
            if (
                QueryInformationJobObject(job, 1, out var info, Marshal.SizeOf<Accounting>(), 0)
                == 0
            )
            {
                throw Error();
            }

            return info.ActiveProcesses == 0;
        }
    }

    internal void Terminate()
    {
        if (!IsEmpty && TerminateJobObject(job, 1) == 0)
        {
            throw Error();
        }
    }

    public void Dispose() => job.Dispose();

    private static Win32Exception Error() => new(Marshal.GetLastPInvokeError());

    private static string Quote(string argument)
    {
        var escaped = new System.Text.StringBuilder("\"");
        int slashes = 0;
        foreach (char character in argument)
        {
            if (character == '\\')
            {
                slashes++;
                continue;
            }

            escaped.Append('\\', character == '"' ? slashes * 2 + 1 : slashes);
            escaped.Append(character);
            slashes = 0;
        }

        return escaped.Append('\\', slashes * 2).Append('"').ToString();
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct BasicLimits
    {
        internal long PerProcessTime;
        internal long PerJobTime;
        internal uint Flags;
        internal nuint MinimumWorkingSet;
        internal nuint MaximumWorkingSet;
        internal uint ActiveProcessLimit;
        internal nuint Affinity;
        internal uint PriorityClass;
        internal uint SchedulingClass;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct ExtendedLimits
    {
        internal BasicLimits Basic;
        internal ulong ReadOperations;
        internal ulong WriteOperations;
        internal ulong OtherOperations;
        internal ulong ReadBytes;
        internal ulong WriteBytes;
        internal ulong OtherBytes;
        internal nuint ProcessMemoryLimit;
        internal nuint JobMemoryLimit;
        internal nuint PeakProcessMemory;
        internal nuint PeakJobMemory;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct Accounting
    {
        internal long UserTime;
        internal long KernelTime;
        internal long PeriodUserTime;
        internal long PeriodKernelTime;
        internal uint PageFaults;
        internal uint TotalProcesses;
        internal uint ActiveProcesses;
        internal uint TerminatedProcesses;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct StartupInfoEx
    {
        internal int Size;
        internal nint Reserved;
        internal nint Desktop;
        internal nint Title;
        internal uint X;
        internal uint Y;
        internal uint Width;
        internal uint Height;
        internal uint XChars;
        internal uint YChars;
        internal uint Fill;
        internal uint Flags;
        internal ushort Show;
        internal ushort ReservedSize;
        internal nint ReservedBytes;
        internal nint StandardInput;
        internal nint StandardOutput;
        internal nint StandardError;
        internal nint Attributes;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct ProcessInfo
    {
        internal nint Process;
        internal nint Thread;
        internal int ProcessId;
        internal uint ThreadId;
    }

    [LibraryImport("kernel32.dll", EntryPoint = "CreateJobObjectW", SetLastError = true)]
    private static partial SafeFileHandle CreateJobObject(nint security, nint name);

    [LibraryImport("kernel32.dll", SetLastError = true)]
    private static partial int SetInformationJobObject(
        SafeFileHandle job,
        int kind,
        in ExtendedLimits limits,
        int size
    );

    [LibraryImport("kernel32.dll", SetLastError = true)]
    private static partial int QueryInformationJobObject(
        SafeFileHandle job,
        int kind,
        out Accounting accounting,
        int size,
        nint returned
    );

    [LibraryImport("kernel32.dll", SetLastError = true)]
    private static partial int TerminateJobObject(SafeFileHandle job, uint code);

    [LibraryImport("kernel32.dll", SetLastError = true)]
    private static partial int InitializeProcThreadAttributeList(
        nint list,
        int count,
        int flags,
        ref nint size
    );

    [LibraryImport("kernel32.dll", SetLastError = true)]
    private static partial int UpdateProcThreadAttribute(
        nint list,
        uint flags,
        nuint key,
        nint value,
        nint size,
        nint previous,
        nint returned
    );

    [LibraryImport("kernel32.dll")]
    private static partial void DeleteProcThreadAttributeList(nint list);

    [LibraryImport(
        "kernel32.dll",
        EntryPoint = "CreateProcessW",
        StringMarshalling = StringMarshalling.Utf16,
        SetLastError = true
    )]
    private static unsafe partial int CreateProcessCore(
        string application,
        char* commandLine,
        nint processSecurity,
        nint threadSecurity,
        int inherit,
        uint flags,
        nint environment,
        string? directory,
        in StartupInfoEx startup,
        out ProcessInfo process
    );

    private static unsafe int CreateProcess(
        string application,
        char[] commandLine,
        nint processSecurity,
        nint threadSecurity,
        int inherit,
        uint flags,
        nint environment,
        string? directory,
        in StartupInfoEx startup,
        out ProcessInfo process
    )
    {
        fixed (char* buffer = commandLine)
        {
            return CreateProcessCore(
                application,
                buffer,
                processSecurity,
                threadSecurity,
                inherit,
                flags,
                environment,
                directory,
                in startup,
                out process
            );
        }
    }
}
