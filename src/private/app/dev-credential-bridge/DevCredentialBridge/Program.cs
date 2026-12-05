using System.Runtime.InteropServices;
using System.Text;
using DevCredentialBridge;

if (args is ["--help"])
{
    Console.WriteLine("Dev Credential Bridge for Git HTTPS and Azure Repos on Windows x64.");
    Console.WriteLine(
        "Usage: git-credential-devcred-bridge [--config <path>] <get|store|erase|capability>"
    );
    return 0;
}

string? operation = args switch
{
    [var verb] => verb,
    ["--config", _, var verb] => verb,
    _ => null,
};
if (operation is null)
{
    return 2;
}

if (!OperatingSystem.IsWindows() || RuntimeInformation.ProcessArchitecture != Architecture.X64)
{
    Console.Error.WriteLine("Dev Credential Bridge requires a Windows x64 process.");
    return 2;
}

string configPath;
if (args is ["--config", var explicitPath, _])
{
    if (!Path.IsPathFullyQualified(explicitPath))
    {
        Console.Error.WriteLine("Dev Credential Bridge requires an absolute configuration path.");
        return 2;
    }

    configPath = explicitPath;
}
else
{
    string localAppData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
    if (!Path.IsPathFullyQualified(localAppData))
    {
        Console.Error.WriteLine("Dev Credential Bridge could not locate its user configuration.");
        return 2;
    }

    configPath = Path.Combine(localAppData, "DevCredentialBridge", "config.json");
}

Console.InputEncoding = new UTF8Encoding(false, throwOnInvalidBytes: true);
Console.OutputEncoding = new UTF8Encoding(encoderShouldEmitUTF8Identifier: false);
using var cancellation = new CancellationTokenSource();
Console.CancelKeyPress += Cancel;
try
{
    var command = new GitCredentialCommand(
        () => BridgeConfiguration.Load(configPath),
        EntraProcess.AcquireAsync
    );
    return await command.RunAsync(
        operation,
        Console.In,
        Console.Out,
        Console.Error,
        cancellation.Token
    );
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
