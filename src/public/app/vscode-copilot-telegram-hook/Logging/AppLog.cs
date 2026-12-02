using Microsoft.Extensions.Logging;

namespace Hcoona.VsCodeCopilotTelegramHook.Logging;

// Keep one declaration so the telemetry source generator emits the log methods in source order.
internal static partial class AppLog
{
    // Child processes
    [LoggerMessage(
        EventId = 1000,
        EventName = nameof(StartingProcess),
        Level = LogLevel.Debug,
        Message = "Starting process {FileName} {Arguments} in {WorkingDirectory}.")]
    public static partial void StartingProcess(
        ILogger logger,
        string fileName,
        string arguments,
        string workingDirectory);

    [LoggerMessage(
        EventId = 1001,
        EventName = nameof(ProcessStartFailed),
        Level = LogLevel.Error,
        Message = "Failed to start process {FileName} {Arguments}.")]
    public static partial void ProcessStartFailed(
        ILogger logger,
        Exception exception,
        string fileName,
        string arguments);

    [LoggerMessage(
        EventId = 1002,
        EventName = nameof(CancellingProcess),
        Level = LogLevel.Warning,
        Message = "Cancelling process {FileName} {Arguments}; attempting to terminate it.")]
    public static partial void CancellingProcess(
        ILogger logger,
        string fileName,
        string arguments);

    [LoggerMessage(
        EventId = 1003,
        EventName = nameof(ProcessExited),
        Level = LogLevel.Debug,
        Message = "Process {FileName} exited with code {ExitCode}.")]
    public static partial void ProcessExited(
        ILogger logger,
        string fileName,
        int exitCode);

    [LoggerMessage(
        EventId = 1004,
        EventName = nameof(ProcessFailed),
        Level = LogLevel.Warning,
        Message = "Process {FileName} failed with exit code {ExitCode}. stderr={StandardError}")]
    public static partial void ProcessFailed(
        ILogger logger,
        string fileName,
        int exitCode,
        string standardError);

    // Git repository metadata
    [LoggerMessage(
        EventId = 1100,
        EventName = nameof(ProbingGitMetadata),
        Level = LogLevel.Debug,
        Message = "Probing git metadata for {WorkspacePath}.")]
    public static partial void ProbingGitMetadata(ILogger logger, string workspacePath);

    [LoggerMessage(
        EventId = 1101,
        EventName = nameof(WorkspaceNotGitRepo),
        Level = LogLevel.Debug,
        Message = "Workspace {WorkspacePath} does not appear to be inside a git repository.")]
    public static partial void WorkspaceNotGitRepo(ILogger logger, string workspacePath);

    [LoggerMessage(
        EventId = 1102,
        EventName = nameof(ResolvedGitMetadata),
        Level = LogLevel.Debug,
        Message =
            "Resolved git metadata for {WorkspacePath}: repository={RepositoryName}, "
            + "branch={BranchName}, commit={CommitId}.")]
    public static partial void ResolvedGitMetadata(
        ILogger logger,
        string workspacePath,
        string repositoryName,
        string branchName,
        string commitId);

    [LoggerMessage(
        EventId = 1103,
        EventName = nameof(GitCommandNoMetadata),
        Level = LogLevel.Debug,
        Message =
            "Git command {GitCommand} {GitArgument} did not return metadata for "
            + "{WorkingDirectory}.")]
    public static partial void GitCommandNoMetadata(
        ILogger logger,
        string gitCommand,
        string gitArgument,
        string workingDirectory);

    [LoggerMessage(
        EventId = 1104,
        EventName = nameof(GitCommandFailed),
        Level = LogLevel.Warning,
        Message = "Git command {GitCommand} {GitArgument} failed for {WorkingDirectory}.")]
    public static partial void GitCommandFailed(
        ILogger logger,
        Exception exception,
        string gitCommand,
        string gitArgument,
        string workingDirectory);

