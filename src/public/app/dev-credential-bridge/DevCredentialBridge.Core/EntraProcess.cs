using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;

namespace DevCredentialBridge;

internal static class EntraProcess
{
    private const int MaxCapturedBytes = 64 * 1024;
    private const int SilentTimeoutSeconds = 30;
    private const int InteractiveTimeoutSeconds = 120;
    private const int OuterMarginSeconds = 5;
    private static readonly TimeSpan CleanupTimeout = TimeSpan.FromSeconds(2);

    internal static async Task<EntraResult> AcquireAsync(
        string executable,
        EntraIdentity identity,
        bool allowInteraction,
        CancellationToken cancellationToken
    )
    {
        cancellationToken.ThrowIfCancellationRequested();
        if (OperatingSystem.IsLinux() && BridgeConfiguration.IsWindowsPath(executable))
        {
            string? mounted = BridgeRuntime.WslExecutable(executable);
            if (mounted is null || !BridgeRuntime.IsWindowsExecutable(mounted))
            {
                return new("provider_unavailable");
            }

            executable = mounted;
            allowInteraction = false;
        }

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        deadline.CancelAfter(
            TimeSpan.FromSeconds(RequestTimeoutSeconds(allowInteraction) + OuterMarginSeconds)
        );
        using var process = new Process
        {
            StartInfo = CreateStartInfo(executable, identity, allowInteraction),
        };

        try
        {
            if (!process.Start())
            {
                return new("provider_unavailable");
            }
        }
        catch (Exception exception) when (
            exception is Win32Exception or IOException or UnauthorizedAccessException)
        {
            return new("provider_unavailable");
        }

        // The lifetime pipe must stay open until the request ends.
        using StreamWriter lifetime = process.StandardInput;
        Task<byte[]> stdout = ReadBoundedAsync(process.StandardOutput.BaseStream, deadline);
        Task<byte[]> stderr = ReadBoundedAsync(process.StandardError.BaseStream, deadline);
        Task completed = Task.WhenAll(stdout, stderr, process.WaitForExitAsync(deadline.Token));
        try
        {
            await completed.WaitAsync(deadline.Token).ConfigureAwait(false);
            return EntraProtocol.ReadResult(
                process.ExitCode,
                await stdout.ConfigureAwait(false),
                identity,
                allowInteraction,
                DateTimeOffset.UtcNow
            );
        }
        catch (Exception exception) when (
            exception is OperationCanceledException or IOException or InvalidDataException)
        {
            await EndFailedProcessAsync(process, lifetime, completed).ConfigureAwait(false);
            if (cancellationToken.IsCancellationRequested)
            {
                return new("cancelled");
            }

            return stdout.IsFaulted || stderr.IsFaulted
                ? new("transport_failure")
                : new("timeout");
        }
    }

    internal static ProcessStartInfo CreateStartInfo(
        string executable,
        EntraIdentity identity,
        bool allowInteraction
    )
    {
        var start = new ProcessStartInfo(executable)
        {
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            WorkingDirectory = Path.GetDirectoryName(executable) ?? string.Empty,
        };

        foreach (string argument in new string[]
        {
            "authenticate", "--protocol", "1", "--profile", identity.ProfilePath,
            "--account-email", identity.AccountEmail, "--tenant", identity.TenantId.ToString("D"),
            "--scope", EntraProtocol.AzureDevOpsScope, "--interaction",
            allowInteraction ? "interactive-if-needed" : "non-interactive-only",
            "--timeout-seconds",
            RequestTimeoutSeconds(allowInteraction).ToString(CultureInfo.InvariantCulture),
            "--cancel-on-stdin-close", "--telemetry", "off",
        })
        {
            start.ArgumentList.Add(argument);
        }

        return start;
    }

    private static int RequestTimeoutSeconds(bool allowInteraction) =>
        allowInteraction ? InteractiveTimeoutSeconds : SilentTimeoutSeconds;

    private static async Task<byte[]> ReadBoundedAsync(
        Stream stream,
        CancellationTokenSource deadline
    )
    {
        try
        {
            using var output = new MemoryStream();
            byte[] buffer = new byte[4096];
            int count;
            CancellationToken cancellationToken = deadline.Token;
            while ((count = await stream.ReadAsync(buffer, cancellationToken)
                .ConfigureAwait(false)) > 0)
            {
                if (output.Length + count > MaxCapturedBytes)
                {
                    throw new InvalidDataException();
                }

                output.Write(buffer, 0, count);
            }

            return output.ToArray();
        }
        catch (Exception exception) when (exception is IOException or InvalidDataException)
        {
            await deadline.CancelAsync().ConfigureAwait(false);
            throw;
        }
    }

    private static async Task EndFailedProcessAsync(
        Process process,
        StreamWriter lifetime,
        Task communications
    )
    {
        try
        {
            lifetime.Close();
        }
        catch (IOException)
        {
            // The child can close the pipe first.
        }

        try
        {
            if (!process.HasExited)
            {
                process.Kill(entireProcessTree: true);
            }
        }
        catch (Exception exception) when (
            exception is InvalidOperationException or Win32Exception or AggregateException)
        {
            // The process can exit during cleanup, or tree termination can partially fail.
        }

        try
        {
            await Task.WhenAll(communications, process.WaitForExitAsync())
                .WaitAsync(CleanupTimeout).ConfigureAwait(false);
        }
        catch (Exception exception) when (
            exception is OperationCanceledException or IOException or InvalidDataException
            or TimeoutException or InvalidOperationException or Win32Exception)
        {
            // A failing transport has no deliverable result. Cleanup stays bounded.
        }
    }
}
