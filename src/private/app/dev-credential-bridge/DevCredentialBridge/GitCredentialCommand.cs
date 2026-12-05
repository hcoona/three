using System.Text;
using System.Text.Json;

namespace DevCredentialBridge;

internal sealed class GitCredentialCommand(
    Func<BridgeConfiguration> loadConfiguration,
    Func<string, EntraIdentity, CancellationToken, Task<EntraResult>> acquire
)
{
    internal async Task<int> RunAsync(
        string operation,
        TextReader input,
        TextWriter output,
        TextWriter errors,
        CancellationToken cancellationToken
    )
    {
        try
        {
            if (operation == "capability")
            {
                await output.WriteAsync(
                    "version 0\ncapability authtype\n".AsMemory(), cancellationToken
                ).ConfigureAwait(false);
                return 0;
            }

            if (operation != "get")
            {
                return 0;
            }

            GitCredentialRequest? request = await GitCredentialRequest
                .ReadAsync(input, cancellationToken)
                .ConfigureAwait(false);
            if (request is null)
            {
                return 0;
            }

            BridgeConfiguration configuration = loadConfiguration();
            EntraBinding[] bindings = configuration.Bindings
                .Where(request.Matches).Take(2).ToArray();
            if (bindings.Length != 1)
            {
                if (bindings.Length == 2)
                {
                    const string message =
                        "Dev Credential Bridge requires an explicit Git username for this binding.";
                    await errors.WriteLineAsync(message.AsMemory(), cancellationToken)
                        .ConfigureAwait(false);
                }

                return 0;
            }

            EntraResult result = await acquire(
                configuration.EntraExecutable, bindings[0].Identity, cancellationToken
            ).ConfigureAwait(false);
            cancellationToken.ThrowIfCancellationRequested();

            if (result.AccessToken is { } token)
            {
                string record =
                    $"capability[]=authtype\nauthtype=Bearer\ncredential={token}\nephemeral=1\n\n";
                await output.WriteAsync(record.AsMemory(), CancellationToken.None)
                    .ConfigureAwait(false);
            }
            else
            {
                string message = "Dev Credential Bridge: " + result.Outcome;
                await errors.WriteLineAsync(message.AsMemory(), cancellationToken)
                    .ConfigureAwait(false);
            }

            return 0;
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
        {
            return 0;
        }
        catch (Exception exception) when (
            exception is IOException or InvalidDataException or UnauthorizedAccessException
                or JsonException or InvalidOperationException or DecoderFallbackException
        )
        {
            // Git consumes protocol output and only a fixed diagnostic is safe here.
            const string message =
                "Dev Credential Bridge could not read local configuration or protocol data.";
            await errors.WriteLineAsync(message.AsMemory(), CancellationToken.None)
                .ConfigureAwait(false);
            return 2;
        }
    }
}