    // Telegram credentials
    [LoggerMessage(
        EventId = 1200,
        EventName = nameof(MissingTelegramCredentials),
        Level = LogLevel.Error,
        Message =
            "Telegram credentials are missing after checking environment variables "
            + "and gopass.")]
    public static partial void MissingTelegramCredentials(ILogger logger);

    [LoggerMessage(
        EventId = 1201,
        EventName = nameof(ResolvedTelegramCredentials),
        Level = LogLevel.Information,
        Message = "Resolved Telegram credentials from {CredentialSource}.")]
    public static partial void ResolvedTelegramCredentials(ILogger logger, string credentialSource);

    [LoggerMessage(
        EventId = 1202,
        EventName = nameof(GopassAvailabilityChecked),
        Level = LogLevel.Debug,
        Message = "gopass availability check returned {ExitCode}.")]
    public static partial void GopassAvailabilityChecked(ILogger logger, int exitCode);

    [LoggerMessage(
        EventId = 1203,
        EventName = nameof(GopassUnavailable),
        Level = LogLevel.Warning,
        Message = "gopass is not available on PATH.")]
    public static partial void GopassUnavailable(ILogger logger, Exception exception);

    [LoggerMessage(
        EventId = 1204,
        EventName = nameof(MissingCredentialInput),
        Level = LogLevel.Error,
        Message = "Telegram credential storage failed because one or more values are missing.")]
    public static partial void MissingCredentialInput(ILogger logger);

    [LoggerMessage(
        EventId = 1205,
        EventName = nameof(StoredTelegramCredentials),
        Level = LogLevel.Information,
        Message = "Stored Telegram credentials in gopass.")]
    public static partial void StoredTelegramCredentials(ILogger logger);

    [LoggerMessage(
        EventId = 1213,
        EventName = nameof(UsingExistingTelegramCredentials),
        Level = LogLevel.Information,
        Message = "Using existing stored Telegram credentials without overwriting them.")]
    public static partial void UsingExistingTelegramCredentials(ILogger logger);

    [LoggerMessage(
        EventId = 1206,
        EventName = nameof(SkippingSecretRemoval),
        Level = LogLevel.Debug,
        Message = "Skipping Telegram secret removal because gopass is unavailable.")]
    public static partial void SkippingSecretRemoval(ILogger logger);

    [LoggerMessage(
        EventId = 1207,
        EventName = nameof(RemovedTelegramCredentials),
        Level = LogLevel.Information,
        Message = "Removed stored Telegram secrets from gopass when present.")]
    public static partial void RemovedTelegramCredentials(ILogger logger);

    [LoggerMessage(
        EventId = 1208,
        EventName = nameof(MissingSecretValue),
        Level = LogLevel.Debug,
        Message = "gopass did not return a value for secret path {SecretPath}.")]
    public static partial void MissingSecretValue(ILogger logger, string secretPath);

    [LoggerMessage(
        EventId = 1209,
        EventName = nameof(ReadSecretFailed),
        Level = LogLevel.Warning,
        Message = "Failed to read Telegram secret path {SecretPath}.")]
    public static partial void ReadSecretFailed(
        ILogger logger,
        Exception exception,
        string secretPath);

    [LoggerMessage(
        EventId = 1210,
        EventName = nameof(StoreSecretFailed),
        Level = LogLevel.Error,
        Message = "Failed to store Telegram secret at {SecretPath}. stderr={StandardError}")]
    public static partial void StoreSecretFailed(
        ILogger logger,
        string secretPath,
        string standardError);

    [LoggerMessage(
        EventId = 1211,
        EventName = nameof(SecretRemovalCompleted),
        Level = LogLevel.Debug,
        Message = "gopass removal for secret path {SecretPath} exited with code {ExitCode}.")]
    public static partial void SecretRemovalCompleted(
        ILogger logger,
        string secretPath,
        int exitCode);

