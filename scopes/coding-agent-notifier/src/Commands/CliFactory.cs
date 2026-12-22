using System.CommandLine;
using Microsoft.Extensions.DependencyInjection;

namespace Hcoona.CodingAgentNotifier.Commands;

internal static class CliFactory
{
    public static RootCommand CreateRootCommand(IServiceProvider services)
    {
        CopilotCliNotificationService copilotCliNotificationService =
            services.GetRequiredService<CopilotCliNotificationService>();
        UserCommandService userCommandService = services.GetRequiredService<UserCommandService>();

        RootCommand rootCommand = new("Coding agent notifications.");
        rootCommand.Subcommands.Add(CreateCopilotCliCommand(copilotCliNotificationService));
        rootCommand.Subcommands.Add(CreateUserCommand(userCommandService));
        return rootCommand;
    }

    private static Command CreateCopilotCliCommand(
        CopilotCliNotificationService copilotCliNotificationService)
    {
        Option<FileInfo?> eventFileOption = new("--event-file")
        {
            Description = "Path to the durable Copilot CLI event file.",
        };
        eventFileOption.Validators.Add(result =>
        {
            FileInfo? eventFile = result.GetValue(eventFileOption);
            if (eventFile is null || !eventFile.Exists)
            {
                result.AddError("--event-file must point to an existing file.");
            }
        });

        Command sessionEventCommand = new(
            "session-event",
            "Deliver a durable GitHub Copilot CLI lifecycle event.")
        {
            eventFileOption,
        };
        sessionEventCommand.SetAction(
            (ParseResult parseResult, CancellationToken cancellationToken) =>
                copilotCliNotificationService.HandleSessionEventFileAsync(
                    parseResult.GetValue(eventFileOption)!,
                    cancellationToken));

        Command copilotCliCommand = new(
            "copilot-cli",
            "Handle GitHub Copilot CLI extension events.");
        copilotCliCommand.Subcommands.Add(sessionEventCommand);
        return copilotCliCommand;
    }

