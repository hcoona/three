using System.Globalization;
using Hcoona.CodingAgentNotifier.Logging;
using Hcoona.CodingAgentNotifier.Notifications;
using Microsoft.Extensions.Logging;

namespace Hcoona.CodingAgentNotifier.Commands;

internal sealed class UserCommandService(
    TelegramBotClient telegramBotClient,
    TelegramCredentialProvider telegramCredentialProvider,
    SessionLogFileContext sessionLogFileContext,
    TimeProvider timeProvider,
    ILogger<UserCommandService> logger)
{
    private const string CopilotHarnessHint =
        "VS Code Copilot uses the same extension as Copilot CLI on the Agent Host. "
        + "Check the host's Copilot home, chat.canvases.enabled and extension approval "
        + "in a new chat. Runtime activation is not checked here.";

    private const string PartialUninstallHint =
        "The shared Copilot extension may already be gone. Check all settings targets "
        + "and rerun user uninstall with the same paths.";

    public async Task<int> InstallAsync(
        InstallCommandOptions options,
        CancellationToken cancellationToken)
    {
        try
        {
            UserInstallationPaths userPaths = AppPaths.ResolveUserPaths(options);
            string sourceBinaryPath = ResolveInstallableBinaryPath(options.BinaryPath);
            ValidateUserArtifactPaths(userPaths, sourceBinaryPath);
            string copilotCliExtensionFilePath = AppPaths.GetCopilotCliExtensionFilePath(
                userPaths.CopilotCliHookFilePath);
            ConfigurationApplyResult? extensionPreflightResult =
                CopilotCliExtensionManager.PreflightInstall(copilotCliExtensionFilePath);
            if (extensionPreflightResult is not null)
            {
                await Console.Out.WriteLineAsync(
                    extensionPreflightResult.Message.AsMemory(),
                    CancellationToken.None);
                return 1;
            }

            string currentTimestamp = GetCurrentUtcTimestamp();
            string sessionStartCommand = UserHookConfigurationManager.CreateCopilotCliHookCommand(
                userPaths.InstalledBinaryPath,
                "session-start");
            string userPromptSubmitCommand =
                UserHookConfigurationManager.CreateCopilotCliHookCommand(
                    userPaths.InstalledBinaryPath,
                    "user-prompt-submit");
            string preToolUseCommand = UserHookConfigurationManager.CreateCopilotCliHookCommand(
                userPaths.InstalledBinaryPath,
                "pre-tool-use");
            string stopCommand = UserHookConfigurationManager.CreateCopilotCliHookCommand(
                userPaths.InstalledBinaryPath,
                "stop");
            using IDisposable logScope = sessionLogFileContext.UseLogFile(
                userPaths.UserLogFilePath);
            AppLog.StartingUserInstall(logger);
            bool hadInstalledBinary = File.Exists(userPaths.InstalledBinaryPath);
            if (!VsCodeSettingsManager.TryGetSupportedHookFileLocation(
                    userPaths.ManagedHookFilePath,
                    out _,
                    out string? hookPathErrorMessage))
            {
                await Console.Error.WriteLineAsync(
                    (hookPathErrorMessage
                    ?? "The managed hook file path could not be converted into a supported "
                    + "VS Code hook location entry.").AsMemory(), CancellationToken.None);
                AppLog.CompletedUserInstall(logger, userPaths.InstallRoot, succeeded: false);
                return 1;
            }

            List<VsCodeSettingsTarget> registrationTargets =
                [.. userPaths.VsCodeSettingsTargets.Where(static target => target.IsApplicable)];
            await WriteSkippedVsCodeSettingsTargetMessagesAsync(userPaths.VsCodeSettingsTargets);

            if (registrationTargets.Count == 0)
            {
                await Console.Out.WriteLineAsync(
                    ("Skipped user installation because no applicable VS Code "
                    + "settings targets were detected on this host.").AsMemory(),
                    CancellationToken.None);
                AppLog.CompletedUserInstall(logger, userPaths.InstallRoot, succeeded: false);
                return 1;
            }

            List<(VsCodeSettingsTarget Target, ConfigurationPlanResult Plan)> registrationPlans =
                PlanVsCodeSettingsChanges(
                    registrationTargets,
                    currentTimestamp,
                    userPaths.ManagedHookFilePath,
                    VsCodeSettingsManager.PlanRegisterHookFile);
            await WriteVsCodeSettingsPlanMessagesAsync(registrationPlans);

            if (!registrationPlans.All(static item => item.Plan.Applied))
            {
                await Console.Out.WriteLineAsync(
                    ("Skipped user installation because one or more VS Code settings "
                    + "registrations could not be prepared.").AsMemory(), CancellationToken.None);
                AppLog.CompletedUserInstall(logger, userPaths.InstallRoot, succeeded: false);
                return 1;
            }

            IReadOnlyList<string> secretMessages =
                await telegramCredentialProvider.StoreForInstallAsync(
                    options.TelegramBotToken,
                    options.TelegramChatId,
                    options.SkipSecretPrompt,
                    cancellationToken);

            CopyBinary(sourceBinaryPath, userPaths.InstalledBinaryPath);

            ConfigurationApplyResult hookFileResult;
            ConfigurationApplyResult extensionResult;
            ConfigurationApplyResult legacyCopilotCliHookCleanupResult;
            try
            {
                hookFileResult = UserHookConfigurationManager.InstallManagedHookFile(
                    userPaths.ManagedHookFilePath,
                    sessionStartCommand,
                    userPromptSubmitCommand,
                    preToolUseCommand,
                    stopCommand,
                    currentTimestamp);
                extensionResult = CopilotCliExtensionManager.Install(
                    copilotCliExtensionFilePath,
                    userPaths.InstalledBinaryPath);
                legacyCopilotCliHookCleanupResult =
                    UserHookConfigurationManager.UninstallManagedCopilotCliHookFile(
                        userPaths.CopilotCliHookFilePath);
            }
            catch
            {
                await CleanupFailedInstallArtifactsAsync(
                    userPaths,
                    preserveManagedArtifacts: hadInstalledBinary);
                throw;
            }

            await Console.Out.WriteLineAsync(
                $"Installed binary: {userPaths.InstalledBinaryPath}".AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                hookFileResult.Message.AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                extensionResult.Message.AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                legacyCopilotCliHookCleanupResult.Message.AsMemory(),
                CancellationToken.None);

            foreach (string secretMessage in secretMessages)
            {
                await Console.Out.WriteLineAsync(secretMessage.AsMemory(), CancellationToken.None);
            }

            await Console.Out.WriteLineAsync(
                $"Telegram credentials are ready in gopass under '{AppConstants.SecretPrefix}'."
                    .AsMemory(),
                CancellationToken.None);

            if (hookFileResult.CandidatePath is not null)
            {
                await Console.Error.WriteLineAsync(
                    $"Managed hook file candidate: {hookFileResult.CandidatePath}".AsMemory(),
                    CancellationToken.None);
            }

            if (!hookFileResult.Applied
                || !extensionResult.Applied
                || !legacyCopilotCliHookCleanupResult.Applied)
            {
                await Console.Out.WriteLineAsync(
                    ("Skipped VS Code settings registration because the managed hook, "
                    + "Copilot CLI extension, or legacy hook cleanup was not updated.").AsMemory(),
                    CancellationToken.None);
                await CleanupFailedInstallArtifactsAsync(
                    userPaths,
                    preserveManagedArtifacts: hadInstalledBinary);
                AppLog.CompletedUserInstall(logger, userPaths.InstallRoot, succeeded: false);
                return 1;
            }

            (
                bool registrationsApplied,
                List<(VsCodeSettingsTarget Target, ConfigurationApplyResult Result)>
                    registrationResults,
                List<ConfigurationApplyResult> rollbackResults
            ) = ApplyVsCodeSettingsPlansAtomically(registrationPlans, currentTimestamp);
            await WriteVsCodeSettingsApplyMessagesAsync(registrationResults);
            await WriteConfigurationResultsAsync(rollbackResults);
            bool hasRollbackFailures = rollbackResults.Any(static result => !result.Applied);
            await WriteRollbackFailureSummaryAsync(hasRollbackFailures);

            if (!registrationsApplied)
            {
                await Console.Out.WriteLineAsync(
                    ("Skipped user installation because one or more VS Code "
                    + "settings registrations were not updated.").AsMemory(),
                    CancellationToken.None);
                await CleanupFailedInstallArtifactsAsync(
                    userPaths,
                    preserveManagedArtifacts: hadInstalledBinary || hasRollbackFailures);
                AppLog.CompletedUserInstall(logger, userPaths.InstallRoot, succeeded: false);
                return 1;
            }

            await Console.Out.WriteLineAsync(CopilotHarnessHint.AsMemory(), CancellationToken.None);
            AppLog.CompletedUserInstall(
                logger,
                userPaths.InstallRoot,
                succeeded: true);
            return 0;
        }
        catch (Exception ex)
        {
            AppLog.UserInstallFailed(logger, ex);
            await Console.Error.WriteLineAsync(
                $"Install failed: {ex.Message}".AsMemory(),
                CancellationToken.None);
            return 1;
        }
    }

    public async Task<int> UninstallAsync(
        UninstallCommandOptions options,
        CancellationToken cancellationToken)
    {
        try
        {
            UserInstallationPaths userPaths = AppPaths.ResolveUserPaths(options);
            ValidateUserArtifactPaths(
                userPaths,
                includeVsCodeSettingsTarget: ShouldIncludeVsCodeSettingsTargetForUninstall);

            using IDisposable logScope = sessionLogFileContext.UseLogFile(
                userPaths.UserLogFilePath);
            AppLog.StartingUserUninstall(logger);

            string currentTimestamp = GetCurrentUtcTimestamp();
            ConfigurationApplyResult copilotCliHookFileResult =
                UserHookConfigurationManager.UninstallManagedCopilotCliHookFile(
                    userPaths.CopilotCliHookFilePath);
            await Console.Out.WriteLineAsync(
                copilotCliHookFileResult.Message.AsMemory(),
                CancellationToken.None);
            if (!copilotCliHookFileResult.Applied)
            {
                await Console.Out.WriteLineAsync(
                    ("Skipped uninstall cleanup because the Copilot CLI hook file "
                    + "could not be updated. Remove its managed entries manually, "
                    + "then run uninstall again.").AsMemory(), CancellationToken.None);
                AppLog.CompletedUserUninstall(logger, userPaths.InstallRoot, succeeded: false);
                return 1;
            }
            string copilotCliExtensionFilePath = AppPaths.GetCopilotCliExtensionFilePath(
                userPaths.CopilotCliHookFilePath);
            ConfigurationApplyResult extensionResult =
                CopilotCliExtensionManager.Uninstall(copilotCliExtensionFilePath);
            await Console.Out.WriteLineAsync(
                extensionResult.Message.AsMemory(),
                CancellationToken.None);
            if (!extensionResult.Applied)
            {
                AppLog.CompletedUserUninstall(logger, userPaths.InstallRoot, succeeded: false);
                return 1;
            }

            List<VsCodeSettingsTarget> registrationTargets = GetUninstallRegistrationTargets(
                userPaths.VsCodeSettingsTargets);
            List<(VsCodeSettingsTarget Target, ConfigurationPlanResult Plan)> registrationPlans =
                PlanVsCodeSettingsChanges(
                    registrationTargets,
                    currentTimestamp,
                    userPaths.ManagedHookFilePath,
                    VsCodeSettingsManager.PlanUnregisterHookFile);
            await WriteVsCodeSettingsPlanMessagesAsync(registrationPlans);

            if (!registrationPlans.All(static item => item.Plan.Applied))
            {
                await Console.Out.WriteLineAsync(
                    ("Could not plan Local registration removal. " + PartialUninstallHint)
                        .AsMemory(),
                    CancellationToken.None);
                AppLog.CompletedUserUninstall(logger, userPaths.InstallRoot, succeeded: false);
                return 1;
            }

            (
                bool registrationsApplied,
                List<(VsCodeSettingsTarget Target, ConfigurationApplyResult Result)>
                    registrationResults,
                List<ConfigurationApplyResult> rollbackResults
            ) = ApplyVsCodeSettingsPlansAtomically(registrationPlans, currentTimestamp);

            await WriteVsCodeSettingsApplyMessagesAsync(registrationResults);
            await WriteConfigurationResultsAsync(rollbackResults);
            await WriteRollbackFailureSummaryAsync(
                rollbackResults.Any(static result => !result.Applied));

            if (!registrationsApplied)
            {
                await Console.Out.WriteLineAsync(
                    ("Local registration removal failed. " + PartialUninstallHint).AsMemory(),
                    CancellationToken.None);
                AppLog.CompletedUserUninstall(logger, userPaths.InstallRoot, succeeded: false);
                return 1;
            }

            ConfigurationApplyResult hookFileResult =
                UserHookConfigurationManager.UninstallManagedHookFile(
                    userPaths.ManagedHookFilePath);

            await Console.Out.WriteLineAsync(
                hookFileResult.Message.AsMemory(),
                CancellationToken.None);
            if (!hookFileResult.Applied)
            {
                await Console.Out.WriteLineAsync(
                    ("Skipped uninstall cleanup because the VS Code managed hook file "
                    + "could not be updated. Remove its managed entries manually, "
                    + "then run uninstall again.").AsMemory(), CancellationToken.None);
                AppLog.CompletedUserUninstall(logger, userPaths.InstallRoot, succeeded: false);
                return 1;
            }

            DeleteManagedBinary(userPaths.InstalledBinaryPath);
            DeleteCopilotCliEventSpool(userPaths.InstalledBinaryPath);

            bool secretsRemoved = !options.RemoveSecrets
                || await telegramCredentialProvider.RemoveStoredSecretsAsync(cancellationToken);

            await Console.Out.WriteLineAsync(
                $"Removed installed binary if it existed: {userPaths.InstalledBinaryPath}"
                    .AsMemory(),
                CancellationToken.None);

            if (options.RemoveSecrets)
            {
                await Console.Out.WriteLineAsync(
                    (secretsRemoved
                        ? "Removed stored Telegram secrets from gopass when present."
                        : "Could not remove stored Telegram secrets from gopass.").AsMemory(),
                        CancellationToken.None);
            }

            bool succeeded = registrationsApplied
                && hookFileResult.Applied
                && copilotCliHookFileResult.Applied
                && extensionResult.Applied
                && secretsRemoved;
            AppLog.CompletedUserUninstall(logger, userPaths.InstallRoot, succeeded);
            return succeeded ? 0 : 1;
        }
        catch (Exception ex)
        {
            AppLog.UserUninstallFailed(logger, ex);
            await Console.Error.WriteLineAsync(
                $"Uninstall failed: {ex.Message}".AsMemory(),
                CancellationToken.None);
            return 1;
        }
    }

    public async Task<int> HealthAsync(
        UserPathOverrides options,
        CancellationToken cancellationToken)
    {
        try
        {
            UserInstallationPaths userPaths = AppPaths.ResolveUserPaths(options);
            ValidateUserArtifactPaths(
                userPaths,
                includeVsCodeSettingsTarget: ShouldIncludeVsCodeSettingsTargetForUninstall);
            using IDisposable logScope = sessionLogFileContext.UseLogFile(
                userPaths.UserLogFilePath);
            AppLog.StartingUserHealth(logger);
            bool secretStoreAvailable =
                await telegramCredentialProvider.IsSecretStoreAvailableAsync(cancellationToken);
            bool credentialsAvailable = await TryResolveCredentialsAsync(cancellationToken);
            bool binaryInstalled = File.Exists(userPaths.InstalledBinaryPath);
            bool managedHookFileInstalled =
                UserHookConfigurationManager.IsManagedHookFileInstalled(
                    userPaths.ManagedHookFilePath);
            bool copilotCliHookFileInstalled =
                UserHookConfigurationManager.IsManagedCopilotCliHookFileInstalled(
                    userPaths.CopilotCliHookFilePath,
                    userPaths.InstalledBinaryPath);
            string copilotCliExtensionFilePath = AppPaths.GetCopilotCliExtensionFilePath(
                userPaths.CopilotCliHookFilePath);
            bool copilotCliExtensionInstalled = CopilotCliExtensionManager.IsInstalled(
                copilotCliExtensionFilePath,
                userPaths.InstalledBinaryPath);
            List<VsCodeSettingsStatus> hookRegistrationStatuses = GetVsCodeSettingsStatuses(
                userPaths.VsCodeSettingsTargets,
                userPaths.ManagedHookFilePath);

            await Console.Out.WriteLineAsync(
                FormatCheck("Installed binary", binaryInstalled, userPaths.InstalledBinaryPath)
                    .AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                (FormatCheck(
                    "Managed hook file",
                    managedHookFileInstalled,
                    userPaths.ManagedHookFilePath)).AsMemory(), CancellationToken.None);
            await Console.Out.WriteLineAsync(
                (FormatCheck(
                    "Legacy Copilot CLI hooks absent",
                    !copilotCliHookFileInstalled,
                    userPaths.CopilotCliHookFilePath)).AsMemory(), CancellationToken.None);
            await Console.Out.WriteLineAsync(
                (FormatCheck(
                    "Copilot CLI extension",
                    copilotCliExtensionInstalled,
                    copilotCliExtensionFilePath)).AsMemory(), CancellationToken.None);
            await Console.Out.WriteLineAsync(CopilotHarnessHint.AsMemory(), CancellationToken.None);
            foreach (VsCodeSettingsStatus status in hookRegistrationStatuses)
            {
                await Console.Out.WriteLineAsync(
                    FormatVsCodeSettingsCheck(status).AsMemory(),
                    CancellationToken.None);
            }
            await Console.Out.WriteLineAsync(
                FormatCheck("gopass available", secretStoreAvailable, "PATH lookup").AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                (FormatCheck(
                    "Telegram credentials",
                    credentialsAvailable,
                    secretStoreAvailable ? "environment or gopass" : "environment only"))
                        .AsMemory(),
                    CancellationToken.None);

            bool isHealthy = binaryInstalled
                && managedHookFileInstalled
                && !copilotCliHookFileInstalled
                && copilotCliExtensionInstalled
                && hookRegistrationStatuses
                    .Where(static item => item.Target.IsApplicable)
                    .All(static item => item.IsRegistered)
                && credentialsAvailable;
            AppLog.CompletedUserHealth(logger, userPaths.InstallRoot, isHealthy);
            return isHealthy ? 0 : 1;
        }
        catch (Exception ex)
        {
            AppLog.UserHealthFailed(logger, ex);
            await Console.Error.WriteLineAsync(
                $"Health check failed: {ex.Message}".AsMemory(),
                CancellationToken.None);
            return 1;
        }
    }

    public async Task<int> DiagnoseAsync(
        UserPathOverrides options,
        CancellationToken cancellationToken)
    {
        try
        {
            UserInstallationPaths userPaths = AppPaths.ResolveUserPaths(options);
            ValidateUserArtifactPaths(
                userPaths,
                includeVsCodeSettingsTarget: ShouldIncludeVsCodeSettingsTargetForUninstall);
            using IDisposable logScope = sessionLogFileContext.UseLogFile(
                userPaths.UserLogFilePath);
            AppLog.StartingUserDiagnose(logger);
            string currentProcessPath = Environment.ProcessPath ?? "<unavailable>";
            bool currentBinaryLooksAot = LooksLikeNativeAotBinary(currentProcessPath);
            bool installedBinaryLooksAot = File.Exists(userPaths.InstalledBinaryPath)
                && LooksLikeNativeAotBinary(userPaths.InstalledBinaryPath);

            bool secretStoreAvailable =
                await telegramCredentialProvider.IsSecretStoreAvailableAsync(cancellationToken);
            bool credentialsAvailable = await TryResolveCredentialsAsync(cancellationToken);
            bool managedHookFileInstalled =
                UserHookConfigurationManager.IsManagedHookFileInstalled(
                    userPaths.ManagedHookFilePath);
            bool copilotCliHookFileInstalled =
                UserHookConfigurationManager.IsManagedCopilotCliHookFileInstalled(
                    userPaths.CopilotCliHookFilePath,
                    userPaths.InstalledBinaryPath);
            string copilotCliExtensionFilePath = AppPaths.GetCopilotCliExtensionFilePath(
                userPaths.CopilotCliHookFilePath);
            bool copilotCliExtensionInstalled = CopilotCliExtensionManager.IsInstalled(
                copilotCliExtensionFilePath,
                userPaths.InstalledBinaryPath);
            List<VsCodeSettingsStatus> hookRegistrationStatuses = GetVsCodeSettingsStatuses(
                userPaths.VsCodeSettingsTargets,
                userPaths.ManagedHookFilePath);
            string executionEnvironment = AppPaths.GetExecutionEnvironmentDisplay();
            string workspaceLogPathPattern = AppPaths.GetSessionLogPathPattern(
                Environment.CurrentDirectory);
            string workspaceFallbackLogPath = AppPaths.GetWorkspaceLogPath(
                Environment.CurrentDirectory);

            await Console.Out.WriteLineAsync(
                $"Current executable : {currentProcessPath}".AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                $"Current executable looks Native AOT : {currentBinaryLooksAot}".AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                $"Install root : {userPaths.InstallRoot}".AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                $"Installed binary : {userPaths.InstalledBinaryPath}".AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                $"Installed binary looks Native AOT : {installedBinaryLooksAot}".AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                $"Managed hook file path : {userPaths.ManagedHookFilePath}".AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                $"Copilot CLI hook file path : {userPaths.CopilotCliHookFilePath}".AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                $"Copilot CLI extension path : {copilotCliExtensionFilePath}".AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(CopilotHarnessHint.AsMemory(), CancellationToken.None);
            await Console.Out.WriteLineAsync(
                "VS Code Local settings targets :".AsMemory(),
                CancellationToken.None);
            foreach (VsCodeSettingsStatus status in hookRegistrationStatuses)
            {
                await Console.Out.WriteLineAsync(
                    FormatVsCodeSettingsDiagnoseLine(status).AsMemory(),
                    CancellationToken.None);
            }
            await Console.Out.WriteLineAsync(
                ($"Managed hook file installed : "
                + $"{managedHookFileInstalled}").AsMemory(), CancellationToken.None);
            await Console.Out.WriteLineAsync(
                $"Legacy Copilot CLI hooks absent : {!copilotCliHookFileInstalled}".AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                $"Copilot CLI extension installed : {copilotCliExtensionInstalled}".AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                $"gopass available : {secretStoreAvailable}".AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                $"Telegram credentials resolvable : {credentialsAvailable}".AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                $"Execution environment : {executionEnvironment}".AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                $"User command log file : {userPaths.UserLogFilePath}".AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                $"Workspace session log pattern : {workspaceLogPathPattern}".AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                $"Workspace fallback hook log : {workspaceFallbackLogPath}".AsMemory(),
                CancellationToken.None);

            AppLog.CompletedUserDiagnose(logger, userPaths.InstallRoot);
            return 0;
        }
        catch (Exception ex)
        {
            AppLog.UserDiagnoseFailed(logger, ex);
            await Console.Error.WriteLineAsync(
                $"Diagnose failed: {ex.Message}".AsMemory(),
                CancellationToken.None);
            return 1;
        }
    }

    public async Task<int> SecretAsync(
        SecretCommandOptions options,
        CancellationToken cancellationToken)
    {
        try
        {
            UserInstallationPaths userPaths = AppPaths.ResolveUserPaths(options);
            using IDisposable logScope = sessionLogFileContext.UseLogFile(
                userPaths.UserLogFilePath);
            AppLog.StartingUserSecret(logger);

            bool isUpdate = options.Prompt
                || !string.IsNullOrWhiteSpace(options.TelegramBotToken)
                || !string.IsNullOrWhiteSpace(options.TelegramChatId);

            if (isUpdate)
            {
                IReadOnlyList<string> messages = await telegramCredentialProvider
                    .SetStoredSecretsAsync(
                        options.TelegramBotToken,
                        options.TelegramChatId,
                        options.Prompt,
                        cancellationToken);

                foreach (string message in messages)
                {
                    await Console.Out.WriteLineAsync(message.AsMemory(), CancellationToken.None);
                }
            }
            else
            {
                StoredTelegramSecrets storedSecrets = await telegramCredentialProvider
                    .ReadStoredSecretsAsync(cancellationToken);
                await Console.Out.WriteLineAsync(
                    $"Stored Telegram bot token: {FormatSecretValue(storedSecrets.BotToken)}"
                        .AsMemory(),
                    CancellationToken.None);
                await Console.Out.WriteLineAsync(
                    $"Stored Telegram chat id: {FormatSecretValue(storedSecrets.ChatId)}"
                        .AsMemory(),
                    CancellationToken.None);
            }

            AppLog.CompletedUserSecret(logger, userPaths.InstallRoot, isUpdate);
            return 0;
        }
        catch (Exception ex)
        {
            AppLog.UserSecretFailed(logger, ex);
            await Console.Error.WriteLineAsync(
                $"Secret command failed: {ex.Message}".AsMemory(),
                CancellationToken.None);
            return 1;
        }
    }

    public async Task<int> TestNotificationAsync(
        TestNotificationCommandOptions options,
        CancellationToken cancellationToken)
    {
        try
        {
            UserInstallationPaths userPaths = AppPaths.ResolveUserPaths(options);
            using IDisposable logScope = sessionLogFileContext.UseLogFile(
                userPaths.UserLogFilePath);
            AppLog.StartingTestNotification(logger);
            TelegramCredentials credentials =
                await telegramCredentialProvider.ResolveAsync(cancellationToken);
            string now = GetCurrentUtcTimestamp();
            NotificationContext context = new()
            {
                SessionId = "test-session",
                TurnId = $"test-turn-{Guid.NewGuid():n}",
                StopTimestamp = now,
                SentAt = now,
                WorkspacePath = Environment.CurrentDirectory,
                HostName = Environment.MachineName,
                ExecutionEnvironment = AppPaths.GetExecutionEnvironmentDisplay(),
                RepositoryName = null,
                BranchName = null,
                CommitId = null,
                TranscriptPath = null,
            };

            NotificationSummary summaryRecord = new()
            {
                SessionId = context.SessionId,
                NotificationTurnId = context.TurnId,
                NotificationNonce = "test",
                UpdatedAt = now,
                Summary = string.IsNullOrWhiteSpace(options.Message)
                    ? "这是一条来自 Coding Agent Notifier 的测试通知。"
                    : options.Message.Trim(),
            };

            IReadOnlyList<string> messages = NotificationComposer.Compose(context, summaryRecord);
            await telegramBotClient.SendMessagesAsync(credentials, messages, cancellationToken);
            await Console.Out.WriteLineAsync(
                "Sent a test Telegram notification successfully.".AsMemory(),
                CancellationToken.None);
            AppLog.CompletedTestNotification(logger);
            return 0;
        }
        catch (Exception ex)
        {
            AppLog.TestNotificationFailed(logger, ex);
            await Console.Error.WriteLineAsync(
                $"Test notification failed: {ex.Message}".AsMemory(),
                CancellationToken.None);
            return 1;
        }
    }

    private static string ResolveInstallableBinaryPath(FileInfo? binaryPathOption)
    {
        string? binaryPath = binaryPathOption?.FullName ?? Environment.ProcessPath;
        if (string.IsNullOrWhiteSpace(binaryPath) || !File.Exists(binaryPath))
        {
            throw new InvalidOperationException(
                "The installation binary could not be resolved. Pass --binary-path to a "
                + "published native executable.");
        }

        if (string.Equals(
            Path.GetExtension(binaryPath),
            ".dll",
            StringComparison.OrdinalIgnoreCase))
        {
            throw new InvalidOperationException(
                "Install from a published native executable instead of a .dll.");
        }

        if (!LooksLikeNativeAotBinary(binaryPath))
        {
            throw new InvalidOperationException(
                "Install requires a published Native AOT executable. Publish first with "
                + "'dotnet publish -r <RID> -c Release'.");
        }

        return Path.GetFullPath(binaryPath);
    }

    private static void CopyBinary(string sourceBinaryPath, string targetBinaryPath)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(targetBinaryPath)
            ?? throw new InvalidOperationException(
                "The target binary path does not have a parent directory."));

        if (!string.Equals(sourceBinaryPath, targetBinaryPath, StringComparison.Ordinal))
        {
            File.Copy(sourceBinaryPath, targetBinaryPath, overwrite: true);
            CopyUnixFileMode(sourceBinaryPath, targetBinaryPath);
        }

        CopyCompanionFile(sourceBinaryPath, targetBinaryPath, ".pdb");
        CopyCompanionFile(sourceBinaryPath, targetBinaryPath, ".dbg");
    }

    private static void DeleteManagedBinary(string installedBinaryPath)
    {
        TryDeleteFile(installedBinaryPath);
        TryDeleteFile(Path.ChangeExtension(installedBinaryPath, ".pdb"));
        TryDeleteFile(Path.ChangeExtension(installedBinaryPath, ".dbg"));
    }

    private static void DeleteCopilotCliEventSpool(string installedBinaryPath)
    {
        string spoolDirectory = AppPaths.GetCopilotCliEventSpoolDirectory(installedBinaryPath);
        if (!Directory.Exists(spoolDirectory))
        {
            return;
        }

        foreach (string filePath in Directory.EnumerateFiles(
            spoolDirectory,
            "*",
            SearchOption.TopDirectoryOnly))
        {
            if (IsManagedCopilotCliSpoolFileName(Path.GetFileName(filePath)))
            {
                File.Delete(filePath);
            }
        }

        if (!Directory.EnumerateFileSystemEntries(spoolDirectory).Any())
        {
            Directory.Delete(spoolDirectory);
        }
    }

    private static bool IsManagedCopilotCliSpoolFileName(string fileName)
    {
        if (fileName.Length == 41
            && fileName[0] == '.'
            && fileName.EndsWith(".tmp", StringComparison.Ordinal)
            && Guid.TryParseExact(fileName[1..^4], "D", out _))
        {
            return true;
        }

        const int HashLength = 64;
        if (fileName.Length < HashLength
            || !IsHexHash(fileName.AsSpan(0, HashLength)))
        {
            return false;
        }

        ReadOnlySpan<char> suffix = fileName.AsSpan(HashLength);
        return suffix.SequenceEqual(".json")
            || suffix.SequenceEqual(".json.working")
            || suffix.SequenceEqual(".json.cancelled");
    }

    private static bool IsHexHash(ReadOnlySpan<char> value)
    {
        foreach (char character in value)
        {
            if (!char.IsAsciiHexDigit(character))
            {
                return false;
            }
        }

        return true;
    }

    private static void CopyCompanionFile(
        string sourceBinaryPath,
        string targetBinaryPath,
        string extension)
    {
        string sourceCompanionPath = Path.ChangeExtension(sourceBinaryPath, extension);
        if (!File.Exists(sourceCompanionPath))
        {
            return;
        }

        string targetCompanionPath = Path.ChangeExtension(targetBinaryPath, extension);
        File.Copy(sourceCompanionPath, targetCompanionPath, overwrite: true);
    }

    private static void CopyUnixFileMode(string sourceBinaryPath, string targetBinaryPath)
    {
        if (OperatingSystem.IsWindows())
        {
            return;
        }

        try
        {
            UnixFileMode mode = File.GetUnixFileMode(sourceBinaryPath);
            File.SetUnixFileMode(targetBinaryPath, mode);
        }
        catch (PlatformNotSupportedException)
        {
        }
    }

    private static void TryDeleteFile(string path)
    {
        if (File.Exists(path))
        {
            File.Delete(path);
        }
    }

    private static bool LooksLikeNativeAotBinary(string binaryPath)
    {
        if (string.IsNullOrWhiteSpace(binaryPath) || !File.Exists(binaryPath))
        {
            return false;
        }

        string runtimeConfigPath = Path.Combine(
            Path.GetDirectoryName(binaryPath) ?? string.Empty,
            Path.GetFileNameWithoutExtension(binaryPath) + ".runtimeconfig.json");

        return !File.Exists(runtimeConfigPath);
    }

    private static void ValidateUserArtifactPaths(
        UserInstallationPaths userPaths,
        string? sourceBinaryPath = null,
        Func<VsCodeSettingsTarget, bool>? includeVsCodeSettingsTarget = null)
    {
        string? validationError = AppPaths.ValidateUserArtifactPathCollisions(
            userPaths,
            sourceBinaryPath,
            includeVsCodeSettingsTarget);
        if (validationError is not null)
        {
            throw new InvalidOperationException(validationError);
        }
    }

    private static string FormatCheck(string label, bool isSuccess, string details)
        => $"{(isSuccess ? "[OK]" : "[FAIL]")} {label}: {details}";

    private static string FormatInfo(string label, string details)
        => $"[INFO] {label}: {details}";

    private static string FormatSecretValue(string? value)
        => string.IsNullOrWhiteSpace(value) ? "<missing>" : value;

    private static List<(VsCodeSettingsTarget Target, ConfigurationPlanResult Plan)>
        PlanVsCodeSettingsChanges(
            IEnumerable<VsCodeSettingsTarget> targets,
            string timestamp,
            string hookFilePath,
            Func<string, string, string, ConfigurationPlanResult> planner)
        => [
            .. targets.Select(target =>
                (
                    Target: target,
                    Plan: planner(target.SettingsPath, hookFilePath, timestamp)
                ))
        ];

    private static List<ConfigurationApplyResult> RollbackVsCodeSettingsPlans(
        IEnumerable<(VsCodeSettingsTarget Target, ConfigurationPlanResult Plan)> plannedChanges)
        => [
            .. plannedChanges
                .Select(static item => item.Plan.WritePlan)
                .Where(static writePlan => writePlan is not null)
                .Reverse()
                .Select(static writePlan => VsCodeSettingsManager.RollbackWritePlan(writePlan!))
        ];

    private static (
        bool Applied,
        List<(VsCodeSettingsTarget Target, ConfigurationApplyResult Result)> Results,
        List<ConfigurationApplyResult> RollbackResults
    ) ApplyVsCodeSettingsPlansAtomically(
        IEnumerable<(VsCodeSettingsTarget Target, ConfigurationPlanResult Plan)> plannedChanges,
        string timestamp)
    {
        List<(VsCodeSettingsTarget Target, ConfigurationApplyResult Result)> results = [];
        List<(VsCodeSettingsTarget Target, VsCodeSettingsWritePlan WritePlan)> appliedChanges = [];

        foreach ((VsCodeSettingsTarget target, ConfigurationPlanResult plan) in plannedChanges)
        {
            if (plan.WritePlan is null)
            {
                continue;
            }

            ConfigurationApplyResult result = VsCodeSettingsManager.ApplyWritePlan(
                plan.WritePlan,
                timestamp);
            results.Add((target, result));
            if (!result.Applied)
            {
                List<ConfigurationApplyResult> rollbackResults = [];
                foreach (
                    (_, VsCodeSettingsWritePlan writePlan) in
                    appliedChanges.AsEnumerable().Reverse())
                {
                    rollbackResults.Add(VsCodeSettingsManager.RollbackWritePlan(writePlan));
                }

                return (false, results, rollbackResults);
            }

            if (plan.WritePlan.RequiresWrite)
            {
                appliedChanges.Add((target, plan.WritePlan));
            }
        }

        return (true, results, []);
    }

    private static List<VsCodeSettingsStatus> GetVsCodeSettingsStatuses(
        IEnumerable<VsCodeSettingsTarget> targets,
        string hookFilePath)
        => [
            .. targets.Select(target =>
                new VsCodeSettingsStatus(
                    target,
                    VsCodeSettingsManager.IsHookFileRegistered(
                        target.SettingsPath,
                        hookFilePath)))
        ];

    private static List<VsCodeSettingsTarget> GetUninstallRegistrationTargets(
        IEnumerable<VsCodeSettingsTarget> targets)
        => [
            .. targets.Where(
                ShouldIncludeVsCodeSettingsTargetForUninstall)
        ];

    private static bool ShouldIncludeVsCodeSettingsTargetForUninstall(
        VsCodeSettingsTarget target)
        => target.IsApplicable || File.Exists(target.SettingsPath);

    private static string FormatVsCodeSettingsCheck(VsCodeSettingsStatus status)
    {
        string details = $"{status.Target.SettingsPath} ({status.Target.DisplayName})";
        return status.Target.IsApplicable
            ? FormatCheck("VS Code Local hook registration", status.IsRegistered, details)
            : FormatInfo(
                "VS Code Local hook registration",
                $"{details} | not applicable: {status.Target.InapplicableReason}");
    }

    private static string FormatVsCodeSettingsDiagnoseLine(VsCodeSettingsStatus status)
    {
        string applicability = status.Target.IsApplicable
            ? "applicable"
            : $"not applicable ({status.Target.InapplicableReason})";
        return $"  - {status.Target.SettingsPath} | {status.Target.DisplayName} | "
            + $"{applicability} | hook registered = {status.IsRegistered}";
    }

    private static async Task WriteSkippedVsCodeSettingsTargetMessagesAsync(
        IEnumerable<VsCodeSettingsTarget> targets)
    {
        foreach (
            VsCodeSettingsTarget target in
            targets.Where(static target => !target.IsApplicable))
        {
            await Console.Out.WriteLineAsync(
                $"Skipped VS Code hook registration for {target.DisplayName}: "
                + $"{target.InapplicableReason}");
        }
    }

    private static async Task WriteVsCodeSettingsPlanMessagesAsync(
        IEnumerable<(VsCodeSettingsTarget Target, ConfigurationPlanResult Plan)> plannedChanges)
    {
        foreach ((_, ConfigurationPlanResult plan) in plannedChanges)
        {
            await Console.Out.WriteLineAsync(plan.Message);
            if (plan.CandidatePath is not null)
            {
                await Console.Error.WriteLineAsync(
                    $"VS Code settings candidate file: {plan.CandidatePath}");
            }
        }
    }

    private static async Task WriteVsCodeSettingsApplyMessagesAsync(
        IEnumerable<(VsCodeSettingsTarget Target, ConfigurationApplyResult Result)> results)
    {
        await WriteConfigurationResultsAsync(results.Select(static item => item.Result));
    }

    private static async Task WriteConfigurationResultsAsync(
        IEnumerable<ConfigurationApplyResult> results)
    {
        foreach (ConfigurationApplyResult result in results)
        {
            await Console.Out.WriteLineAsync(result.Message);
            if (result.CandidatePath is not null)
            {
                await Console.Error.WriteLineAsync(
                    $"VS Code settings candidate file: {result.CandidatePath}");
            }
        }
    }

    private static async Task WriteRollbackFailureSummaryAsync(bool hasRollbackFailures)
    {
        if (hasRollbackFailures)
        {
            await Console.Out.WriteLineAsync(
                "One or more VS Code settings files could not be rolled back automatically. "
                + "Manual recovery may be required.");
        }
    }

    private static async Task CleanupFailedInstallArtifactsAsync(
        UserInstallationPaths userPaths,
        bool preserveManagedArtifacts)
    {
        if (preserveManagedArtifacts)
        {
            await Console.Out.WriteLineAsync(
                "Kept the managed files, which may already have been updated. "
                + "Fix the reported problem and rerun user install with the same paths.");
            return;
        }

        bool copilotCliHookCleanupApplied = false;
        bool copilotCliExtensionCleanupApplied = false;
        bool vsCodeManagedHookCleanupApplied = false;
        await TryRunCleanupStepAsync(
            "Copilot CLI hook cleanup",
            async () =>
            {
                ConfigurationApplyResult copilotCliHookCleanupResult =
                    UserHookConfigurationManager.UninstallManagedCopilotCliHookFile(
                        userPaths.CopilotCliHookFilePath);
                await Console.Out.WriteLineAsync(copilotCliHookCleanupResult.Message);
                copilotCliHookCleanupApplied = copilotCliHookCleanupResult.Applied;
            });
        await TryRunCleanupStepAsync(
            "Copilot CLI extension cleanup",
            async () =>
            {
                ConfigurationApplyResult extensionCleanupResult =
                    CopilotCliExtensionManager.Uninstall(
                        AppPaths.GetCopilotCliExtensionFilePath(
                            userPaths.CopilotCliHookFilePath));
                await Console.Out.WriteLineAsync(extensionCleanupResult.Message);
                copilotCliExtensionCleanupApplied = extensionCleanupResult.Applied;
            });

        await TryRunCleanupStepAsync(
            "VS Code managed hook cleanup",
            async () =>
            {
                ConfigurationApplyResult hookFileCleanupResult =
                    UserHookConfigurationManager.UninstallManagedHookFile(
                        userPaths.ManagedHookFilePath);
                await Console.Out.WriteLineAsync(hookFileCleanupResult.Message);
                vsCodeManagedHookCleanupApplied = hookFileCleanupResult.Applied;
            });
        if (copilotCliHookCleanupApplied
            && copilotCliExtensionCleanupApplied
            && vsCodeManagedHookCleanupApplied)
        {
            await TryRunCleanupStepAsync(
                "installed binary cleanup",
                async () =>
                {
                    DeleteManagedBinary(userPaths.InstalledBinaryPath);
                    await Console.Out.WriteLineAsync(
                        $"Removed installed binary if it existed: {userPaths.InstalledBinaryPath}");
                });
        }
        else
        {
            await Console.Out.WriteLineAsync(
                "Skipped installed binary cleanup because one or more hook cleanup steps did "
                + $"not complete successfully: {userPaths.InstalledBinaryPath}");
        }
    }

    private static async Task TryRunCleanupStepAsync(string stepName, Func<Task> cleanupStep)
    {
        try
        {
            await cleanupStep();
        }
        catch (Exception ex) when (
            ex is IOException or UnauthorizedAccessException or NotSupportedException
                or InvalidOperationException)
        {
            await Console.Error.WriteLineAsync($"{stepName} failed during cleanup: {ex.Message}");
        }
    }

    private async Task<bool> TryResolveCredentialsAsync(CancellationToken cancellationToken)
        => await telegramCredentialProvider.TryResolveAsync(cancellationToken) is not null;

    private string GetCurrentUtcTimestamp()
        => timeProvider
            .GetUtcNow()
            .UtcDateTime
            .ToString("yyyy-MM-ddTHH:mm:ss.fff'Z'", CultureInfo.InvariantCulture);
}
