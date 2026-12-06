namespace DevCredentialBridge.Tests;

internal static class Program
{
    private static Task<int> Main(string[] args) =>
        args switch
        {
            ["authenticate", ..] => EntraProcessChild.RunAsync(args),
            ["npm-wrapper-child", ..] => NpmRunScenarios.RunChildAsync(args),
            _ => MicrosoftTestingPlatformApplication.RunAsync(args),
        };
}
