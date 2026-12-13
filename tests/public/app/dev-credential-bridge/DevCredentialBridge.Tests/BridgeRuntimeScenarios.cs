using System.IO.Pipes;
using Microsoft.VisualStudio.TestTools.UnitTesting;
using Microsoft.Win32.SafeHandles;

namespace DevCredentialBridge.Tests;

[TestClass]
public sealed class BridgeRuntimeScenarios
{
    [TestMethod]
    [DataRow(@"C:\Program Files\Entra\app.exe", "/mnt/c/Program Files/Entra/app.exe")]
    [DataRow("q:/tools/provider.EXE", "/mnt/q/tools/provider.EXE")]
    [DataRow(@"C:\..\other.exe", null)]
    [DataRow(@"C:\foo\.\provider.exe", null)]
    [DataRow(@"C:\foo\\provider.exe", null)]
    [DataRow(@"C:\app.exe:other.exe", null)]
    [DataRow(@"\\host\share\app.exe", null)]
    [DataRow("C:relative.exe", null)]
    [DataRow("/usr/bin/app.exe", null)]
    [DataRow("C:/app.dll", null)]
    public void OnlyDriveAbsoluteWindowsExecutablesMapToWsl(string path, string? expected)
    {
        Assert.AreEqual(expected, BridgeRuntime.WslExecutable(path));
    }

    [TestMethod]
    [OSCondition(OperatingSystems.Linux)]
    public async Task LinuxCredentialPipeDeliversAndFlushesBeforeTheReaderCloses()
    {
        using var reader = new AnonymousPipeServerStream(PipeDirection.In);
        using var descriptor = new SafeFileHandle(
            reader.ClientSafePipeHandle.DangerousGetHandle(), ownsHandle: false
        );
        using Stream output = BridgeRuntime.OpenCredentialPipe(descriptor);
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(5));
        byte[] frame = "fixture\n"u8.ToArray();
        await output.WriteAsync(frame, deadline.Token).AsTask().WaitAsync(deadline.Token);
        await output.FlushAsync(deadline.Token).WaitAsync(deadline.Token);
        byte[] observed = new byte[frame.Length];
        await reader.ReadExactlyAsync(observed, deadline.Token);
        CollectionAssert.AreEqual(frame, observed);
    }

    [TestMethod]
    [OSCondition(OperatingSystems.Linux)]
    public void LinuxCredentialPipeRefusesRegularFiles()
    {
        string path = Path.GetTempFileName();
        try
        {
            using var file = File.OpenHandle(path, FileMode.Open, FileAccess.Write);
            Assert.ThrowsExactly<IOException>(() => BridgeRuntime.OpenCredentialPipe(file));
            Assert.AreEqual(0L, new FileInfo(path).Length);
        }
        finally
        {
            File.Delete(path);
        }
    }
}