    private static Command CreateUserCommand(UserCommandService userCommandService)
    {
        Command userCommand = new("user", "Manage the user-level installation and diagnostics.");

        Option<FileInfo?> binaryPathOption = new("--binary-path")
        {
            Description =
                "Path to the published native executable to install. Defaults to the current "
                + "executable.",
        };
        binaryPathOption.Validators.Add(result =>
        {
            FileInfo? fileInfo = result.GetValue(binaryPathOption);
            if (fileInfo is not null && !fileInfo.Exists)
            {
                result.AddError("The --binary-path value must point to an existing file.");
            }
        });

        Option<string?> telegramBotTokenOption = new("--telegram-bot-token")
        {
            Description =
                "Telegram bot token to persist in gopass when the secret "
                + "is missing or overwrite is confirmed.",
        };

        Option<string?> telegramChatIdOption = new("--telegram-chat-id")
        {
            Description =
                "Telegram chat id to persist in gopass when the secret "
                + "is missing or overwrite is confirmed.",
        };

        Option<bool> skipSecretPromptOption = new("--skip-secret-prompt")
        {
            Description =
                "Do not prompt for missing values or overwrite "
                + "confirmation; keep existing stored secrets when present.",
        };

        Option<bool> promptOption = new("--prompt")
        {
            Description =
                "Prompt interactively for any secret values not provided "
                + "explicitly when updating stored secrets.",
        };

        Option<DirectoryInfo?> installRootOption = new("--install-root")
        {
            Description = "Override the user-level installation root directory.",
        };

        Option<FileInfo?> hookFilePathOption = new("--hook-file-path")
        {
            Description = "Path to the old VS Code Local hook file for cleanup.",
        };

        Option<FileInfo?> copilotCliHookFilePathOption = new("--copilot-cli-hook-file-path")
        {
            Description = "Override the GitHub Copilot CLI user-level hook JSON file path.",
        };

        Option<FileInfo[]> vsCodeSettingsPathsOption = new("--vscode-settings-path")
        {
            Description =
                "Override the VS Code settings.json paths for Local cleanup. "
                + "Repeat for every previously configured target.",
        };
        vsCodeSettingsPathsOption.AllowMultipleArgumentsPerToken = true;

        Option<bool> removeSecretsOption = new("--remove-secrets")
        {
            Description = "Also remove the stored Telegram secrets from gopass during uninstall.",
        };

        Option<string?> messageOption = new("--message")
        {
            Description = "Optional Chinese text to include in the test notification summary.",
        };

        Command installCommand = new(
            "install",
            "Install the shared Copilot extension and worker, removing old Local hooks.")
        {
            binaryPathOption,
            telegramBotTokenOption,
            telegramChatIdOption,
            skipSecretPromptOption,
            installRootOption,
            hookFilePathOption,
            copilotCliHookFilePathOption,
            vsCodeSettingsPathsOption,
        };
        installCommand.SetAction((ParseResult parseResult, CancellationToken cancellationToken) =>
            userCommandService.InstallAsync(
                new InstallCommandOptions
                {
                    BinaryPath = parseResult.GetValue(binaryPathOption),
                    TelegramBotToken = parseResult.GetValue(telegramBotTokenOption),
                    TelegramChatId = parseResult.GetValue(telegramChatIdOption),
                    SkipSecretPrompt = parseResult.GetValue(skipSecretPromptOption),
                    InstallRoot = parseResult.GetValue(installRootOption),
                    ManagedHookFilePath = parseResult.GetValue(hookFilePathOption),
                    CopilotCliHookFilePath = parseResult.GetValue(copilotCliHookFilePathOption),
                    VsCodeSettingsPaths = parseResult.GetValue(vsCodeSettingsPathsOption),
                },
                cancellationToken));

        Command uninstallCommand = new(
            "uninstall",
            "Remove the shared extension, managed hooks, worker and queued events.")
        {
            removeSecretsOption,
            installRootOption,
            hookFilePathOption,
            copilotCliHookFilePathOption,
            vsCodeSettingsPathsOption,
        };
        uninstallCommand.SetAction((ParseResult parseResult, CancellationToken cancellationToken) =>
            userCommandService.UninstallAsync(
                new UninstallCommandOptions
                {
                    RemoveSecrets = parseResult.GetValue(removeSecretsOption),
                    InstallRoot = parseResult.GetValue(installRootOption),
                    ManagedHookFilePath = parseResult.GetValue(hookFilePathOption),
                    CopilotCliHookFilePath = parseResult.GetValue(copilotCliHookFilePathOption),
                    VsCodeSettingsPaths = parseResult.GetValue(vsCodeSettingsPathsOption),
                },
                cancellationToken));

        Command healthCommand = new(
            "health",
            "Validate the current user-level installation and secret resolution.")
        {
            installRootOption,
            copilotCliHookFilePathOption,
        };
        healthCommand.SetAction((ParseResult parseResult, CancellationToken cancellationToken) =>
            userCommandService.HealthAsync(
                new UserPathOverrides
                {
                    InstallRoot = parseResult.GetValue(installRootOption),
                    CopilotCliHookFilePath = parseResult.GetValue(copilotCliHookFilePathOption),
                },
                cancellationToken));

        Command diagnoseCommand = new(
            "diagnose",
            "Print a detailed diagnostic report for the current user-level installation.")
        {
            installRootOption,
            copilotCliHookFilePathOption,
        };
        diagnoseCommand.SetAction((ParseResult parseResult, CancellationToken cancellationToken) =>
            userCommandService.DiagnoseAsync(
                new UserPathOverrides
                {
                    InstallRoot = parseResult.GetValue(installRootOption),
                    CopilotCliHookFilePath = parseResult.GetValue(copilotCliHookFilePathOption),
                },
                cancellationToken));

        Command secretCommand = new(
            "secret",
            "Read or update the stored Telegram secrets.")
        {
            telegramBotTokenOption,
            telegramChatIdOption,
            promptOption,
            installRootOption,
        };
        secretCommand.SetAction((ParseResult parseResult, CancellationToken cancellationToken) =>
            userCommandService.SecretAsync(
                new SecretCommandOptions
                {
                    TelegramBotToken = parseResult.GetValue(telegramBotTokenOption),
                    TelegramChatId = parseResult.GetValue(telegramChatIdOption),
                    Prompt = parseResult.GetValue(promptOption),
                    InstallRoot = parseResult.GetValue(installRootOption),
                },
                cancellationToken));

        Command testNotificationCommand = new(
            "test-notification",
            "Send a test Telegram notification using the configured credentials.")
        {
            messageOption,
            installRootOption,
        };
        testNotificationCommand.SetAction(
            (ParseResult parseResult, CancellationToken cancellationToken) =>
            userCommandService.TestNotificationAsync(
                new TestNotificationCommandOptions
                {
                    Message = parseResult.GetValue(messageOption),
                    InstallRoot = parseResult.GetValue(installRootOption),
                },
                cancellationToken));

        userCommand.Subcommands.Add(installCommand);
        userCommand.Subcommands.Add(uninstallCommand);
        userCommand.Subcommands.Add(healthCommand);
        userCommand.Subcommands.Add(diagnoseCommand);
        userCommand.Subcommands.Add(secretCommand);
        userCommand.Subcommands.Add(testNotificationCommand);

        return userCommand;
    }
}
