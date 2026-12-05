using System.Text;
using System.Text.Json;

namespace DevCredentialBridge;

internal sealed record EntraBinding(
    string Organization,
    string AccountEmail,
    Guid TenantId,
    string ProfilePath
);

internal sealed record BridgeConfiguration(
    string EntraExecutable,
    IReadOnlyList<EntraBinding> Bindings
)
{
    private const int MaxConfigurationBytes = 64 * 1024;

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
        if (!HasExactKeys(root, "version", "entraExecutable", "bindings")
            || root.GetProperty("version").ValueKind != JsonValueKind.Number
            || !root.GetProperty("version").TryGetInt32(out int version)
            || version != 1
            || ReadString(root, "entraExecutable") is not { } executable
            || !IsWindowsPath(executable)
            || !executable.EndsWith(".exe", StringComparison.OrdinalIgnoreCase)
            || root.GetProperty("bindings").ValueKind != JsonValueKind.Array)
        {
            throw new InvalidDataException();
        }

        var bindings = new List<EntraBinding>();
        foreach (JsonElement entry in root.GetProperty("bindings").EnumerateArray())
        {
            if (!HasExactKeys(entry, "organization", "accountEmail", "tenantId", "profile")
                || ReadString(entry, "organization") is not { } organization
                || !IsOrganization(organization)
                || ReadString(entry, "accountEmail") is not { } account
                || !IsEmail(account)
                || !Guid.TryParseExact(ReadString(entry, "tenantId"), "D", out Guid tenant)
                || tenant == Guid.Empty
                || ReadString(entry, "profile") is not { } profile
                || !IsWindowsPath(profile))
            {
                throw new InvalidDataException();
            }

            if (bindings.Exists(binding =>
                StringComparer.OrdinalIgnoreCase.Equals(binding.Organization, organization)
                && StringComparer.OrdinalIgnoreCase.Equals(binding.AccountEmail, account)))
            {
                throw new InvalidDataException();
            }

            bindings.Add(new(organization, account, tenant, profile));
        }

        return new(executable, bindings);
    }

    internal static bool IsOrganization(string value) =>
        value.Length is > 0 and <= 50
        && value.All(character => char.IsAsciiLetterOrDigit(character) || character == '-');

    private static bool IsWindowsPath(string value) =>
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
}