    [LoggerMessage(
        EventId = 1212,
        EventName = nameof(RemoveSecretFailed),
        Level = LogLevel.Warning,
        Message = "Failed to remove Telegram secret path {SecretPath}.")]
    public static partial void RemoveSecretFailed(
        ILogger logger,
        Exception exception,
        string secretPath);

    // Notification state
    [LoggerMessage(
        EventId = 1300,
        EventName = nameof(InitializingSessionState),
        Level = LogLevel.Debug,
        Message =
            "Initializing workspace session state for session {SessionId} in "
            + "{WorkspacePath}.")]
    public static partial void InitializingSessionState(
        ILogger logger,
        string sessionId,
        string workspacePath);

    [LoggerMessage(
        EventId = 1301,
        EventName = nameof(StartingTurnState),
        Level = LogLevel.Debug,
        Message = "Starting turn state for session {SessionId} in {WorkspacePath}.")]
    public static partial void StartingTurnState(
        ILogger logger,
        string sessionId,
        string workspacePath);

    [LoggerMessage(
        EventId = 1302,
        EventName = nameof(CreatedTurnState),
        Level = LogLevel.Information,
        Message = "Created turn {TurnId} and placeholder summary for session {SessionId}.")]
    public static partial void CreatedTurnState(
        ILogger logger,
        string turnId,
        string sessionId);

    [LoggerMessage(
        EventId = 1303,
        EventName = nameof(WroteSessionState),
        Level = LogLevel.Debug,
        Message = "Wrote session state for session {SessionId} to {SessionStatePath}.")]
    public static partial void WroteSessionState(
        ILogger logger,
        string sessionId,
        string sessionStatePath);

    [LoggerMessage(
        EventId = 1304,
        EventName = nameof(FailedToReadStateFile),
        Level = LogLevel.Warning,
        Message = "Failed to read {StateFileKind} at {StateFilePath}; treating it as missing.")]
    public static partial void FailedToReadStateFile(
        ILogger logger,
        Exception exception,
        string stateFileKind,
        string stateFilePath);

    [LoggerMessage(
        EventId = 1305,
        EventName = nameof(RecordedPromptObservation),
        Level = LogLevel.Information,
        Message =
            "Recorded prompt observation {PromptObservationId} for session {SessionId}; "
            + "classification={Classification}; reason={Reason}")]
    public static partial void RecordedPromptObservation(
        ILogger logger,
        string promptObservationId,
        string sessionId,
        string classification,
        string reason);

    // Telegram requests
    [LoggerMessage(
        EventId = 1400,
        EventName = nameof(SendingTelegramAttempt),
        Level = LogLevel.Debug,
        Message =
            "Sending Telegram message attempt {Attempt} using credentials from "
            + "{CredentialSource}; payload length is {MessageLength}.")]
    public static partial void SendingTelegramAttempt(
        ILogger logger,
        int attempt,
        string credentialSource,
        int messageLength);

    [LoggerMessage(
        EventId = 1401,
        EventName = nameof(SentTelegramAttempt),
        Level = LogLevel.Information,
        Message = "Sent Telegram message successfully on attempt {Attempt}.")]
    public static partial void SentTelegramAttempt(ILogger logger, int attempt);

    [LoggerMessage(
        EventId = 1402,
        EventName = nameof(RetryingTelegramSend),
        Level = LogLevel.Warning,
        Message =
            "Retrying Telegram send after attempt {Attempt}. status={StatusCode}, "
            + "errorCode={ErrorCode}, delayMs={DelayMilliseconds}")]
    public static partial void RetryingTelegramSend(
        ILogger logger,
        int attempt,
        int statusCode,
        int? errorCode,
        double delayMilliseconds);

    [LoggerMessage(
        EventId = 1403,
        EventName = nameof(TelegramDeliveryFailed),
        Level = LogLevel.Error,
        Message =
            "Telegram delivery failed on attempt {Attempt}. status={StatusCode}, "
            + "errorCode={ErrorCode}, description={Description}")]
    public static partial void TelegramDeliveryFailed(
        ILogger logger,
        int attempt,
        int statusCode,
        int? errorCode,
        string description);

