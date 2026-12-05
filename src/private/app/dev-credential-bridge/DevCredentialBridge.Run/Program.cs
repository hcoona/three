using System.Runtime.InteropServices;
using DevCredentialBridge;

const string Usage = "Usage: dev-credential-bridge run --binding NAME [--interactive] -- ABSOLUTE_EXE [ARG...]";
if (args is ["--help"] or ["run", "--help"])
{
    Console.WriteLine(Usage);
    return 0;
}

if (NpmRunRequest.Parse(args) is not { } request)
{
    Console.Error.WriteLine(Usage);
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
    var command = new NpmRunCommand(
        () => BridgeConfiguration.Load(BridgeConfiguration.DefaultPath),
        EntraProcess.AcquireAsync
    );
    return await command.RunAsync(request, Console.Error, cancellation.Token);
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
