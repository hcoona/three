using System.Diagnostics;
using System.IO.Pipes;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;
using Microsoft.VisualStudio.TestTools.UnitTesting;
using Microsoft.Win32.SafeHandles;

namespace DevCredentialBridge.Python.Tests;

[TestClass]
[OSCondition(OperatingSystems.Windows)]
public sealed class PythonKeyringAppHostScenarios(TestContext testContext)
{
    private const string Feed =
        "https://pkgs.dev.azure.com/sample-org/_packaging/feed/pypi/simple/";
    private const string Account = "synthetic@example.test";
    private const string Tenant = "11111111-2222-3333-4444-555555555555";
    private const string Token = "synthetic-transport-token";
    private const string CredentialReply =
        "{\"username\":\"EntraToken\",\"password\":\"" + Token + "\"}\n";

    [TestMethod]
    [DataRow(false, DisplayName = "An open stdout pipe receives the credential frame")]
    [DataRow(true, DisplayName = "A closed stdout pipe yields a credential miss")]
    public async Task KeyringAppHostPreservesPipeDeliveryStatus(bool closeReader)
    {
        DirectoryInfo scratch = Directory.CreateTempSubdirectory();
        string pipe = "dcb-keyring-output-" + Guid.NewGuid().ToString("N");
        string profile = Path.Combine(scratch.FullName, pipe + ".json");
        using var guard = CreateGuard();
        await using var control = new NamedPipeServerStream(
            pipe, PipeDirection.Out, 1, PipeTransmissionMode.Byte,
            PipeOptions.Asynchronous | PipeOptions.CurrentUserOnly
        );
        try
        {
            using Process process = Start(WriteConfiguration(scratch, profile), outputHandle: null);
            try
            {
                Task<string> error = process.StandardError.ReadToEndAsync(guard.Token);
                await control.WaitForConnectionAsync(guard.Token);
                Assert.IsTrue(File.Exists(profile));

                Task<string>? output = null;
                if (closeReader)
                {
                    process.StandardOutput.Close();
                }
                else
                {
                    output = process.StandardOutput.ReadToEndAsync(guard.Token);
                }

                await control.WriteAsync("1"u8.ToArray(), guard.Token);
                await process.WaitForExitAsync(guard.Token);
                Assert.AreEqual(closeReader ? 1 : 0, process.ExitCode);
                Assert.AreEqual("", await error);
                if (output is not null)
                {
                    Assert.AreEqual(CredentialReply, await output);
                }
            }
            finally
            {
                await StopAsync(process);
            }
        }
        finally
        {
            scratch.Delete(recursive: true);
        }
    }

    [TestMethod]
    public async Task KeyringAppHostRefusesFileStdoutBeforeStartingProvider()
    {
        DirectoryInfo scratch = Directory.CreateTempSubdirectory();
        string profile = Path.Combine(scratch.FullName, "disk.json");
        string output = Path.Combine(scratch.FullName, "stdout");
        using var guard = CreateGuard();
        try
        {
            using SafeFileHandle handle = File.OpenHandle(
                output, FileMode.CreateNew, FileAccess.Write
            );
            using Process process = Start(WriteConfiguration(scratch, profile), handle);
            try
            {
                Task<string> error = process.StandardError.ReadToEndAsync(guard.Token);
                await process.WaitForExitAsync(guard.Token);
                Assert.AreEqual(1, process.ExitCode);
                Assert.AreEqual("", await error);
                Assert.AreEqual(0L, new FileInfo(output).Length);
                Assert.IsFalse(File.Exists(profile));
            }
            finally
            {
                await StopAsync(process);
            }
        }
        finally
        {
            scratch.Delete(recursive: true);
        }
    }

    internal static async Task<int> RunProviderAsync(string[] args)
    {
        if (args is not ["authenticate", "--protocol", "1", "--profile", var profile, ..])
        {
            return 2;
        }

        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(15));
        await File.WriteAllTextAsync(profile, "provider invoked", deadline.Token);
        if (!args.Contains("non-interactive-only", StringComparer.Ordinal))
        {
            return 2;
        }

        string pipe = Path.GetFileNameWithoutExtension(profile);
        if (pipe.StartsWith("dcb-keyring-output-", StringComparison.Ordinal))
        {
            await using var control = new NamedPipeClientStream(
                ".", pipe, PipeDirection.In, PipeOptions.Asynchronous | PipeOptions.CurrentUserOnly
            );
            await control.ConnectAsync(deadline.Token);
            await control.ReadExactlyAsync(new byte[1], deadline.Token);
        }

        string frame = JsonSerializer.Serialize(new
        {
            protocol = 1,
            outcome = "success",
            accessToken = Token,
            tokenType = "Bearer",
            expiresOn = DateTimeOffset.UtcNow.AddMinutes(10),
            accountEmail = Account,
            tenantId = Tenant,
            authority = $"https://login.microsoftonline.com/{Tenant}",
            scopes = new[] { EntraProtocol.AzureDevOpsScope },
            mechanism = "wam",
            interaction = "silent",
            warnings = Array.Empty<string>(),
        });
        await Console.OpenStandardOutput().WriteAsync(
            Encoding.UTF8.GetBytes(frame + "\n"), deadline.Token
        );
        return 0;
    }

    private static string WriteConfiguration(DirectoryInfo scratch, string profile)
    {
        string path = Path.Combine(scratch.FullName, "bridge.json");
        File.WriteAllBytes(path, JsonSerializer.SerializeToUtf8Bytes(new
        {
            version = 1,
            entraExecutable = Path.Combine(
                AppContext.BaseDirectory, "DevCredentialBridge.Keyring.Tests.exe"
            ),
            bindings = Array.Empty<object>(),
            pythonBindings = new[]
            {
                new { source = Feed, accountEmail = Account, tenantId = Tenant, profile },
            },
        }));
        return path;
    }

    private static Process Start(string config, SafeFileHandle? outputHandle)
    {
        if (RuntimeInformation.ProcessArchitecture != Architecture.X64)
        {
            Assert.Inconclusive("The keyring helper targets Windows x64.");
        }

        var start = new ProcessStartInfo(Path.Combine(AppContext.BaseDirectory, "keyring.exe"))
        {
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = outputHandle is null,
            StandardOutputHandle = outputHandle,
            RedirectStandardError = true,
        };
        start.Environment["DEV_CREDENTIAL_BRIDGE_CONFIG"] = config;
        start.Environment.Remove("DEV_CREDENTIAL_BRIDGE_PYTHON_ACCOUNT");
        foreach (string argument in new[] { "--mode=creds", "--output=json", "get", Feed })
        {
            start.ArgumentList.Add(argument);
        }

        return Process.Start(start)
            ?? throw new AssertFailedException("Could not start the keyring helper.");
    }

    private CancellationTokenSource CreateGuard()
    {
        var guard = CancellationTokenSource.CreateLinkedTokenSource(testContext.CancellationToken);
        guard.CancelAfter(TimeSpan.FromSeconds(20));
        return guard;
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
