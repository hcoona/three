using System.Text.Json;
using System.Text.Json.Nodes;

namespace EngineeringHarness;

internal static class CopilotPrompt
{
    internal static string Respond(TextReader input, Advisory advisory)
    {
        if (HasCue(input) && advisory.Read() is { Current: false } advice)
            return new JsonObject { ["additionalContext"] = advice.Message }.ToJsonString();
        return "{}";
    }

    private static bool HasCue(TextReader input)
    {
        try
        {
            var payload = JsonElement.Parse(input.ReadToEnd());
            return payload.ValueKind == JsonValueKind.Object &&
                payload.TryGetProperty("prompt", out var prompt) &&
                prompt.ValueKind == JsonValueKind.String && IsCue(prompt.GetString()!.Trim());
        }
        catch (Exception ex) when (ex is JsonException or InvalidOperationException or IOException)
        {
            // An unreadable event is not a signal. Never echo its content.
            return false;
        }
    }

    private static bool IsCue(string prompt) =>
        prompt.StartsWith("[decision]", StringComparison.Ordinal) ||
        prompt.StartsWith("[implement]", StringComparison.Ordinal) ||
        prompt.Equals("continue", StringComparison.OrdinalIgnoreCase) ||
        prompt == "\u7ee7\u7eed";
}
