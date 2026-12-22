using System.Text.Json.Serialization;

namespace Hcoona.CodingAgentNotifier;

[JsonSourceGenerationOptions(
    WriteIndented = true,
    DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull)]
[JsonSerializable(typeof(CopilotCliSessionEventInput))]
[JsonSerializable(typeof(TelegramSendMessageRequest))]
[JsonSerializable(typeof(TelegramApiResponse))]
[JsonSerializable(typeof(VsCodeUserSettingsDocument))]
internal sealed partial class AppJsonSerializerContext : JsonSerializerContext
{
}
