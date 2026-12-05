using System.Buffers.Binary;
using System.Diagnostics;
using System.Globalization;
using System.IO.Pipes;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace DevCredentialBridge.Tests;

[TestClass]
public sealed class EntraProcessScenarios(TestContext testContext)
{
    [TestMethod]
    public Task CompleteSuccessDeliversOneEphemeralBearer() =>
        RunAsync(EntraProcessChild.Mode.Success, "success");

    [TestMethod]
    public Task CompleteSuccessWithExitTwoIsDiscarded() =>
        RunAsync(EntraProcessChild.Mode.UnconfirmedSuccess, "transport_failure");

    [TestMethod]
    [DataRow(false, DisplayName = "Standard output exceeds capture limit")]
    [DataRow(true, DisplayName = "Standard error exceeds capture limit")]
    public Task OverflowDiscardsTheResultAndStopsTheChild(bool standardError) =>
        RunAsync(
            standardError
                ? EntraProcessChild.Mode.StderrOverflow
                : EntraProcessChild.Mode.StdoutOverflow,
            "transport_failure"
        );

    [TestMethod]
    public Task StalledChildExhaustsTheWaitAndIsStopped() =>
        RunAsync(EntraProcessChild.Mode.Stall, "timeout");

    [TestMethod]
    public Task CallerCancellationDiscardsWrittenResultAndStopsTheChild() =>
        RunAsync(EntraProcessChild.Mode.Stall, "cancelled", cancelAfterWrite: true);

    private async Task RunAsync(
        EntraProcessChild.Mode mode,
        string expectedOutcome,
        bool cancelAfterWrite = false
    )
    {
        string hostName = OperatingSystem.IsWindows()
            ? "DevCredentialBridge.Tests.exe"
            : "DevCredentialBridge.Tests";
        string executable = Path.Combine(AppContext.BaseDirectory, hostName);
        string pipeName = EntraProcessChild.PipePrefix + Guid.NewGuid().ToString("N");

        // The path serves as an opaque fixture input and contains spaces. Nothing
        // reads or writes a profile file here.
        var binding = new EntraBinding(
            "example-team",
            EntraProcessChild.Account,
            EntraProcessChild.Tenant,
            Path.Combine(Path.GetTempPath(), "Synthetic Entra profiles", pipeName + ".json")
        );
        var configuration = new BridgeConfiguration(executable, [binding]);
        EntraResult? providerResult = null;
        var command = new GitCredentialCommand(
            () => configuration,
            async (path, target, token) =>
            {
                providerResult = await EntraProcess.AcquireAsync(path, target, token);
                return providerResult;
            }
        );

        using var cancellation = CancellationTokenSource.CreateLinkedTokenSource(
            testContext.CancellationToken
        );
        using var guard = CancellationTokenSource.CreateLinkedTokenSource(
            testContext.CancellationToken
        );
        guard.CancelAfter(TimeSpan.FromSeconds(45));
        using var request = new StringReader(
            "capability[]=authtype\nprotocol=https\nhost=dev.azure.com\n"
            + $"path=example-team/project/_git/repository\nusername={EntraProcessChild.Account}\n\n"
        );
        using var output = new StringWriter(CultureInfo.InvariantCulture);
        using var error = new StringWriter(CultureInfo.InvariantCulture);
        await using var control = new NamedPipeServerStream(
            pipeName, PipeDirection.InOut, 1, PipeTransmissionMode.Byte,
            PipeOptions.Asynchronous | PipeOptions.CurrentUserOnly
        );
        Task<int> pending = command.RunAsync("get", request, output, error, cancellation.Token);
        Process? child = null;
        try
        {
            await control.WaitForConnectionAsync(guard.Token);
            var id = new byte[sizeof(int)];
            await control.ReadExactlyAsync(id, guard.Token);
            child = Process.GetProcessById(BinaryPrimitives.ReadInt32LittleEndian(id));
            // Retain the launched process identity before the fixture can exit.
            _ = child.SafeHandle;
            await control.WriteAsync(new[] { (byte)mode }, guard.Token);
            if (mode == EntraProcessChild.Mode.Stall)
            {
                var acknowledgment = new byte[1];
                await control.ReadExactlyAsync(acknowledgment, guard.Token);
                Assert.AreEqual(EntraProcessChild.FrameWritten, acknowledgment[0]);
            }
            if (cancelAfterWrite)
            {
                await cancellation.CancelAsync();
            }

            Assert.AreEqual(0, await pending.WaitAsync(guard.Token));
            Assert.IsTrue(
                child.HasExited,
                "The helper returned while its provider process was still running."
            );
            Assert.IsNotNull(providerResult);
            Assert.AreEqual(expectedOutcome, providerResult.Outcome);

            if (expectedOutcome == "success")
            {
                Assert.AreEqual(0, child.ExitCode);
                Assert.AreEqual(
                    "capability[]=authtype\nauthtype=Bearer\n"
                        + $"credential={EntraProcessChild.Token}\n"
                        + "ephemeral=1\n\n",
                    output.ToString()
                );
                Assert.AreEqual("", error.ToString());
            }
            else
            {
                if (mode == EntraProcessChild.Mode.UnconfirmedSuccess)
                {
                    Assert.AreEqual(2, child.ExitCode);
                }
                Assert.IsNull(providerResult.AccessToken);
                Assert.AreEqual("", output.ToString());
                Assert.AreEqual(
                    cancelAfterWrite
                        ? ""
                        : $"Dev Credential Bridge: {expectedOutcome}{Environment.NewLine}",
                    error.ToString()
                );
            }
        }
        finally
        {
            // Fallback after checking product cleanup. It also owns the process
            // if an assertion fails before a stall is released.
            using (child)
            {
                await cancellation.CancelAsync();
                if (child is { HasExited: false })
                {
                    try
                    {
                        child.Kill();
                    }
                    catch (InvalidOperationException) when (child.HasExited) { }
                    await child.WaitForExitAsync().WaitAsync(TimeSpan.FromSeconds(5));
                }
                await pending.WaitAsync(TimeSpan.FromSeconds(5));
            }
        }
    }
}
