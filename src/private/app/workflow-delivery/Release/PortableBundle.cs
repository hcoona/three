using System.IO.Compression;
using WorkflowDelivery.Platform;
using WorkflowDelivery.Repository;

namespace WorkflowDelivery.Release;

// The first bundle consumer has four Windows entry points and a Python import backend.
internal static class PortableBundle
{
    internal const string Probe = "python/verify_windows_bundle.py";
    private static readonly string[] AdditionalProjects =
    [
        "CredentialProvider.DevCredentialBridge/CredentialProvider.DevCredentialBridge.csproj",
        "DevCredentialBridge.Keyring/DevCredentialBridge.Keyring.csproj",
        "DevCredentialBridge.Run/DevCredentialBridge.Run.csproj",
    ];
    private static readonly string[] Commands =
        ["bin/git-credential-devcred-bridge.exe", "bin/dev-credential-bridge.exe"];
    private static readonly string[] Required =
    [
        .. Commands, "libexec/nuget/nuget-plugin-dev-credential-bridge.exe",
        "libexec/keyring/keyring.exe", "share/python/dev_credential_bridge_keyring.py",
        "README.md", "share/licenses/COPYING", "share/licenses/COPYING.LESSER",
        "share/licenses/LGPL-3.0-linking-exception.txt", "share/licenses/LICENSE.APACHE.txt",
        "share/licenses/Newtonsoft.Json.md", "share/licenses/DotNet-MIT.txt",
        "share/licenses/THIRD-PARTY-NOTICES.txt",
    ];

    internal static bool Supports(string entryPoint, PortableBundleQualification recipe) =>
        (recipe.Consumer == "dev-credential-bridge-v1" ||
            recipe is { Consumer: "dev-credential-bridge-v2", WslPackagingScript: not null }) &&
        entryPoint == "DevCredentialBridge/DevCredentialBridge.csproj" &&
        recipe.AdditionalProjects.Length == AdditionalProjects.Length &&
        recipe.AdditionalProjects.ToHashSet(StringComparer.Ordinal).SetEquals(AdditionalProjects);

    internal static async Task PublishAsync(PortableBundleQualification recipe,
        PortableReleasePlan plan, string product, string stage, string originals,
        IReadOnlyDictionary<string, string?> environment, ReleaseQualification qualification)
    {
        string script = OwnedPath.ResolveWithin(product, recipe.PackagingScript,
            "Invalid bundle root.", "Packaging script leaves its product.");
        await qualification.RunAsync(new("pwsh", product,
            ["-NoLogo", "-NoProfile", "-NonInteractive", "-File", script,
                "-OutputDirectory", originals, "-StageDirectory", stage,
                "-ExpectedVersion", plan.Version, "-ExpectedRevision", plan.Subject.Revision,
                "-ExpectedInformationalVersion", plan.InformationalVersion], 2400, environment));
    }

    internal static void Inspect(string archive, string stage)
    {
        // Only the staged tree supplies file paths. ZIP names are lookup keys.
        var expected = Directory.EnumerateFiles(stage, "*", SearchOption.AllDirectories)
            .ToDictionary(path => OwnedPath.RelativeWithin(stage, path,
                "Bundle payload escapes its root."), path => new FileInfo(path).Length,
                StringComparer.Ordinal);
        using ZipArchive zip = ZipFile.OpenRead(archive);
        OwnedPath.RequireArchiveNames(zip.Entries.Select(entry => entry.FullName));
        foreach (ZipArchiveEntry entry in zip.Entries)
        {
            string name = entry.FullName;
            if (name.Split('/').Any(segment => segment.EndsWith('.') || segment.EndsWith(' ')) ||
                (entry.ExternalAttributes >> 16 & 0xF000) is not (0 or 0x8000) ||
                (entry.ExternalAttributes & (int)(FileAttributes.Directory |
                    FileAttributes.ReparsePoint)) != 0 ||
                !expected.Remove(name, out long size) || size != entry.Length)
                throw new InvalidDataException("Unexpected portable bundle member: " + name);
        }
        if (expected.Count != 0)
            throw new InvalidDataException("Portable bundle omits staged files.");
    }

    internal static void RequireLayout(string root)
    {
        foreach (string item in Required)
            if (!File.Exists(Path.Combine(root, item)) || new FileInfo(Path.Combine(root, item))
                    .Length == 0)
                throw new InvalidDataException("Missing or empty bundle entry: " + item);
        foreach (string path in Directory.EnumerateFiles(root, "*", SearchOption.AllDirectories))
        {
            if (path.EndsWith(".exe", StringComparison.OrdinalIgnoreCase))
                PortableArchivePreparation.RequireExecutable(path, "win-x64");
            else if (path.EndsWith(".dll", StringComparison.OrdinalIgnoreCase) ||
                path.EndsWith(".json", StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("Unexpected managed bundle file.");
        }
        if (!Directory.EnumerateFileSystemEntries(Path.Combine(root, "bin"))
                .Select(Path.GetFileName).ToHashSet(StringComparer.Ordinal)
                .SetEquals(Commands.Select(Path.GetFileName)))
            throw new InvalidDataException("Unexpected public bundle command.");
    }

    internal static async Task ConsumeAsync(string checkout, string product, string scratch,
        string consumer, IReadOnlyDictionary<string, string?> environment,
        ReleaseQualification qualification)
    {
        RequireLayout(consumer);
        string venv = Path.Combine(scratch, "venv");
        var tools = new Dictionary<string, string?>(environment, StringComparer.OrdinalIgnoreCase)
        {
            ["UV_PROJECT_ENVIRONMENT"] = venv,
            ["VIRTUAL_ENV"] = null,
        };
        await qualification.RunAsync(new("uv", checkout,
            ["sync", "--locked", "--no-dev", "--no-install-workspace", "--no-python-downloads",
                "--no-managed-python", "--package", "dev-credential-bridge-keyring"], 300, tools));

        string home = Path.Combine(scratch, "probe");
        Directory.CreateDirectory(home);
        var isolated = ReleasePreparationContext.CreateHomeEnvironment(
            ["PATH", "SystemRoot", "WINDIR", "PATHEXT", "COMSPEC", "DOTNET_ROOT"],
            [("DOTNET_BUNDLE_EXTRACT_BASE_DIR", Path.Combine(home, "runtime")),
                ("DOTNET_SKIP_FIRST_TIME_EXPERIENCE", "1"), ("DOTNET_CLI_TELEMETRY_OPTOUT", "1"),
                ("GIT_CONFIG_NOSYSTEM", "1"),
                ("GIT_CONFIG_GLOBAL", Path.Combine(home, "gitconfig")),
                ("GIT_TERMINAL_PROMPT", "0")], home, Path.Combine(home, "tmp"));
        await qualification.RunAsync(new(Path.Combine(venv, "Scripts", "python.exe"), home,
            ["-I", "-B", Path.Combine(product, Probe), consumer], 120, isolated,
            InheritEnvironment: false, CloseStandardInput: true));
    }
}