    // VS Code hooks
    [LoggerMessage(
        EventId = 1500,
        EventName = nameof(HandlingSessionStart),
        Level = LogLevel.Information,
        Message = "Handling SessionStart hook for session {SessionId} in {WorkspacePath}.")]
    public static partial void HandlingSessionStart(
        ILogger logger,
        string sessionId,
        string workspacePath);

    [LoggerMessage(
        EventId = 1501,
        EventName = nameof(WroteSessionStartContext),
        Level = LogLevel.Information,
        Message = "Wrote SessionStart additional context for session {SessionId}.")]
    public static partial void WroteSessionStartContext(ILogger logger, string sessionId);

    [LoggerMessage(
        EventId = 1502,
        EventName = nameof(SessionStartFailed),
        Level = LogLevel.Error,
        Message = "SessionStart hook failed.")]
    public static partial void SessionStartFailed(ILogger logger, Exception exception);

    [LoggerMessage(
        EventId = 1503,
        EventName = nameof(HandlingUserPromptSubmit),
        Level = LogLevel.Information,
        Message =
            "Handling UserPromptSubmit hook for session {SessionId} in "
            + "{WorkspacePath}; promptLength={PromptLength}.")]
    public static partial void HandlingUserPromptSubmit(
        ILogger logger,
        string sessionId,
        string workspacePath,
        int promptLength);

    [LoggerMessage(
        EventId = 1504,
        EventName = nameof(UserPromptSubmitFailed),
        Level = LogLevel.Error,
        Message = "UserPromptSubmit hook failed.")]
    public static partial void UserPromptSubmitFailed(ILogger logger, Exception exception);

    [LoggerMessage(
        EventId = 1505,
        EventName = nameof(HandlingStopHook),
        Level = LogLevel.Information,
        Message = "Handling Stop hook for session {SessionId} in {WorkspacePath}.")]
    public static partial void HandlingStopHook(
        ILogger logger,
        string sessionId,
        string workspacePath);

    [LoggerMessage(
        EventId = 1506,
        EventName = nameof(SkippingDuplicateStop),
        Level = LogLevel.Information,
        Message =
            "Skipping duplicate Stop hook delivery for session {SessionId} and "
            + "turn {TurnId}.")]
    public static partial void SkippingDuplicateStop(
        ILogger logger,
        string sessionId,
        string turnId);

    [LoggerMessage(
        EventId = 1507,
        EventName = nameof(SendingStopNotification),
        Level = LogLevel.Information,
        Message =
            "Sending {MessageCount} Telegram message(s) for session {SessionId} "
            + "and turn {TurnId}.")]
    public static partial void SendingStopNotification(
        ILogger logger,
        int messageCount,
        string sessionId,
        string turnId);

    [LoggerMessage(
        EventId = 1508,
        EventName = nameof(RecordedStopNotification),
        Level = LogLevel.Information,
        Message = "Recorded Stop hook delivery state for session {SessionId} and turn {TurnId}.")]
    public static partial void RecordedStopNotification(
        ILogger logger,
        string sessionId,
        string turnId);

    [LoggerMessage(
        EventId = 1509,
        EventName = nameof(StopHookFailed),
        Level = LogLevel.Error,
        Message = "Stop hook failed.")]
    public static partial void StopHookFailed(ILogger logger, Exception exception);

    [LoggerMessage(
        EventId = 1510,
        EventName = nameof(IgnoringInvalidHookInput),
        Level = LogLevel.Warning,
        Message = "Ignoring invalid {HookEventName} hook input: {Reason}")]
    public static partial void IgnoringInvalidHookInput(
        ILogger logger,
        string hookEventName,
        string reason);

