using System.ComponentModel;
using System.Diagnostics;
using System.Reflection.PortableExecutable;
using System.Text;
using System.Text.Json;

namespace DevCredentialBridge;

internal sealed record NpmRunRequest(
    string Binding,
    bool AllowInteraction,
    string Executable,
    IReadOnlyList<string> Arguments
)
{
    internal static NpmRunRequest? Parse(string[] args) => args switch
    {
        ["run", "--binding", var binding, "--interactive", "--", var executable, .. var arguments]
            when BridgeConfiguration.IsNpmBindingName(binding) =>
                new(binding, true, executable, arguments),
        ["run", "--binding", var binding, "--", var executable, .. var arguments]
            when BridgeConfiguration.IsNpmBindingName(binding) =>
                new(binding, false, executable, arguments),
        _ => null,
    };
}

internal sealed class NpmRunCommand(
    Func<BridgeConfiguration> loadConfiguration,
    Func<string, EntraIdentity, bool, CancellationToken, Task<EntraResult>> acquire
)
{
    internal const string TokenVariable = "DEV_CREDENTIAL_BRIDGE_NPM_TOKEN";
    private static readonly TimeSpan CleanupTimeout = TimeSpan.FromSeconds(2);

    internal async Task<int> RunAsync(
        NpmRunRequest request,
        TextWriter errors,
        CancellationToken cancellationToken
    )
    {
        DirectoryInfo? temporary = null;
        try
        {
            cancellationToken.ThrowIfCancellationRequested();
            if (!IsExecutable(request.Executable)
                || request.Arguments.Any(argument => argument.Contains('\0')))
            {
                return Fail(
                    errors,
                    "A fully qualified local Windows executable and valid arguments are required."
                );
            }

            BridgeConfiguration configuration;
            try
            {
                configuration = loadConfiguration();
            }
            catch (InvalidOperationException)
            {
                // System.Text.Json can fail to decode a malformed escaped string.
                return Fail(errors, "Could not prepare or run the configured command.");
            }

            if (configuration.SelectNpmBinding(request.Binding) is not { } binding)
            {
                return Fail(errors, "No npm binding matches the requested name.");
            }

            EntraResult result = await acquire(
                configuration.EntraExecutable,
                binding.Identity,
                request.AllowInteraction,
                cancellationToken
            ).ConfigureAwait(false);
            cancellationToken.ThrowIfCancellationRequested();
            if (result.Outcome != "success"
                || result.AccessToken is not { Length: > 0 } accessToken)
            {
                return Fail(errors, "Credential acquisition failed.");
            }

            temporary = Directory.CreateTempSubdirectory("dev-credential-bridge-npm-");
            string npmrc = Path.Combine(temporary.FullName, ".npmrc");
            // npm publish also looks up credentials at the exact registry URL.
            const string tokenReference = ":_authToken=${" + TokenVariable + "}\n";
            File.WriteAllText(npmrc, binding.RegistryScope + tokenReference
                + binding.RegistryScope + "registry/" + tokenReference);
            var start = new ProcessStartInfo(request.Executable) { UseShellExecute = false };
            foreach (string argument in request.Arguments)
            {
                start.ArgumentList.Add(argument);
            }

            start.Environment["NPM_CONFIG_USERCONFIG"] = npmrc;
            start.Environment["PNPM_CONFIG_NPMRC_AUTH_FILE"] = npmrc;
            cancellationToken.ThrowIfCancellationRequested();
            using Process child = StartWithToken(start, accessToken);
            try
            {
                await child.WaitForExitAsync(cancellationToken).ConfigureAwait(false);
                return child.ExitCode;
            }
            catch (OperationCanceledException)
            {
                await StopChildAsync(child).ConfigureAwait(false);
                throw;
            }
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
        {
            errors.WriteLine("Dev Credential Bridge command cancelled.");
            return 130;
        }
        catch (Exception exception) when (exception is
            IOException or UnauthorizedAccessException or Win32Exception or InvalidDataException
            or JsonException or DecoderFallbackException or ArgumentException)
        {
            return Fail(errors, "Could not prepare or run the configured command.");
        }
        finally
        {
            if (temporary is not null)
            {
                try
                {
                    // The directory is exclusively owned by this invocation.
                    temporary.Delete(recursive: true);
                }
                catch (Exception exception) when (
                    exception is IOException or UnauthorizedAccessException
                )
                {
                    errors.WriteLine(
                        "Dev Credential Bridge could not remove its temporary npm configuration."
                    );
                }
            }
        }
    }

    private static bool IsExecutable(string executable)
    {
        if (!BridgeConfiguration.IsWindowsPath(executable)
            || !Path.IsPathFullyQualified(executable)
            || !executable.EndsWith(".exe", StringComparison.OrdinalIgnoreCase))
        {
            return false;
        }

        try
        {
            using FileStream file = File.OpenRead(executable);
            using var image = new PEReader(file);
            const Characteristics mask = Characteristics.ExecutableImage | Characteristics.Dll;
            return image.PEHeaders.PEHeader is not null
                && (image.PEHeaders.CoffHeader.Characteristics & mask)
                    == Characteristics.ExecutableImage;
        }
        catch (Exception exception) when (
            exception is IOException or UnauthorizedAccessException or BadImageFormatException
        )
        {
            return false;
        }
    }

    private static Process StartWithToken(ProcessStartInfo start, string accessToken)
    {
        start.Environment[TokenVariable] = accessToken;
        try
        {
            return Process.Start(start) ?? throw new IOException();
        }
        finally
        {
            start.Environment.Remove(TokenVariable);
        }
    }

    private static async Task StopChildAsync(Process child)
    {
        using var cleanup = new CancellationTokenSource(CleanupTimeout);
        try
        {
            if (!child.HasExited)
            {
                child.Kill(entireProcessTree: true);
                await child.WaitForExitAsync(cleanup.Token).ConfigureAwait(false);
            }
        }
        catch (Exception exception) when (
            exception is InvalidOperationException or Win32Exception or OperationCanceledException
                or AggregateException or NotSupportedException
        )
        {
            // Windows can deny process termination, and a child can exit while being stopped.
        }
    }

    private static int Fail(TextWriter errors, string message)
    {
        errors.WriteLine($"Dev Credential Bridge: {message}");
        return 2;
    }
}
