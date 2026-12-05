namespace DevCredentialBridge.Tests;

internal static class Program
{
    private static Task<int> Main(string[] args) =>
        args is ["authenticate", ..]
            ? EntraProcessChild.RunAsync(args)
            : MicrosoftTestingPlatformApplication.RunAsync(args);
}
