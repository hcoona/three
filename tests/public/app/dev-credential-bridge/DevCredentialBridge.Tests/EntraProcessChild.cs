using System.Buffers.Binary;
using System.ComponentModel;
using System.IO.Pipes;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;
using Microsoft.Win32.SafeHandles;

namespace DevCredentialBridge.Tests;

internal static class EntraProcessChild
{
    internal const string PipePrefix = "dcb-entra-test-";
    internal const string Account = "synthetic@example.test";
    internal const string Token = "synthetic-transport-token";
    internal const byte FrameWritten = 1;
    internal const string Tenant = "11111111-2222-3333-4444-555555555555";

    internal enum Mode : byte
    {
        Success,
        CommonWork,
        CommonPersonal,
        OrganizationsWork,
        UnconfirmedSuccess,
        StdoutOverflow,
        StderrOverflow,
        Stall,
    }

    internal static async Task<int> RunAsync(string[] args)
    {
        if (args is not ["authenticate", "--protocol", "1", "--profile", var profile, ..]
            || !Path.GetFileNameWithoutExtension(profile)
                .StartsWith(PipePrefix, StringComparison.Ordinal))
        {
            return 90;
        }

        string pipeName = Path.GetFileNameWithoutExtension(profile);
        using var guard = new CancellationTokenSource(TimeSpan.FromSeconds(55));
        CancellationToken token = guard.Token;
        await using var control = new NamedPipeClientStream(
            ".",
            pipeName,
            PipeDirection.InOut,
            PipeOptions.Asynchronous | PipeOptions.CurrentUserOnly
        );
        await control.ConnectAsync(token);

        var id = new byte[sizeof(int)];
        BinaryPrimitives.WriteInt32LittleEndian(id, Environment.ProcessId);
        await control.WriteAsync(id, token);

        // The parent opens a handle to this process before releasing it.
        var command = new byte[1];
        await control.ReadExactlyAsync(command, token);
        var mode = (Mode)command[0];

        if (mode == Mode.Success && OperatingSystem.IsWindows())
        {
            if (!args.Contains("--cancel-on-stdin-close", StringComparer.Ordinal))
            {
                return 93;
            }

            // Check the actual provider stdin at the completion gate. The control
            // pipe only releases the check and never supplies its outcome.
            if (!IsLifetimePipeOpen())
            {
                await Console.OpenStandardOutput().WriteAsync(
                    "{\"protocol\":1,\"outcome\":\"cancelled\",\"reason\":\"cancelled\"}\n"u8
                        .ToArray(),
                    token
                );
                return 1;
            }
        }

        string tenant = Tenant;
        if (mode is Mode.CommonWork or Mode.CommonPersonal or Mode.OrganizationsWork)
        {
            string selector = mode == Mode.OrganizationsWork ? "organizations" : "common";
            if (args is not [
                    "authenticate", "--protocol", "1", "--profile", _,
                    "--account-email", Account, "--tenant", var requested,
                    "--scope", EntraProtocol.AzureDevOpsScope,
                    "--interaction", "non-interactive-only",
                    "--timeout-seconds", "30", "--cancel-on-stdin-close", "--telemetry", "off"
                ] || requested != selector)
            {
                return 94;
            }

            if (mode == Mode.CommonPersonal)
            {
                tenant = "9188040d-6c67-4c5b-b112-36a304b66dad";
            }
        }

        if (mode != Mode.StdoutOverflow)
        {
            string frame = JsonSerializer.Serialize(new
            {
                protocol = 1,
                outcome = "success",
                accessToken = Token,
                tokenType = "Bearer",
                expiresOn = DateTimeOffset.UtcNow.AddMinutes(10),
                accountEmail = Account,
                tenantId = tenant,
                authority = $"https://login.microsoftonline.com/{tenant}",
                scopes = new[] { EntraProtocol.AzureDevOpsScope },
                mechanism = "wam",
                interaction = "silent",
                warnings = Array.Empty<string>(),
            });
            await Console.OpenStandardOutput().WriteAsync(
                Encoding.UTF8.GetBytes(frame + "\n"),
                token
            );
        }

        switch (mode)
        {
            case Mode.CommonWork:
            case Mode.CommonPersonal:
            case Mode.OrganizationsWork:
            case Mode.Success:
                return 0;
            case Mode.UnconfirmedSuccess:
                return 2;
            case Mode.StdoutOverflow:
                await WriteOverflowAsync(Console.OpenStandardOutput(), token);
                break;
            case Mode.StderrOverflow:
                await WriteOverflowAsync(Console.OpenStandardError(), token);
                break;
            case Mode.Stall:
                await control.WriteAsync(new byte[] { FrameWritten }, token);
                break;
            default:
                return 91;
        }

        // No further command is sent. A closed control pipe or the guard also
        // ends the fixture if the test runner itself goes away.
        await control.ReadAtLeastAsync(command, 1, false, token);
        return 92;
    }

    private static bool IsLifetimePipeOpen()
    {
        using SafeFileHandle input = Console.OpenStandardInputHandle();
        if (PeekNamedPipe(input, 0, 0, 0, out uint available, 0) != 0)
        {
            if (available != 0)
            {
                throw new InvalidDataException("The fixture lifetime pipe contains data.");
            }

            return true;
        }

        const int brokenPipe = 109;
        const int pipeClosing = 232;
        const int pipeNotConnected = 233;
        int error = Marshal.GetLastPInvokeError();
        return error is brokenPipe or pipeClosing or pipeNotConnected
            ? false
            : throw new Win32Exception(error);
    }

    [DllImport("kernel32.dll", ExactSpelling = true, SetLastError = true)]
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    private static extern int PeekNamedPipe(
        SafeFileHandle pipe, nint buffer, uint bufferSize, nint bytesRead,
        out uint totalBytesAvailable, nint bytesLeftInMessage
    );

    private static ValueTask WriteOverflowAsync(Stream stream, CancellationToken token) =>
        stream.WriteAsync(new byte[(64 * 1024) + 1], token);
}
