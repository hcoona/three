using System.ComponentModel;
using System.Diagnostics;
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
    private static readonly TimeSpan CleanupTimeout = TimeSpan.FromSeconds(2);

    internal async Task<int> RunAsync(
        NpmRunRequest request,
        TextWriter errors,
        CancellationToken cancellationToken
    )
    {
        try
        {
            cancellationToken.ThrowIfCancellationRequested();
            if (!IsExecutable(request.Executable)
                || request.Arguments.Any(argument => argument.Contains('\0')))
            {
                return Fail(
                    errors,
                    "A fully qualified local executable and valid arguments are required."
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

            var start = new ProcessStartInfo(request.Executable) { UseShellExecute = false };
            foreach (string argument in request.Arguments)
            {
                start.ArgumentList.Add(argument);
            }

            cancellationToken.ThrowIfCancellationRequested();
            using Process child = StartWithToken(start, binding.RegistryScope, accessToken);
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
    }

    private static bool IsExecutable(string executable)
    {
        if (!Path.IsPathFullyQualified(executable))
        {
            return false;
        }

        if (OperatingSystem.IsLinux())
        {
            // Keep the credential recipient native. For scripts, select the
            // trusted interpreter explicitly and pass the script as an argument.
            const UnixFileMode execute =
                UnixFileMode.UserExecute | UnixFileMode.GroupExecute | UnixFileMode.OtherExecute;
            if (!File.Exists(executable) || (File.GetUnixFileMode(executable) & execute) == 0)
            {
                return false;
            }

            using FileStream file = File.OpenRead(executable);
            Span<byte> magic = stackalloc byte[4];
            return file.Read(magic) == magic.Length && magic.SequenceEqual("\u007fELF"u8);
        }

        return BridgeConfiguration.IsWindowsPath(executable)
            && executable.EndsWith(".exe", StringComparison.OrdinalIgnoreCase)
            && BridgeRuntime.IsWindowsExecutable(executable);
    }

    private static Process StartWithToken(
        ProcessStartInfo start, string registryScope, string accessToken
    )
    {
        // npm publish looks up the exact registry path. Install can also fetch
        // package files under the parent npm path.
        string[] authKeys =
        [
            $"npm_config_{registryScope}:_authToken",
            $"npm_config_{registryScope}registry/:_authToken",
            $"pnpm_config_{registryScope}:_authToken",
            $"pnpm_config_{registryScope}registry/:_authToken",
        ];
        IDictionary<string, string?> environment = start.Environment;
        try
        {
            // On Linux the same setting may exist in several casings.
            // Remove those copies from the child before writing canonical keys.
            foreach (string existing in environment.Keys.ToArray())
            {
                if (authKeys.Contains(existing, StringComparer.OrdinalIgnoreCase))
                {
                    environment.Remove(existing);
                }
            }

            foreach (string key in authKeys)
            {
                environment.Add(key, accessToken);
            }

            return Process.Start(start) ?? throw new IOException();
        }
        finally
        {
            foreach (string key in authKeys)
            {
                environment.Remove(key);
            }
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
