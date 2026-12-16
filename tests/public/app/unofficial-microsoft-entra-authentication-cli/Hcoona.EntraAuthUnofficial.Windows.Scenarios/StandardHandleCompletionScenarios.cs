using System.Runtime.InteropServices;
using Microsoft.VisualStudio.TestTools.UnitTesting;
using Microsoft.Win32.SafeHandles;

namespace Hcoona.EntraAuthUnofficial.Windows.Scenarios;

[TestClass]
public sealed partial class StandardHandleCompletionScenarios
{
    private const uint GenericReadWrite = 0xC0000000;
    private const uint OpenExisting = 3;
    private const uint FileFlagOverlapped = 0x40000000;

    [TestMethod]
    [DataRow(true)]
    [DataRow(false)]
    public void OverlappedIoKeepsCompletionOnItsOwnEvent(bool write)
    {
        var path = Path.GetTempFileName();
        try
        {
            File.WriteAllBytes(path, [10, 20, 30]);
            // Open directly so no managed asynchronous stream ever binds this file to a port.
            using (
                var file = CreateFileW(
                    path, GenericReadWrite, 0, 0, OpenExisting, FileFlagOverlapped, 0
                )
            )
            {
                Assert.IsFalse(file.IsInvalid);
                Assert.IsTrue(file.IsAsync);
                using var port = CreateIoCompletionPort(file, 0, 1, 1);
                Assert.IsFalse(port.IsInvalid);
                Assert.AreNotEqual(0, SetFilePointerEx(file, 1, out _, 0));
                if (write)
                {
                    Assert.IsTrue(WindowsStandardHandles.Write(file, [40, 50]));
                    Assert.AreNotEqual(0, SetFilePointerEx(file, 0, out var position, 1));
                    Assert.AreEqual(3L, position);
                }
                else
                {
                    var buffer = new byte[2];
                    var result = WindowsStandardHandles.Discard(
                        file, true, buffer, 2, out var count
                    );
                    Assert.AreEqual(0, result);
                    Assert.AreEqual(2u, count);
                    CollectionAssert.AreEqual(new byte[] { 10, 20 }, buffer);
                }
                var dequeued = GetQueuedCompletionStatus(port, out _, out _, out var packet, 0);
                var error = Marshal.GetLastPInvokeError();
                Assert.AreEqual(0, dequeued);
                Assert.AreEqual(nint.Zero, packet);
                Assert.AreEqual(258, error, "An empty port must report WAIT_TIMEOUT.");
            }
            CollectionAssert.AreEqual(
                write ? new byte[] { 10, 40, 50 } : new byte[] { 10, 20, 30 },
                File.ReadAllBytes(path)
            );
        }
        finally
        {
            File.Delete(path);
        }
    }

    [LibraryImport(
        "kernel32.dll",
        StringMarshalling = StringMarshalling.Utf16,
        SetLastError = true
    )]
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    private static partial SafeFileHandle CreateFileW(string path, uint access, uint share,
        nint security, uint disposition, uint flags, nint template);

    [LibraryImport("kernel32.dll", SetLastError = true)]
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    private static partial SafeFileHandle CreateIoCompletionPort(SafeFileHandle file,
        nint existingPort, nuint key, uint concurrency);

    [LibraryImport("kernel32.dll", SetLastError = true)]
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    private static partial int GetQueuedCompletionStatus(SafeFileHandle port, out uint bytes,
        out nuint key, out nint packet, uint wait);

    [LibraryImport("kernel32.dll", SetLastError = true)]
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    private static partial int SetFilePointerEx(SafeFileHandle file, long distance,
        out long position, uint origin);
}
