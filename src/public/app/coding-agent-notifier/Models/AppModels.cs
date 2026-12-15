using System.Text.Json;
using System.Text.Json.Serialization;

namespace Hcoona.CodingAgentNotifier;

internal sealed class CopilotCliSessionEventInput
{
    [JsonPropertyName("session_id")]
    public string SessionId { get; set; } = string.Empty;

    [JsonPropertyName("timestamp")]
    public string Timestamp { get; set; } = string.Empty;

    [JsonPropertyName("cwd")]
    public string Cwd { get; set; } = string.Empty;

    [JsonPropertyName("event_id")]
    public string EventId { get; set; } = string.Empty;

    [JsonPropertyName("event_type")]
    public string EventType { get; set; } = string.Empty;

    [JsonPropertyName("deliver_after")]
    public string? DeliverAfter { get; set; }

    [JsonPropertyName("summary")]
    public string? Summary { get; set; }

    [JsonPropertyName("summary_source")]
    public string? SummarySource { get; set; }

    [JsonPropertyName("message")]
    public string? Message { get; set; }
}

internal sealed class NotificationSummary
{
    public string? Status { get; set; }

    public string? Summary { get; set; }

    public List<string> Details { get; set; } = [];

    public List<string> ChangedFiles { get; set; } = [];

    public List<string> NextSteps { get; set; } = [];
}

internal sealed class TelegramSendMessageRequest
{
    [JsonPropertyName("chat_id")]
    public string ChatId { get; set; } = string.Empty;

    [JsonPropertyName("text")]
    public string Text { get; set; } = string.Empty;

    [JsonPropertyName("parse_mode")]
    public string ParseMode { get; set; } = "HTML";
}

internal sealed class TelegramResponseParameters
{
    [JsonPropertyName("retry_after")]
    public int? RetryAfterSeconds { get; set; }
}

internal sealed class TelegramApiResponse
{
    [JsonPropertyName("ok")]
    public bool Ok { get; set; }

    [JsonPropertyName("description")]
    public string? Description { get; set; }

    [JsonPropertyName("error_code")]
    public int? ErrorCode { get; set; }

    [JsonPropertyName("parameters")]
    public TelegramResponseParameters? Parameters { get; set; }
}

internal sealed class VsCodeUserSettingsDocument
{
    [JsonPropertyName(AppConstants.ChatHookFilesLocationsSettingName)]
    public Dictionary<string, bool>? ChatHookFilesLocations { get; set; }

    [JsonExtensionData]
    public Dictionary<string, JsonElement>? AdditionalProperties { get; set; }
}

internal sealed record VsCodeSettingsWritePlan(
    string SettingsPath,
    string SerializedSettings,
    string OriginalContent);

internal sealed record ConfigurationPlanResult(
    bool Applied,
    string Message,
    VsCodeSettingsWritePlan? WritePlan = null);

internal class UserPathOverrides
{
    public DirectoryInfo? InstallRoot { get; init; }

    public FileInfo? ManagedHookFilePath { get; init; }

    public FileInfo? CopilotCliHookFilePath { get; init; }

    public IReadOnlyList<FileInfo>? VsCodeSettingsPaths { get; init; }
}

internal sealed class InstallCommandOptions : UserPathOverrides
{
    public string? TelegramBotToken { get; init; }

    public string? TelegramChatId { get; init; }

    public bool SkipSecretPrompt { get; init; }

    public FileInfo? BinaryPath { get; init; }
}

internal sealed class UninstallCommandOptions : UserPathOverrides
{
    public bool RemoveSecrets { get; init; }
}

internal sealed class TestNotificationCommandOptions : UserPathOverrides
{
    public string? Message { get; init; }
}

internal sealed class SecretCommandOptions : UserPathOverrides
{
    public string? TelegramBotToken { get; init; }

    public string? TelegramChatId { get; init; }

    public bool Prompt { get; init; }
}

internal sealed record UserInstallationPaths(
    string InstallRoot,
    string InstalledBinaryPath,
    string ManagedHookFilePath,
    string CopilotCliHookFilePath,
    IReadOnlyList<string> VsCodeSettingsPaths,
    string UserLogFilePath);

internal sealed record TelegramCredentials(string BotToken, string ChatId, string Source);

internal sealed record StoredTelegramSecrets(string? BotToken, string? ChatId);

internal sealed record GitRepositoryMetadata(
    string TopLevelPath,
    string RepositoryName,
    string? BranchName,
    string? CommitId);

internal sealed class NotificationContext
{
    public string SessionId { get; init; } = string.Empty;

    public string TurnId { get; init; } = string.Empty;

    public string StopTimestamp { get; init; } = string.Empty;

    public string SentAt { get; init; } = string.Empty;

    public string WorkspacePath { get; init; } = string.Empty;

    public string HostName { get; init; } = string.Empty;

    public string ExecutionEnvironment { get; init; } = string.Empty;

    public string? RepositoryName { get; init; }

    public string? BranchName { get; init; }

    public string? CommitId { get; init; }

    public string? TranscriptPath { get; init; }

    public string Heading { get; init; } = "✅ Copilot 当前轮已完成";

    public string IdentifierLabel { get; init; } = "轮次 ID";

    public string EventTimestampLabel { get; init; } = "Stop 时间";

    public string BodyLabel { get; init; } = "摘要";

    public string MissingBodyText { get; init; } = "当前轮未生成摘要。";
}

internal sealed record ProcessExecutionResult(
    int ExitCode,
    string StandardOutput,
    string StandardError)
{
    public bool Succeeded => ExitCode == 0;
}

internal sealed record ProcessLogOptions(
    bool IncludeArgumentsInLogs = true,
    bool IncludeWorkingDirectoryInLogs = true,
    bool IncludeStandardErrorInLogs = true);

internal sealed record ConfigurationApplyResult(
    bool Applied,
    string Message,
    string? CandidatePath = null);