    [LoggerMessage(
        EventId = 1511,
        EventName = nameof(IgnoringToolCallHookSession),
        Level = LogLevel.Information,
        Message =
            "Ignoring {HookEventName} hook for tool-call subagent session {SessionId}.")]
    public static partial void IgnoringToolCallHookSession(
        ILogger logger,
        string hookEventName,
        string sessionId);

    [LoggerMessage(
        EventId = 1512,
        EventName = nameof(HandlingAskUserTool),
        Level = LogLevel.Information,
        Message =
            "Handling ask_user tool {ToolUseId} for session {SessionId} in {WorkspacePath}.")]
    public static partial void HandlingAskUserTool(
        ILogger logger,
        string sessionId,
        string toolUseId,
        string workspacePath);

    [LoggerMessage(
        EventId = 1513,
        EventName = nameof(SkippingDuplicateAttentionRequest),
        Level = LogLevel.Information,
        Message =
            "Skipping duplicate attention request {ToolUseId} for session {SessionId}.")]
    public static partial void SkippingDuplicateAttentionRequest(
        ILogger logger,
        string sessionId,
        string toolUseId);

    [LoggerMessage(
        EventId = 1514,
        EventName = nameof(SendingAttentionNotification),
        Level = LogLevel.Information,
        Message =
            "Sending {MessageCount} Telegram attention message(s) for session {SessionId} "
            + "and tool call {ToolUseId}.")]
    public static partial void SendingAttentionNotification(
        ILogger logger,
        int messageCount,
        string sessionId,
        string toolUseId);

    [LoggerMessage(
        EventId = 1515,
        EventName = nameof(PreToolUseHookFailed),
        Level = LogLevel.Error,
        Message = "PreToolUse hook failed.")]
    public static partial void PreToolUseHookFailed(ILogger logger, Exception exception);

    // User commands
    [LoggerMessage(
        EventId = 1600,
        EventName = nameof(StartingUserInstall),
        Level = LogLevel.Information,
        Message = "Starting user install command.")]
    public static partial void StartingUserInstall(ILogger logger);

    [LoggerMessage(
        EventId = 1601,
        EventName = nameof(CompletedUserInstall),
        Level = LogLevel.Information,
        Message = "Completed user install command under {InstallRoot}; success={Succeeded}.")]
    public static partial void CompletedUserInstall(
        ILogger logger,
        string installRoot,
        bool succeeded);

    [LoggerMessage(
        EventId = 1602,
        EventName = nameof(UserInstallFailed),
        Level = LogLevel.Error,
        Message = "User install command failed.")]
    public static partial void UserInstallFailed(ILogger logger, Exception exception);

    [LoggerMessage(
        EventId = 1603,
        EventName = nameof(StartingUserUninstall),
        Level = LogLevel.Information,
        Message = "Starting user uninstall command.")]
    public static partial void StartingUserUninstall(ILogger logger);

    [LoggerMessage(
        EventId = 1604,
        EventName = nameof(UserUninstallFailed),
        Level = LogLevel.Error,
        Message = "User uninstall command failed.")]
    public static partial void UserUninstallFailed(ILogger logger, Exception exception);

    [LoggerMessage(
        EventId = 1605,
        EventName = nameof(StartingUserHealth),
        Level = LogLevel.Information,
        Message = "Starting user health command.")]
    public static partial void StartingUserHealth(ILogger logger);

    [LoggerMessage(
        EventId = 1606,
        EventName = nameof(UserHealthFailed),
        Level = LogLevel.Error,
        Message = "User health command failed.")]
    public static partial void UserHealthFailed(ILogger logger, Exception exception);

    [LoggerMessage(
        EventId = 1607,
        EventName = nameof(StartingUserDiagnose),
        Level = LogLevel.Information,
        Message = "Starting user diagnose command.")]
    public static partial void StartingUserDiagnose(ILogger logger);

