using DevCredentialBridge;
using DevCredentialBridge.NuGet;

if (args is not [var mode] || !mode.Equals("-Plugin", StringComparison.OrdinalIgnoreCase))
{
    Console.Error.WriteLine("Dev Credential Bridge requires NuGet plugin mode.");
    return 2;
}

if (!BridgeRuntime.IsSupported)
{
    Console.Error.WriteLine(BridgeRuntime.Requirement);
    return 2;
}

using var cancellation = new CancellationTokenSource();
Console.CancelKeyPress += Cancel;
try
{
    var plugin = new NuGetPlugin(
        BridgeConfiguration.LoadOperatorConfiguration,
        () => Environment.GetEnvironmentVariable("DEV_CREDENTIAL_BRIDGE_NUGET_ACCOUNT"),
        EntraProcess.AcquireAsync
    );
    using var stdout = Console.OpenStandardOutputHandle();
    using Stream output = OperatingSystem.IsLinux()
        ? BridgeRuntime.OpenCredentialPipe(stdout)
        : Console.OpenStandardOutput();
    return await plugin.RunAsync(
        Console.OpenStandardInput(), output, cancellation.Token
    ).ConfigureAwait(false);
}
catch (OperationCanceledException) when (cancellation.IsCancellationRequested)
{
    return 0;
}
catch (Exception)
{
    Console.Error.WriteLine("Dev Credential Bridge NuGet plugin session failed.");
    return 2;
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
