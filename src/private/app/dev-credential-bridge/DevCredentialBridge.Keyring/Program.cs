using System.Runtime.InteropServices;
using DevCredentialBridge;
using DevCredentialBridge.Python;

if (!OperatingSystem.IsWindows() || RuntimeInformation.ProcessArchitecture != Architecture.X64)
{
    return 1;
}

using var cancellation = new CancellationTokenSource();
Console.CancelKeyPress += Cancel;
try
{
    // Preserve errors on the credential pipe so failed writes do not report success.
    using Stream output = Console.IsOutputRedirected
        ? new FileStream(Console.OpenStandardOutputHandle(), FileAccess.Write, bufferSize: 1)
        : Console.OpenStandardOutput();
    var command = new PythonKeyringCommand(
        LoadConfiguration,
        () => Environment.GetEnvironmentVariable("DEV_CREDENTIAL_BRIDGE_PYTHON_ACCOUNT"),
        EntraProcess.AcquireAsync
    );
    return await command.RunAsync(args, output, cancellation.Token).ConfigureAwait(false);
}
catch (Exception exception) when (
    exception is IOException or UnauthorizedAccessException or ArgumentException)
{
    return 1;
}
finally
{
    Console.CancelKeyPress -= Cancel;
}

static BridgeConfiguration LoadConfiguration()
{
    string path = Environment.GetEnvironmentVariable("DEV_CREDENTIAL_BRIDGE_CONFIG")
        ?? BridgeConfiguration.DefaultPath;
    if (!Path.IsPathFullyQualified(path))
    {
        throw new InvalidDataException();
    }

    return BridgeConfiguration.Load(path);
}

void Cancel(object? sender, ConsoleCancelEventArgs eventArgs)
{
    eventArgs.Cancel = true;
    cancellation.Cancel();
}
