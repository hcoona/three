using System.Text;
using DevCredentialBridge;

if (args is ["--help"])
{
    Console.WriteLine("Git HTTPS and Azure Repos on Windows x64 or WSL 2 x64.");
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

if (!BridgeRuntime.IsSupported)
{
    Console.Error.WriteLine(BridgeRuntime.Requirement);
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
    try
    {
        configPath = BridgeConfiguration.GetOperatorConfigurationPath();
    }
    catch (InvalidDataException)
    {
        Console.Error.WriteLine("Dev Credential Bridge could not locate its user configuration.");
        return 2;
    }
}

if (operation is not ("get" or "capability"))
{
    return 0;
}

var utf8 = new UTF8Encoding(encoderShouldEmitUTF8Identifier: false, throwOnInvalidBytes: true);
using var cancellation = new CancellationTokenSource();
Console.CancelKeyPress += Cancel;
try
{
    using StreamReader? input = operation == "get" && Console.IsInputRedirected
        ? new StreamReader(
            new FileStream(Console.OpenStandardInputHandle(), FileAccess.Read, bufferSize: 1),
            utf8,
            detectEncodingFromByteOrderMarks: false
        )
        : null;
    // Console's redirected output stream suppresses broken-pipe write errors.
    bool requirePipe = OperatingSystem.IsLinux() && operation == "get";
    using var stdout = Console.OpenStandardOutputHandle();
    using StreamWriter? output = requirePipe || Console.IsOutputRedirected
        ? new StreamWriter(
            requirePipe
                ? BridgeRuntime.OpenCredentialPipe(stdout)
                : new FileStream(stdout, FileAccess.Write, bufferSize: 1),
            utf8
        )
        { AutoFlush = true }
        : null;
    var command = new GitCredentialCommand(
        () => BridgeConfiguration.Load(configPath),
        static (executable, identity, token) =>
            EntraProcess.AcquireAsync(
                executable,
                identity,
                allowInteraction: false,
                token
            )
    );
    return await command.RunAsync(
        operation,
        operation == "get" ? input ?? Console.In : TextReader.Null,
        output ?? Console.Out,
        Console.Error,
        cancellation.Token
    );
}
catch (Exception exception) when (
    exception is IOException or UnauthorizedAccessException or ObjectDisposedException
        or ArgumentException
)
{
    try
    {
        Console.Error.WriteLine("Dev Credential Bridge could not read or write protocol streams.");
    }
    catch (Exception diagnosticFailure) when (
        diagnosticFailure is IOException or UnauthorizedAccessException or ObjectDisposedException)
    {
        // The exit code still reports failure if standard error is unavailable.
    }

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
