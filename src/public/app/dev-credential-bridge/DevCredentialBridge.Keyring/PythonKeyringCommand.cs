using System.Buffers;
using System.Text;
using System.Text.Json;

namespace DevCredentialBridge.Python;

internal sealed class PythonKeyringCommand(
    Func<BridgeConfiguration> loadConfiguration,
    Func<string?> readAccount,
    Func<string, EntraIdentity, bool, CancellationToken, Task<EntraResult>> acquire
)
{
    private const int Miss = 1;
    private const string TransportUsername = "EntraToken";

    internal async Task<int> RunAsync(
        string[] args,
        Stream output,
        CancellationToken cancellationToken
    )
    {
        // The JSON protocol also serves a read-only Python keyring backend.
        (string? service, bool json) = args switch
        {
            ["--mode=creds", "--output=json", "get", var name] => (name, true),
            ["--mode=creds", "--output=json", "get", var name, TransportUsername] => (name, true),
            ["get", var name, TransportUsername] => (name, false),
            _ => (null, false),
        };

        if (service is null || !Uri.TryCreate(service, UriKind.Absolute, out Uri? source)
            || AzureArtifactsSource.ReadPythonKey(source) is not { } sourceKey)
        {
            return Miss;
        }

        try
        {
            cancellationToken.ThrowIfCancellationRequested();
            BridgeConfiguration config = loadConfiguration();
            if (config.SelectPythonBinding(sourceKey, readAccount()) is not { } identity)
            {
                return Miss;
            }

            EntraResult result = await acquire(
                config.EntraExecutable,
                identity,
                false,
                cancellationToken
            ).ConfigureAwait(false);
            if (result.Outcome != "success" || result.AccessToken is not { Length: > 0 } password)
            {
                return Miss;
            }

            cancellationToken.ThrowIfCancellationRequested();
            ReadOnlyMemory<byte> reply = json
                ? WriteJson(password)
                : Encoding.UTF8.GetBytes(password + "\n");
            await output.WriteAsync(reply, cancellationToken).ConfigureAwait(false);
            await output.FlushAsync(cancellationToken).ConfigureAwait(false);
            return 0;
        }
        catch (Exception exception) when (
            exception is InvalidDataException or JsonException or IOException
                or UnauthorizedAccessException
                or InvalidOperationException
                or DecoderFallbackException
                or OperationCanceledException
        )
        {
            return Miss;
        }
    }

    private static ReadOnlyMemory<byte> WriteJson(string password)
    {
        var buffer = new ArrayBufferWriter<byte>();
        using (var writer = new Utf8JsonWriter(buffer))
        {
            writer.WriteStartObject();
            writer.WriteString("username", TransportUsername);
            writer.WriteString("password", password);
            writer.WriteEndObject();
        }

        buffer.Write("\n"u8);
        return buffer.WrittenMemory;
    }
}
