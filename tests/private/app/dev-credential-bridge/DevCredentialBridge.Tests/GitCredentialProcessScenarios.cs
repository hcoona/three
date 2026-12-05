using System.Diagnostics;
using System.IO.Pipes;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace DevCredentialBridge.Tests;

[TestClass]
[OSCondition(OperatingSystems.Windows)]
public sealed class GitCredentialProcessScenarios(TestContext testContext)
{
    private const string Account = "synthetic@example.test";
    private const string Request =
        "capability[]=authtype\nprotocol=https\nhost=dev.azure.com\n"
        + "path=example-team/project/_git/repository\nusername=" + Account + "\n\n";
    private const string ProtocolError =
        "Dev Credential Bridge could not read local configuration or protocol data.\r\n";

    [TestMethod]
    public async Task CapabilityWritesExactBomlessAsciiWithLf()
    {
        using CancellationTokenSource guard = CreateGuard();
        string missingConfig = Path.Combine(
            Path.GetTempPath(),
            Guid.NewGuid().ToString("N") + ".json"
        );
        using Process process = Start("capability", missingConfig);
        try
        {
            Task<byte[]> stdout = CaptureAsync(process.StandardOutput.BaseStream, guard.Token);
            Task<string> stderr = process.StandardError.ReadToEndAsync(guard.Token);
            await process.WaitForExitAsync(guard.Token);

            Assert.AreEqual(0, process.ExitCode);
            CollectionAssert.AreEqual("version 0\ncapability authtype\n"u8.ToArray(), await stdout);
            Assert.AreEqual("", await stderr);
        }
        finally
        {
            await StopAsync(process);
        }
    }

    [TestMethod]
    [DataRow(false, DisplayName = "Reject invalid UTF-8")]
    [DataRow(true, DisplayName = "Reject UTF-16 with BOM")]
    public async Task InvalidPipeInputFailsWithOnlyAFixedDiagnostic(bool utf16)
    {
        DirectoryInfo config = Directory.CreateTempSubdirectory();
        using CancellationTokenSource guard = CreateGuard();
        try
        {
            using Process process = Start("get", WriteConfiguration(config, profile: null));
            try
            {
                byte[] invalid = utf16
                    ? Encoding.Unicode.GetPreamble()
                        .Concat(Encoding.Unicode.GetBytes(Request))
                        .ToArray()
                    : [(byte)0xff, .. Encoding.UTF8.GetBytes(Request)];
                Task<byte[]> stdout = CaptureAsync(process.StandardOutput.BaseStream, guard.Token);
                Task<string> stderr = process.StandardError.ReadToEndAsync(guard.Token);
                await process.StandardInput.BaseStream.WriteAsync(invalid, guard.Token);
                process.StandardInput.Close();
                await process.WaitForExitAsync(guard.Token);

                Assert.AreEqual(2, process.ExitCode);
                Assert.IsEmpty(await stdout);
                Assert.AreEqual(ProtocolError, await stderr);
            }
            finally
            {
                await StopAsync(process);
            }
        }
        finally
        {
            config.Delete(recursive: true);
        }
    }

    [TestMethod]
    [DataRow(false, DisplayName = "Credential delivered on open stdout while stdin stays open")]
    [DataRow(true, DisplayName = "Closed stdout after provider starts returns a sanitized failure")]
    public async Task CredentialDeliveryUsesTheOrdinaryGitAppHost(bool closeOutput)
    {
        DirectoryInfo config = Directory.CreateTempSubdirectory();
        using CancellationTokenSource guard = CreateGuard();
        string pipeName = EntraProcessChild.PipePrefix + Guid.NewGuid().ToString("N");
        await using var control = new NamedPipeServerStream(
            pipeName, PipeDirection.InOut, 1, PipeTransmissionMode.Byte,
            PipeOptions.Asynchronous | PipeOptions.CurrentUserOnly
        );
        try
        {
            using Process process = Start("get", WriteConfiguration(
                config, Path.Combine(config.FullName, pipeName + ".json")
            ));
            try
            {
                Task<string> stderr = process.StandardError.ReadToEndAsync(guard.Token);
                await process.StandardInput.BaseStream.WriteAsync(
                    Encoding.UTF8.GetBytes(Request),
                    guard.Token
                );
                await process.StandardInput.BaseStream.FlushAsync(guard.Token);
                await control.WaitForConnectionAsync(guard.Token);
                await control.ReadExactlyAsync(new byte[sizeof(int)], guard.Token);

                Task<byte[]>? stdout = null;
                if (closeOutput)
                {
                    process.StandardOutput.Close();
                }
                else
                {
                    stdout = CaptureAsync(process.StandardOutput.BaseStream, guard.Token);
                }

                await control.WriteAsync(
                    new[] { (byte)EntraProcessChild.Mode.Success },
                    guard.Token
                );
                await process.WaitForExitAsync(guard.Token);

                if (stdout is null)
                {
                    Assert.AreEqual(2, process.ExitCode);
                    Assert.AreEqual(ProtocolError, await stderr);
                }
                else
                {
                    Assert.AreEqual(0, process.ExitCode);
                    CollectionAssert.AreEqual(
                        Encoding.UTF8.GetBytes(
                            "capability[]=authtype\nauthtype=Bearer\n"
                            + $"credential={EntraProcessChild.Token}\nephemeral=1\n\n"
                        ),
                        await stdout
                    );
                    Assert.AreEqual("", await stderr);
                }
            }
            finally
            {
                await StopAsync(process);
            }
        }
        finally
        {
            config.Delete(recursive: true);
        }
    }

    private static string WriteConfiguration(DirectoryInfo directory, string? profile)
    {
        string path = Path.Combine(directory.FullName, "bridge.json");
        var bindings = profile is null ? [] : new[]
        {
            new
            {
                organization = "example-team",
                accountEmail = Account,
                tenantId = EntraProcessChild.Tenant,
                profile,
            },
        };
        File.WriteAllBytes(path, JsonSerializer.SerializeToUtf8Bytes(new
        {
            version = 1,
            entraExecutable = Path.Combine(
                AppContext.BaseDirectory,
                "DevCredentialBridge.Tests.exe"
            ),
            bindings,
        }));
        return path;
    }

    private static Process Start(string operation, string config)
    {
        if (RuntimeInformation.ProcessArchitecture != Architecture.X64)
        {
            Assert.Inconclusive("The Git helper targets Windows x64.");
        }

        var start = new ProcessStartInfo(
            Path.Combine(AppContext.BaseDirectory, "git-credential-devcred-bridge.exe")
        )
        {
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
        };
        start.ArgumentList.Add("--config");
        start.ArgumentList.Add(config);
        start.ArgumentList.Add(operation);
        return Process.Start(start)
            ?? throw new AssertFailedException("Could not start the Git helper.");
    }

    private CancellationTokenSource CreateGuard()
    {
        var guard = CancellationTokenSource.CreateLinkedTokenSource(testContext.CancellationToken);
        guard.CancelAfter(TimeSpan.FromSeconds(15));
        return guard;
    }

    private static async Task<byte[]> CaptureAsync(Stream stream, CancellationToken token)
    {
        using var capture = new MemoryStream();
        await stream.CopyToAsync(capture, token);
        return capture.ToArray();
    }

    private static async Task StopAsync(Process process)
    {
        if (!process.HasExited)
        {
            try
            {
                process.Kill(entireProcessTree: true);
            }
            catch (InvalidOperationException) when (process.HasExited) { }
            await process.WaitForExitAsync().WaitAsync(TimeSpan.FromSeconds(5));
        }
    }
}
