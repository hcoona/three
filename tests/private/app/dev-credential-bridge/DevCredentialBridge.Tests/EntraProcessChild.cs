using System.Buffers.Binary;
using System.IO.Pipes;
using System.Text;
using System.Text.Json;

namespace DevCredentialBridge.Tests;

internal static class EntraProcessChild
{
    internal const string PipePrefix = "dcb-entra-test-";
    internal const string Account = "synthetic@example.test";
    internal const string Token = "synthetic-transport-token";
    internal const byte FrameWritten = 1;
    internal static readonly Guid Tenant = new("11111111-2222-3333-4444-555555555555");

    internal enum Mode : byte
    {
        Success,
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
                tenantId = Tenant,
                authority = $"https://login.microsoftonline.com/{Tenant:D}",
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

    private static ValueTask WriteOverflowAsync(Stream stream, CancellationToken token) =>
        stream.WriteAsync(new byte[(64 * 1024) + 1], token);
}
