using System.Text;
using System.Text.Json;

namespace DevCredentialBridge;

internal sealed record EntraIdentity(string AccountEmail, string TenantSelector, string ProfilePath)
{
    private const string PersonalTenant = "9188040d-6c67-4c5b-b112-36a304b66dad";

    internal bool AcceptsTenant(string actual) =>
        IsCanonicalTenant(actual) && TenantSelector switch
        {
            "common" => true,
            "organizations" => !actual.Equals(PersonalTenant, StringComparison.OrdinalIgnoreCase),
            _ => actual.Equals(TenantSelector, StringComparison.OrdinalIgnoreCase),
        };

    private static bool IsCanonicalTenant(string value) =>
        Guid.TryParseExact(value, "D", out Guid tenant)
        && tenant != Guid.Empty
        && value.Equals(tenant.ToString("D"), StringComparison.OrdinalIgnoreCase);
}

internal sealed record EntraBinding(string Organization, EntraIdentity Identity);

internal sealed record NpmBinding(string RegistryScope, EntraIdentity Identity);

internal sealed record BridgeConfiguration(
    string EntraExecutable,
    IReadOnlyList<EntraBinding> Bindings
)
{
    private const int MaxConfigurationBytes = 64 * 1024;

    private IReadOnlyList<ArtifactBinding> NuGetBindings { get; init; } = [];

    private IReadOnlyList<ArtifactBinding> PythonBindings { get; init; } = [];

    private IReadOnlyDictionary<string, NpmBinding> NpmBindings { get; init; } =
        new Dictionary<string, NpmBinding>(StringComparer.Ordinal);

    internal NpmBinding? SelectNpmBinding(string name) => NpmBindings.GetValueOrDefault(name);

    internal static string DefaultPath
    {
        get
        {
            string settings = Environment.GetFolderPath(
                OperatingSystem.IsWindows()
                    ? Environment.SpecialFolder.LocalApplicationData
                    : Environment.SpecialFolder.ApplicationData,
                Environment.SpecialFolderOption.DoNotVerify
            );
            if (!Path.IsPathFullyQualified(settings))
            {
                throw new InvalidDataException();
            }

            return Path.Combine(settings, "DevCredentialBridge", "config.json");
        }
    }

    internal static BridgeConfiguration Load(string path)
    {
        using FileStream stream = File.OpenRead(path);
        byte[] bytes = new byte[MaxConfigurationBytes + 1];
        int count = stream.ReadAtLeast(bytes, bytes.Length, throwOnEndOfStream: false);
        if (count > MaxConfigurationBytes)
        {
            throw new InvalidDataException();
        }

        return Parse(bytes.AsMemory(0, count));
    }

    internal static BridgeConfiguration LoadOperatorConfiguration() =>
        Load(GetOperatorConfigurationPath());

    internal static string GetOperatorConfigurationPath()
    {
        string path = Environment.GetEnvironmentVariable("DEV_CREDENTIAL_BRIDGE_CONFIG")
            ?? DefaultPath;
        if (!Path.IsPathFullyQualified(path))
        {
            throw new InvalidDataException();
        }

        return path;
    }

    internal EntraIdentity? SelectNuGetBinding(Uri source, string? accountEmail) =>
        SelectArtifactBinding(NuGetBindings, AzureArtifactsSource.ReadKey(source), accountEmail);

    internal EntraIdentity? SelectPythonBinding(string sourceKey, string? accountEmail) =>
        SelectArtifactBinding(PythonBindings, sourceKey, accountEmail);

    private static EntraIdentity? SelectArtifactBinding(
        IReadOnlyList<ArtifactBinding> bindings,
        string? sourceKey,
        string? accountEmail
    )
    {
        if (sourceKey is null)
        {
            return null;
        }

        EntraIdentity? match = null;
        foreach (ArtifactBinding binding in bindings)
        {
            if (!StringComparer.Ordinal.Equals(binding.SourceKey, sourceKey)
                || (accountEmail is not null
                    && !StringComparer.OrdinalIgnoreCase.Equals(
                        binding.Identity.AccountEmail,
                        accountEmail
                    )))
            {
                continue;
            }

            if (match is not null)
            {
                return null;
            }

            match = binding.Identity;
        }

        return match;
    }

    internal static BridgeConfiguration Parse(ReadOnlyMemory<byte> bytes)
    {
        if (bytes.Length > MaxConfigurationBytes)
        {
            throw new InvalidDataException();
        }

        // Content written by a Windows text editor may begin with a UTF-8 BOM.
        if (bytes.Span.StartsWith(new byte[] { 0xEF, 0xBB, 0xBF }))
        {
            bytes = bytes[3..];
        }

        _ = new UTF8Encoding(false, true).GetCharCount(bytes.Span);
        using JsonDocument document = JsonDocument.Parse(
            bytes,
            new() { AllowDuplicateProperties = false }
        );
        JsonElement root = document.RootElement;
        if (root.ValueKind != JsonValueKind.Object)
        {
            throw new InvalidDataException();
        }

        bool hasNuGetBindings = root.TryGetProperty("nugetBindings", out JsonElement nugetBindings);
        bool hasPythonBindings = root.TryGetProperty(
            "pythonBindings",
            out JsonElement pythonBindings
        );
        bool hasNpmBindings = root.TryGetProperty("npmBindings", out JsonElement npmBindings);
        int expectedKeys = 3
            + (hasNuGetBindings ? 1 : 0)
            + (hasPythonBindings ? 1 : 0)
            + (hasNpmBindings ? 1 : 0);
        if (root.EnumerateObject().Count() != expectedKeys
            || !root.TryGetProperty("version", out JsonElement versionValue)
            || versionValue.ValueKind != JsonValueKind.Number
            || !versionValue.TryGetInt32(out int version)
            || version != 1
            || ReadString(root, "entraExecutable") is not { } executable
            || !IsWindowsPath(executable)
            || !executable.EndsWith(".exe", StringComparison.OrdinalIgnoreCase)
            || !root.TryGetProperty("bindings", out JsonElement gitBindings)
            || gitBindings.ValueKind != JsonValueKind.Array
            || (hasNuGetBindings && nugetBindings.ValueKind != JsonValueKind.Array)
            || (hasPythonBindings && pythonBindings.ValueKind != JsonValueKind.Array)
            || (hasNpmBindings && npmBindings.ValueKind != JsonValueKind.Array))
        {
            throw new InvalidDataException();
        }

        return new(executable, ReadGitBindings(gitBindings))
        {
            NuGetBindings = hasNuGetBindings
                ? ReadArtifactBindings(nugetBindings, AzureArtifactsSource.ReadKey)
                : [],
            PythonBindings = hasPythonBindings
                ? ReadArtifactBindings(pythonBindings, AzureArtifactsSource.ReadPythonKey)
                : [],
            NpmBindings = hasNpmBindings ? ReadNpmBindings(npmBindings) : [],
        };
    }

    private static List<EntraBinding> ReadGitBindings(JsonElement entries)
    {
        var bindings = new List<EntraBinding>();
        foreach (JsonElement entry in entries.EnumerateArray())
        {
            if (!HasExactKeys(entry, "organization", "accountEmail", "tenantId", "profile")
                || ReadString(entry, "organization") is not { } organization
                || !IsOrganization(organization))
            {
                throw new InvalidDataException();
            }

            EntraIdentity identity = ReadIdentity(entry);
            if (bindings.Exists(binding =>
                StringComparer.OrdinalIgnoreCase.Equals(binding.Organization, organization)
                && StringComparer.OrdinalIgnoreCase.Equals(
                    binding.Identity.AccountEmail,
                    identity.AccountEmail
                )))
            {
                throw new InvalidDataException();
            }

            bindings.Add(new(organization, identity));
        }

        return bindings;
    }

    private static List<ArtifactBinding> ReadArtifactBindings(
        JsonElement entries,
        Func<Uri, string?> readKey
    )
    {
        var bindings = new List<ArtifactBinding>();
        foreach (JsonElement entry in entries.EnumerateArray())
        {
            if (!HasExactKeys(entry, "source", "accountEmail", "tenantId", "profile")
                || !Uri.TryCreate(ReadString(entry, "source"), UriKind.Absolute, out Uri? source)
                || readKey(source) is not { } sourceKey)
            {
                throw new InvalidDataException();
            }

            EntraIdentity identity = ReadIdentity(entry);
            if (bindings.Exists(binding =>
                StringComparer.Ordinal.Equals(binding.SourceKey, sourceKey)
                && StringComparer.OrdinalIgnoreCase.Equals(
                    binding.Identity.AccountEmail,
                    identity.AccountEmail
                )))
            {
                throw new InvalidDataException();
            }

            bindings.Add(new(sourceKey, identity));
        }

        return bindings;
    }

    private static Dictionary<string, NpmBinding> ReadNpmBindings(JsonElement entries)
    {
        var bindings = new Dictionary<string, NpmBinding>(StringComparer.Ordinal);
        foreach (JsonElement entry in entries.EnumerateArray())
        {
            if (!HasExactKeys(entry, "name", "registry", "accountEmail", "tenantId", "profile")
                || ReadString(entry, "name") is not { } name
                || !IsNpmBindingName(name)
                || !Uri.TryCreate(
                    ReadString(entry, "registry"),
                    UriKind.Absolute,
                    out Uri? registry
                )
                || AzureArtifactsSource.ReadNpmScope(registry) is not { } scope
                || !bindings.TryAdd(name, new(scope, ReadIdentity(entry))))
            {
                throw new InvalidDataException();
            }
        }

        return bindings;
    }

    internal static bool IsNpmBindingName(string name) =>
        name.Length is > 0 and <= 64
        && name.All(character =>
            char.IsAsciiLetterOrDigit(character) || character is '-' or '_' or '.'
        );

    private static EntraIdentity ReadIdentity(JsonElement entry)
    {
        if (ReadString(entry, "accountEmail") is not { } account
            || !IsEmail(account)
            || ReadString(entry, "tenantId") is not { } tenant
            || ReadString(entry, "profile") is not { } profile
            || !IsWindowsPath(profile))
        {
            throw new InvalidDataException();
        }

        if (tenant is "common" or "organizations")
        {
            return new(account, tenant, profile);
        }

        // Preserve the original version 1 GUID reader and its canonical argv spelling.
        if (!Guid.TryParseExact(tenant, "D", out Guid exact) || exact == Guid.Empty)
        {
            throw new InvalidDataException();
        }

        return new(account, exact.ToString("D"), profile);
    }

    internal static bool IsOrganization(string value) =>
        value.Length is > 0 and <= 50
        && value.All(character => char.IsAsciiLetterOrDigit(character) || character == '-');

    internal static bool IsWindowsPath(string value) =>
        value.Length is > 3 and <= 32767
        && char.IsAsciiLetter(value[0])
        && value[1] == ':'
        && value[2] is '\\' or '/'
        && !value.Any(char.IsControl);

    private static bool IsEmail(string value)
    {
        int at = value.IndexOf('@', StringComparison.Ordinal);
        return value.Length <= 320
            && at > 0
            && at < value.Length - 1
            && at == value.LastIndexOf('@')
            && !value.Any(character =>
                char.IsWhiteSpace(character) || char.IsControl(character) || character == '\uFEFF');
    }

    internal static string? ReadString(JsonElement value, string property) =>
        value.TryGetProperty(property, out JsonElement element)
            && element.ValueKind == JsonValueKind.String
            ? element.GetString()
            : null;

    private static bool HasExactKeys(JsonElement value, params string[] keys) =>
        value.ValueKind == JsonValueKind.Object
        && value.EnumerateObject().Count() == keys.Length
        && keys.All(key => value.TryGetProperty(key, out _));

    private sealed record ArtifactBinding(string SourceKey, EntraIdentity Identity);
}
