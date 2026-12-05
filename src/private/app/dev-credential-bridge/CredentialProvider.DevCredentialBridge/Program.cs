using System.Runtime.InteropServices;
using DevCredentialBridge;
using DevCredentialBridge.NuGet;

if (args is not [var mode] || !mode.Equals("-Plugin", StringComparison.OrdinalIgnoreCase))
{
    Console.Error.WriteLine("Dev Credential Bridge requires NuGet plugin mode.");
    return 2;
}

if (!OperatingSystem.IsWindows() || RuntimeInformation.ProcessArchitecture != Architecture.X64)
{
    Console.Error.WriteLine("Dev Credential Bridge requires a Windows x64 process.");
    return 2;
}

using var cancellation = new CancellationTokenSource();
Console.CancelKeyPress += Cancel;
try
{
    var plugin = new NuGetPlugin(
        () => BridgeConfiguration.Load(BridgeConfiguration.DefaultPath),
        () => Environment.GetEnvironmentVariable("DEV_CREDENTIAL_BRIDGE_NUGET_ACCOUNT"),
        EntraProcess.AcquireAsync
    );
    return await plugin.RunAsync(
        Console.OpenStandardInput(), Console.OpenStandardOutput(), cancellation.Token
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
