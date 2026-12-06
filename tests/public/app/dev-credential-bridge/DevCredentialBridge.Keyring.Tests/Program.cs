using DevCredentialBridge.Python.Tests;

namespace DevCredentialBridge.Keyring.Tests;

internal static class Program
{
    private static Task<int> Main(string[] args) =>
        args is ["authenticate", ..]
            ? PythonKeyringAppHostScenarios.RunProviderAsync(args)
            : MicrosoftTestingPlatformApplication.RunAsync(args);
}