    [LoggerMessage(
        EventId = 1608,
        EventName = nameof(UserDiagnoseFailed),
        Level = LogLevel.Error,
        Message = "User diagnose command failed.")]
    public static partial void UserDiagnoseFailed(ILogger logger, Exception exception);

    [LoggerMessage(
        EventId = 1609,
        EventName = nameof(StartingTestNotification),
        Level = LogLevel.Information,
        Message = "Starting test-notification command.")]
    public static partial void StartingTestNotification(ILogger logger);

    [LoggerMessage(
        EventId = 1610,
        EventName = nameof(TestNotificationFailed),
        Level = LogLevel.Error,
        Message = "Test-notification command failed.")]
    public static partial void TestNotificationFailed(ILogger logger, Exception exception);

    [LoggerMessage(
        EventId = 1611,
        EventName = nameof(CompletedUserUninstall),
        Level = LogLevel.Information,
        Message = "Completed user uninstall command under {InstallRoot}; success={Succeeded}.")]
    public static partial void CompletedUserUninstall(
        ILogger logger,
        string installRoot,
        bool succeeded);

    [LoggerMessage(
        EventId = 1612,
        EventName = nameof(CompletedUserHealth),
        Level = LogLevel.Information,
        Message = "Completed user health command under {InstallRoot}; healthy={IsHealthy}.")]
    public static partial void CompletedUserHealth(
        ILogger logger,
        string installRoot,
        bool isHealthy);

    [LoggerMessage(
        EventId = 1613,
        EventName = nameof(CompletedUserDiagnose),
        Level = LogLevel.Information,
        Message = "Completed user diagnose command under {InstallRoot}.")]
    public static partial void CompletedUserDiagnose(ILogger logger, string installRoot);

    [LoggerMessage(
        EventId = 1614,
        EventName = nameof(CompletedTestNotification),
        Level = LogLevel.Information,
        Message = "Completed test-notification command successfully.")]
    public static partial void CompletedTestNotification(ILogger logger);

    [LoggerMessage(
        EventId = 1615,
        EventName = nameof(StartingUserSecret),
        Level = LogLevel.Information,
        Message = "Starting user secret command.")]
    public static partial void StartingUserSecret(ILogger logger);

    [LoggerMessage(
        EventId = 1616,
        EventName = nameof(UserSecretFailed),
        Level = LogLevel.Error,
        Message = "User secret command failed.")]
    public static partial void UserSecretFailed(ILogger logger, Exception exception);

    [LoggerMessage(
        EventId = 1617,
        EventName = nameof(CompletedUserSecret),
        Level = LogLevel.Information,
        Message = "Completed user secret command under {InstallRoot}; updated={Updated}.")]
    public static partial void CompletedUserSecret(
        ILogger logger,
        string installRoot,
        bool updated);

    // Copilot CLI notifications
    [LoggerMessage(
        EventId = 1700,
        Level = LogLevel.Information,
        Message =
            "Sending {MessageCount} Telegram message(s) for Copilot CLI event "
            + "{EventType} ({EventId}).")]
    public static partial void SendingCopilotCliNotification(
        ILogger logger,
        int messageCount,
        string eventType,
        string eventId);

    [LoggerMessage(
        EventId = 1701,
        Level = LogLevel.Warning,
        Message =
            "A Copilot CLI notification was partially delivered and will not be retried.")]
    public static partial void PartialCopilotCliNotification(
        ILogger logger,
        Exception exception);

    [LoggerMessage(
        EventId = 1702,
        Level = LogLevel.Error,
        Message = "Discarding an invalid Copilot CLI event file.")]
    public static partial void InvalidCopilotCliEventFile(
        ILogger logger,
        Exception exception);

    [LoggerMessage(
        EventId = 1703,
        Level = LogLevel.Error,
        Message = "Copilot CLI notification delivery failed.")]
    public static partial void CopilotCliNotificationFailed(
        ILogger logger,
        Exception exception);
}
