using System.Text.Json;
using WorkflowDelivery.Platform;
using WorkflowDelivery.Repository;

namespace WorkflowDelivery.Release;

internal static class WslPortableBundle
{
    private const string Git = "bin/git-credential-devcred-bridge";
    private const string Run = "bin/dev-credential-bridge";
    private const string Keyring = "libexec/keyring/keyring";
    private const string NuGet = "libexec/nuget/CredentialProvider.DevCredentialBridge";

    internal static readonly string[] Executables = [Git, Run, Keyring];

    private static readonly string[] Applications = [.. Executables, NuGet];
    private static readonly string[] Required =
    [
        .. Executables,
        .. Applications.SelectMany(entry => new[]
        {
            entry + ".dll", entry + ".deps.json", entry + ".runtimeconfig.json",
            Path.GetDirectoryName(entry) + "/DevCredentialBridge.Core.dll",
        }).Distinct(StringComparer.Ordinal),
        "libexec/nuget/NuGet.Protocol.dll",
        "share/python/dev_credential_bridge_keyring.py",
        "README.md", "share/licenses/COPYING", "share/licenses/COPYING.LESSER",
        "share/licenses/LGPL-3.0-linking-exception.txt", "share/licenses/LICENSE.APACHE.txt",
        "share/licenses/Newtonsoft.Json.md", "share/licenses/DotNet-MIT.txt",
        "share/licenses/THIRD-PARTY-NOTICES.txt",
    ];

    internal static async Task StageAsync(PortableBundleQualification recipe,
        PortableReleasePlan plan, string product, string stage,
        IReadOnlyDictionary<string, string?> environment, ReleaseQualification qualification)
    {
        string script = OwnedPath.ResolveWithin(product, recipe.WslPackagingScript ??
            throw new InvalidDataException("Missing WSL bundle stage script."),
            "Invalid bundle root.", "Packaging script leaves its product.");
        await qualification.RunAsync(new("pwsh", product,
            ["-NoLogo", "-NoProfile", "-NonInteractive", "-File", script,
                "-StageDirectory", stage, "-ExpectedVersion", plan.Version,
                "-ExpectedRevision", plan.Subject.Revision, "-ExpectedInformationalVersion",
                plan.InformationalVersion], 2400, environment));
    }

    internal static void RequireInstalledLayout(string root)
    {
        if (!OperatingSystem.IsLinux())
            throw new InvalidDataException("The WSL bundle consumer requires Linux.");
        foreach (string relative in Required)
        {
            string path = Path.Combine(root, relative);
            OwnedFile.RequireExists(path);
            if (new FileInfo(path).Length == 0)
                throw new InvalidDataException("Empty WSL bundle entry: " + relative);
        }

        const UnixFileMode allExecute = UnixFileMode.UserExecute | UnixFileMode.GroupExecute |
            UnixFileMode.OtherExecute;
        foreach (string path in Directory.EnumerateFiles(root, "*", SearchOption.AllDirectories))
        {
            string relative = OwnedPath.RelativeWithin(root, path,
                "WSL bundle entry escapes root.");
            bool executable = Executables.Contains(relative, StringComparer.Ordinal);
            string name = Path.GetFileName(path);
            if ((File.GetUnixFileMode(path) & allExecute) != (executable ? allExecute : 0) ||
                name.StartsWith("libhost", StringComparison.Ordinal) ||
                name.Contains(".so", StringComparison.Ordinal) ||
                name.EndsWith(".exe", StringComparison.OrdinalIgnoreCase) ||
                name is "dotnet" or "System.Private.CoreLib.dll" ||
                relative.Contains("/runtimes/", StringComparison.Ordinal))
                throw new InvalidDataException("Unexpected WSL bundle entry: " + relative);
        }

        foreach (string entry in Applications)
        {
            using JsonDocument config = JsonDocument.Parse(File.ReadAllText(
                Path.Combine(root, entry + ".runtimeconfig.json")));
            JsonElement options = config.RootElement.GetProperty("runtimeOptions");
            JsonElement framework = options.GetProperty("framework");
            if (options.TryGetProperty("includedFrameworks", out _) ||
                framework.GetProperty("name").GetString() != "Microsoft.NETCore.App" ||
                !Version.TryParse(framework.GetProperty("version").GetString(),
                    out Version? version) || version.Major != 11)
                throw new InvalidDataException("WSL bundle requires an external .NET 11 runtime.");
        }
    }

    internal static async Task ConsumeAsync(string scratch, string consumer,
        ReleaseQualification qualification, CancellationToken token)
    {
        RequireInstalledLayout(consumer);
        string home = Path.Combine(scratch, "probe");
        Directory.CreateDirectory(home);
        Dictionary<string, string?> environment = ReleasePreparationContext.CreateHomeEnvironment(
            ["PATH", "DOTNET_ROOT", "DOTNET_ROOT_X64"],
            [("DOTNET_CLI_TELEMETRY_OPTOUT", "1")], home, Path.Combine(home, "tmp"));

        foreach (string command in new[] { Git, Run })
        {
            NativeCommandResult result = await qualification.RunAsync(
                Probe(Path.Combine(consumer, command), ["--help"]));
            if (!result.Stdout.Contains("Usage: " + Path.GetFileName(command),
                StringComparison.Ordinal))
                throw new InvalidDataException("Unexpected WSL help response: " + command);
        }

        NativeCommandResult keyring = await NativeProcess.ExecuteAsync(
            Probe(Path.Combine(consumer, Keyring), []), token);
        NativeCommandResult nuget = await NativeProcess.ExecuteAsync(
            Probe("dotnet", [Path.Combine(consumer, NuGet + ".dll")]), token);
        if (keyring is not
            {
                Termination: NativeTermination.Exited, ExitCode: 1, Error: null,
                Stdout: ""
            } ||
            nuget is not
            {
                Termination: NativeTermination.Exited, ExitCode: 2, Error: null,
                Stdout: ""
            } ||
            nuget.Stderr.Trim() != "Dev Credential Bridge requires NuGet plugin mode.")
            throw new InvalidDataException("Unexpected WSL keyring or NuGet response.");

        NativeCommand Probe(string executable, string[] arguments) =>
            new(executable, home, arguments, 30, environment, InheritEnvironment: false,
                CloseStandardInput: true);
    }
}
