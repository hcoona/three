using DevCredentialBridge;
using DevCredentialBridge.Python;
using Microsoft.Win32.SafeHandles;

if (!BridgeRuntime.IsSupported)
{
    return 1;
}

using var cancellation = new CancellationTokenSource();
Console.CancelKeyPress += Cancel;
try
{
    using SafeFileHandle stdout = Console.OpenStandardOutputHandle();
    using Stream output = BridgeRuntime.OpenCredentialPipe(stdout);
    var command = new PythonKeyringCommand(
        BridgeConfiguration.LoadOperatorConfiguration,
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

void Cancel(object? sender, ConsoleCancelEventArgs eventArgs)
{
    eventArgs.Cancel = true;
    cancellation.Cancel();
}
