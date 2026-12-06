using System.Text;
using System.Text.Json;

namespace DevCredentialBridge;

internal sealed class EntraResult(string outcome, string? accessToken = null)
{
    internal string Outcome { get; } = outcome;
    internal string? AccessToken { get; } = accessToken;
}

internal static class EntraProtocol
{
    internal const string AzureDevOpsScope = "499b84ac-1321-427f-aa17-267ca6975798/.default";
    private const int MaxBearerLength = 65535 - 12; // "credential=" and LF.
    private static readonly UTF8Encoding StrictUtf8 = new(false, true);
    private static readonly HashSet<string> TypedFailures = new(StringComparer.Ordinal)
    {
        "invalid_request", "interaction_required", "account_ambiguous",
        "identity_validation_failed", "cancelled", "denied", "mechanism_unavailable",
        "temporarily_unavailable", "timeout", "internal_failure",
    };
    private static readonly string[] SuccessFields =
    [
        "accessToken", "tokenType", "expiresOn", "accountEmail", "tenantId", "authority",
        "scopes", "mechanism", "interaction", "warnings", "correlationId",
    ];
    private static readonly string[] PrivateFields =
        ["refreshToken", "idToken", "authorizationCode", "claims"];

    internal static EntraResult ReadResult(
        int exitCode,
        ReadOnlyMemory<byte> output,
        EntraIdentity identity,
        bool allowInteraction,
        DateTimeOffset now
    )
    {
        ReadOnlySpan<byte> bytes = output.Span;
        if (exitCode is not (0 or 1)
            || !bytes.EndsWith("\n"u8)
            || bytes[..^1].ContainsAny((byte)'\r', (byte)'\n'))
        {
            return new("transport_failure");
        }

        try
        {
            _ = StrictUtf8.GetCharCount(bytes);
            using JsonDocument document = JsonDocument.Parse(
                output[..^1],
                new() { AllowDuplicateProperties = false, MaxDepth = 16 }
            );
            JsonElement result = document.RootElement;
            if (result.ValueKind != JsonValueKind.Object
                || !result.TryGetProperty("protocol", out JsonElement protocol)
                || protocol.ValueKind != JsonValueKind.Number
                || !protocol.TryGetInt32(out int version)
                || version != 1
                || PrivateFields.Any(field => result.TryGetProperty(field, out _)))
            {
                return new("invalid_result");
            }

            string? outcome = BridgeConfiguration.ReadString(result, "outcome");
            if (exitCode == 1)
            {
                return outcome is not null
                    && TypedFailures.Contains(outcome)
                    && IsReason(BridgeConfiguration.ReadString(result, "reason"))
                    && !SuccessFields.Any(field => result.TryGetProperty(field, out _))
                    ? new(outcome)
                    : new("invalid_result");
            }

            string? token = BridgeConfiguration.ReadString(result, "accessToken");
            return outcome == "success"
                && IsBearer(token)
                && StringComparer.OrdinalIgnoreCase.Equals(
                    BridgeConfiguration.ReadString(result, "tokenType"),
                    "Bearer"
                )
                && MatchesIdentity(result, identity)
                && IsAllowedInteraction(
                    BridgeConfiguration.ReadString(result, "interaction"),
                    allowInteraction
                )
                && BridgeConfiguration.ReadString(result, "mechanism") == "wam"
                && IsUnexpired(result, now)
                && HasValidMetadata(result)
                ? new("success", token)
                : new("invalid_result");
        }
        catch (Exception exception) when (
            exception is JsonException or DecoderFallbackException or InvalidOperationException)
        {
            return new("invalid_result");
        }
    }

    private static bool MatchesIdentity(JsonElement result, EntraIdentity identity)
    {
        const string authorityPrefix = "https://login.microsoftonline.com/";
        string tenant = identity.TenantId.ToString("D");
        string? authority = BridgeConfiguration.ReadString(result, "authority");
        return StringComparer.OrdinalIgnoreCase.Equals(
                BridgeConfiguration.ReadString(result, "accountEmail"), identity.AccountEmail)
            && StringComparer.OrdinalIgnoreCase.Equals(
                BridgeConfiguration.ReadString(result, "tenantId"), tenant)
            && authority is not null
            && authority.StartsWith(authorityPrefix, StringComparison.Ordinal)
            && authority.AsSpan(authorityPrefix.Length)
                .Equals(tenant, StringComparison.OrdinalIgnoreCase);
    }

    private static bool IsAllowedInteraction(string? interaction, bool allowInteraction) =>
        interaction == "silent" || (allowInteraction && interaction == "interactive");

    private static bool IsUnexpired(JsonElement result, DateTimeOffset now) =>
        result.TryGetProperty("expiresOn", out JsonElement expiry)
        && expiry.ValueKind == JsonValueKind.String
        && expiry.GetString() is { Length: > 19 } timestamp
        && timestamp.AsSpan(19).ContainsAny('Z', '+', '-')
        && expiry.TryGetDateTimeOffset(out DateTimeOffset expiresOn)
        && expiresOn > now;

    private static bool HasValidMetadata(JsonElement result)
    {
        if (!result.TryGetProperty("scopes", out JsonElement scopes)
            || scopes.ValueKind != JsonValueKind.Array
            || scopes.EnumerateArray().Any(scope =>
                scope.ValueKind != JsonValueKind.String || scope.GetString()!.Length == 0)
            || !result.TryGetProperty("warnings", out JsonElement warnings)
            || warnings.ValueKind != JsonValueKind.Array)
        {
            return false;
        }

        var seen = new HashSet<string>(StringComparer.Ordinal);
        foreach (JsonElement warning in warnings.EnumerateArray())
        {
            if (warning.ValueKind != JsonValueKind.String
                || warning.GetString() is not ("persistence_unconfirmed" or "persistence_failed")
                || !seen.Add(warning.GetString()!))
            {
                return false;
            }
        }

        return !result.TryGetProperty("correlationId", out JsonElement correlation)
            || (correlation.ValueKind == JsonValueKind.String
                && correlation.GetString() is { Length: 36 } correlationId
                && Guid.TryParseExact(correlationId, "D", out _));
    }

    private static bool IsReason(string? reason) =>
        reason is { Length: > 0 and <= 64 }
        && char.IsAsciiLetterLower(reason[0])
        && reason.All(character => char.IsAsciiLetterLower(character)
            || char.IsAsciiDigit(character) || character == '_');

    private static bool IsBearer(string? token)
    {
        if (token is not { Length: > 0 and <= MaxBearerLength })
        {
            return false;
        }

        ReadOnlySpan<char> characters = token.AsSpan().TrimEnd('=');
        foreach (char character in characters)
        {
            if (!char.IsAsciiLetterOrDigit(character)
                && character is not ('-' or '.' or '_' or '~' or '+' or '/'))
            {
                return false;
            }
        }

        return !characters.IsEmpty;
    }
}
