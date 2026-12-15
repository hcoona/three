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

            using IDisposable logScope = sessionLogFileContext.UseLogFile(
                userPaths.UserLogFilePath);
            AppLog.StartingUserInstall(logger);
            bool hadInstalledBinary = File.Exists(userPaths.InstalledBinaryPath);

            // Both old command-hook formats invoke a command the new worker no longer has.
            if (!await RemoveLegacyCopilotCliHooksAsync(userPaths)
                || !await RemoveLocalHooksAsync(userPaths))
            {
                await Console.Error.WriteLineAsync(
                    ("Hook cleanup incomplete. Fix the problem and retry user install "
                    + "with the same paths.").AsMemory(),
                    CancellationToken.None);
                AppLog.CompletedUserInstall(logger, userPaths.InstallRoot, succeeded: false);
                return 1;
            }

            IReadOnlyList<string> secretMessages =
                await telegramCredentialProvider.StoreForInstallAsync(
                    options.TelegramBotToken,
                    options.TelegramChatId,
                    options.SkipSecretPrompt,
                    cancellationToken);

            ConfigurationApplyResult extensionResult;
            try
            {
                CopyBinary(sourceBinaryPath, userPaths.InstalledBinaryPath);
                extensionResult = CopilotCliExtensionManager.Install(
                    copilotCliExtensionFilePath,
                    userPaths.InstalledBinaryPath);
                if (!extensionResult.Applied)
                {
                    throw new InvalidOperationException(extensionResult.Message);
                }
            }
            catch
            {
                if (!hadInstalledBinary)
                {
                    await CleanupFailedInstallArtifactsAsync(userPaths);
                }

                throw;
            }

            await Console.Out.WriteLineAsync(
                $"Installed binary: {userPaths.InstalledBinaryPath}".AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                extensionResult.Message.AsMemory(),
                CancellationToken.None);

            foreach (string secretMessage in secretMessages)
            {
                await Console.Out.WriteLineAsync(secretMessage.AsMemory(), CancellationToken.None);
            }

            await Console.Out.WriteLineAsync(
                $"Telegram credentials are ready in gopass under '{AppConstants.SecretPrefix}'."
                    .AsMemory(),
                CancellationToken.None);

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
            ValidateUserArtifactPaths(userPaths);

            using IDisposable logScope = sessionLogFileContext.UseLogFile(
                userPaths.UserLogFilePath);
            AppLog.StartingUserUninstall(logger);

            if (!await RemoveLegacyCopilotCliHooksAsync(userPaths))
            {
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

            if (!await RemoveLocalHooksAsync(userPaths))
            {
                await Console.Error.WriteLineAsync(
                    ("Local cleanup incomplete. Fix the problem and retry user uninstall "
                    + "with the same paths.").AsMemory(),
                    CancellationToken.None);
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

            AppLog.CompletedUserUninstall(logger, userPaths.InstallRoot, secretsRemoved);
            return secretsRemoved ? 0 : 1;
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
            ValidateUserArtifactPaths(userPaths, includeLocalCleanup: false);
            using IDisposable logScope = sessionLogFileContext.UseLogFile(
                userPaths.UserLogFilePath);
            AppLog.StartingUserHealth(logger);
            bool secretStoreAvailable =
                await telegramCredentialProvider.IsSecretStoreAvailableAsync(cancellationToken);
            bool credentialsAvailable = await TryResolveCredentialsAsync(cancellationToken);
            bool binaryInstalled = File.Exists(userPaths.InstalledBinaryPath);
            bool copilotCliHookFileInstalled =
                UserHookConfigurationManager.IsManagedCopilotCliHookFileInstalled(
                    userPaths.CopilotCliHookFilePath,
                    userPaths.InstalledBinaryPath);
            string copilotCliExtensionFilePath = AppPaths.GetCopilotCliExtensionFilePath(
                userPaths.CopilotCliHookFilePath);
            bool copilotCliExtensionInstalled = CopilotCliExtensionManager.IsInstalled(
                copilotCliExtensionFilePath,
                userPaths.InstalledBinaryPath);

            await Console.Out.WriteLineAsync(
                FormatCheck("Installed binary", binaryInstalled, userPaths.InstalledBinaryPath)
                    .AsMemory(),
                CancellationToken.None);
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
                && !copilotCliHookFileInstalled
                && copilotCliExtensionInstalled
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
            ValidateUserArtifactPaths(userPaths, includeLocalCleanup: false);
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
            bool copilotCliHookFileInstalled =
                UserHookConfigurationManager.IsManagedCopilotCliHookFileInstalled(
                    userPaths.CopilotCliHookFilePath,
                    userPaths.InstalledBinaryPath);
            string copilotCliExtensionFilePath = AppPaths.GetCopilotCliExtensionFilePath(
                userPaths.CopilotCliHookFilePath);
            bool copilotCliExtensionInstalled = CopilotCliExtensionManager.IsInstalled(
                copilotCliExtensionFilePath,
                userPaths.InstalledBinaryPath);
            string executionEnvironment = AppPaths.GetExecutionEnvironmentDisplay();
            string workspaceLogPathPattern = AppPaths.GetSessionLogPathPattern(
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
                $"Copilot CLI hook file path : {userPaths.CopilotCliHookFilePath}".AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(
                $"Copilot CLI extension path : {copilotCliExtensionFilePath}".AsMemory(),
                CancellationToken.None);
            await Console.Out.WriteLineAsync(CopilotHarnessHint.AsMemory(), CancellationToken.None);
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
        bool includeLocalCleanup = true)
    {
        string? validationError = AppPaths.ValidateUserArtifactPathCollisions(
            userPaths,
            sourceBinaryPath,
            includeLocalCleanup);
        if (validationError is not null)
        {
            throw new InvalidOperationException(validationError);
        }
    }

    private static string FormatCheck(string label, bool isSuccess, string details)
        => $"{(isSuccess ? "[OK]" : "[FAIL]")} {label}: {details}";

    private static string FormatSecretValue(string? value)
        => string.IsNullOrWhiteSpace(value) ? "<missing>" : value;

    private static async Task<bool> RemoveLegacyCopilotCliHooksAsync(UserInstallationPaths paths)
    {
        ConfigurationApplyResult result =
            UserHookConfigurationManager.UninstallManagedCopilotCliHookFile(
                paths.CopilotCliHookFilePath);
        await Console.Out.WriteLineAsync(result.Message);
        return result.Applied;
    }

    private async Task<bool> RemoveLocalHooksAsync(UserInstallationPaths paths)
    {
        try
        {
            UserHookConfigurationManager.HookRemoval? removal =
                UserHookConfigurationManager.PlanLocalRemoval(paths.ManagedHookFilePath);
            if (removal is null)
            {
                return true;
            }

            if (!removal.KeepRegistration && !await RemoveLocalRegistrationsAsync(paths))
            {
                return false;
            }

            removal.Apply();
            await Console.Out.WriteLineAsync($"Removed Notifier's Local hooks: {removal.Path}");
            return true;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
            or InvalidOperationException or System.Text.Json.JsonException)
        {
            await Console.Error.WriteLineAsync(
                $"Cannot clean up Local hooks at '{paths.ManagedHookFilePath}': {ex.Message}");
            return false;
        }
    }

    private async Task<bool> RemoveLocalRegistrationsAsync(UserInstallationPaths paths)
    {
        List<VsCodeSettingsWritePlan> changes = [];
        foreach (string settingsPath in paths.VsCodeSettingsPaths)
        {
            ConfigurationPlanResult plan = VsCodeSettingsManager.PlanUnregisterHookFile(
                settingsPath,
                paths.ManagedHookFilePath);
            if (!plan.Applied)
            {
                await Console.Error.WriteLineAsync(plan.Message);
                return false;
            }

            if (plan.WritePlan is not null)
            {
                changes.Add(plan.WritePlan);
            }
        }

        // A partial cleanup is safe while the old hook and worker remain available.
        string timestamp = GetCurrentUtcTimestamp();
        foreach (VsCodeSettingsWritePlan change in changes)
        {
            ConfigurationApplyResult result = VsCodeSettingsManager.ApplyWritePlan(
                change, timestamp);
            await Console.Out.WriteLineAsync(result.Message);
            if (result.Applied)
            {
                continue;
            }

            if (result.CandidatePath is not null)
            {
                await Console.Error.WriteLineAsync(
                    $"VS Code settings candidate file: {result.CandidatePath}");
            }

            return false;
        }

        return true;
    }

    private static async Task CleanupFailedInstallArtifactsAsync(UserInstallationPaths paths)
    {
        try
        {
            ConfigurationApplyResult result = CopilotCliExtensionManager.Uninstall(
                AppPaths.GetCopilotCliExtensionFilePath(paths.CopilotCliHookFilePath));
            await Console.Out.WriteLineAsync(result.Message);
            if (result.Applied)
            {
                DeleteManagedBinary(paths.InstalledBinaryPath);
            }
        }
        catch (Exception ex) when (
            ex is IOException or UnauthorizedAccessException or NotSupportedException
                or InvalidOperationException)
        {
            await Console.Error.WriteLineAsync($"Install cleanup failed: {ex.Message}");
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
