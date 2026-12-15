using System.Text.Json;
using System.Text.Json.Nodes;
using Hcoona.CodingAgentNotifier.Commands;
using Hcoona.CodingAgentNotifier.Logging;
using Hcoona.CodingAgentNotifier.Notifications;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;
using Xunit.Abstractions;

namespace Hcoona.CodingAgentNotifier.Tests;

public sealed class UserCommandServiceTests(ITestOutputHelper output)
{
    [Fact]
    public async Task DiagnoseAsyncWritesUserCommandLogFile()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);

        try
        {
            SessionLogFileContext logContext = new();
            using ILoggerFactory loggerFactory = LoggerFactory.Create(builder =>
            {
                builder.ClearProviders();
                builder.SetMinimumLevel(LogLevel.Debug);
                builder.AddProvider(new SessionFileLoggerProvider(logContext));
            });

            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory,
                logContext);

            int exitCode = await service.DiagnoseAsync(
                new UserPathOverrides
                {
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(
                        CreateCopilotCliHookFilePath(installRoot)),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                },
                CancellationToken.None);

            Assert.Equal(0, exitCode);

            string logPath = AppPaths.GetUserLogPath(installRoot.FullName);
            Assert.True(File.Exists(logPath));

            string logContent = await File.ReadAllTextAsync(logPath, CancellationToken.None);
            Assert.Contains("Starting user diagnose command", logContent, StringComparison.Ordinal);
            Assert.Contains(
                "Completed user diagnose command",
                logContent,
                StringComparison.Ordinal);
            Assert.DoesNotContain("| InstallRoot=", logContent, StringComparison.Ordinal);
            FileAssertions.AssertOwnerOnlyFileMode(logPath);
        }
        finally
        {
            installRoot.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task InstallAsyncWhenSecretsAlreadyExistAsksBeforeKeepingThem()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        DirectoryInfo publishDirectory = Directory.CreateTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);

        try
        {
            FakeProcessRunner processRunner = new();
            processRunner.SeedSecret(AppPaths.GetTelegramBotTokenSecretPath(), "old-token");
            processRunner.SeedSecret(AppPaths.GetTelegramChatIdSecretPath(), "old-chat-id");

            FakeInteractiveConsole interactiveConsole = new(
                canPrompt: true,
                confirmResponses: [false, false]);
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                interactiveConsole);

            int exitCode = await service.InstallAsync(
                new InstallCommandOptions
                {
                    BinaryPath = new FileInfo(CreatePublishedBinary(publishDirectory)),
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(
                        CreateCopilotCliHookFilePath(installRoot)),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                },
                CancellationToken.None);

            Assert.Equal(0, exitCode);
            Assert.True(
                UserHookConfigurationManager.IsManagedHookFileInstalled(
                    managedHookFilePath));
            Assert.False(
                UserHookConfigurationManager.IsManagedCopilotCliHookFileInstalled(
                    CreateCopilotCliHookFilePath(installRoot),
                    Path.Combine(installRoot.FullName, AppPaths.GetManagedExecutableName())));
            Assert.True(
                CopilotCliExtensionManager.IsInstalled(
                    AppPaths.GetCopilotCliExtensionFilePath(
                        CreateCopilotCliHookFilePath(installRoot)),
                    Path.Combine(installRoot.FullName, AppPaths.GetManagedExecutableName())));
            Assert.All(
                vsCodeSettingsPaths,
                settingsPath => Assert.True(
                    VsCodeSettingsManager.IsHookFileRegistered(
                        settingsPath,
                        managedHookFilePath)));
            Assert.Equal(
                "old-token",
                processRunner.GetSecret(AppPaths.GetTelegramBotTokenSecretPath()));
            Assert.Equal(
                "old-chat-id",
                processRunner.GetSecret(AppPaths.GetTelegramChatIdSecretPath()));
            Assert.Equal(2, interactiveConsole.ConfirmationPrompts.Count);
        }
        finally
        {
            installRoot.Delete(recursive: true);
            publishDirectory.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task InstallAsyncWhenPromptsAreDisabledKeepsExistingSecrets()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        DirectoryInfo publishDirectory = Directory.CreateTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);

        try
        {
            FakeProcessRunner processRunner = new();
            processRunner.SeedSecret(AppPaths.GetTelegramBotTokenSecretPath(), "old-token");
            processRunner.SeedSecret(AppPaths.GetTelegramChatIdSecretPath(), "old-chat-id");

            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                new FakeInteractiveConsole(canPrompt: false));

            int exitCode = await service.InstallAsync(
                new InstallCommandOptions
                {
                    BinaryPath = new FileInfo(CreatePublishedBinary(publishDirectory)),
                    TelegramBotToken = "new-token",
                    TelegramChatId = "new-chat-id",
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(
                        CreateCopilotCliHookFilePath(installRoot)),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                },
                CancellationToken.None);

            Assert.Equal(0, exitCode);
            Assert.Equal(
                "old-token",
                processRunner.GetSecret(AppPaths.GetTelegramBotTokenSecretPath()));
            Assert.Equal(
                "old-chat-id",
                processRunner.GetSecret(AppPaths.GetTelegramChatIdSecretPath()));
        }
        finally
        {
            installRoot.Delete(recursive: true);
            publishDirectory.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task UpgradeSharesOneExtensionAndUninstallPreservesEditorChoices()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        DirectoryInfo publishDirectory = Directory.CreateTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);

        try
        {
            FakeProcessRunner processRunner = new();
            processRunner.SeedSecret(AppPaths.GetTelegramBotTokenSecretPath(), "bot-token");
            processRunner.SeedSecret(AppPaths.GetTelegramChatIdSecretPath(), "chat-id");

            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                new FakeInteractiveConsole(canPrompt: false));

            foreach (string target in vsCodeSettingsPaths)
            {
                await File.WriteAllTextAsync(target, """
                    {
                      "chat.canvases.enabled": false,
                      "chat.hookFilesLocations": { "~/other/hooks.json": true }
                    }
                    """);
            }

            string hookPath = CreateCopilotCliHookFilePath(installRoot);
            string extensionPath = AppPaths.GetCopilotCliExtensionFilePath(hookPath);
            InstallCommandOptions options = new()
            {
                BinaryPath = new FileInfo(CreatePublishedBinary(publishDirectory)),
                InstallRoot = installRoot,
                ManagedHookFilePath = new FileInfo(managedHookFilePath),
                CopilotCliHookFilePath = new FileInfo(hookPath),
                VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                SkipSecretPrompt = true,
            };
            Assert.Equal(0, await service.InstallAsync(options, CancellationToken.None));
            await File.AppendAllTextAsync(extensionPath, "// previous version");
            Assert.Equal(0, await service.InstallAsync(options, CancellationToken.None));
            string home = Path.Combine(installRoot.FullName, "copilot-home");
            Assert.Equal(extensionPath, Assert.Single(
                Directory.GetFiles(home, "extension.mjs", SearchOption.AllDirectories)));
            Assert.True(CopilotCliExtensionManager.IsInstalled(
                extensionPath,
                Path.Combine(installRoot.FullName, AppPaths.GetManagedExecutableName())));
            Assert.False(File.Exists(hookPath));
            foreach (string target in vsCodeSettingsPaths)
            {
                Assert.True(VsCodeSettingsManager.IsHookFileRegistered(
                    target, managedHookFilePath));
                AssertEditorChoices(target);
            }

            string eventSpoolDirectory = AppPaths.GetCopilotCliEventSpoolDirectory(
                Path.Combine(installRoot.FullName, AppPaths.GetManagedExecutableName()));
            Directory.CreateDirectory(eventSpoolDirectory);
            string managedEventPath = Path.Combine(
                eventSpoolDirectory,
                new string('a', 64) + ".json");
            string unrecognizedFilePath = Path.Combine(eventSpoolDirectory, "keep.txt");
            File.WriteAllText(
                managedEventPath,
                "{}");
            File.WriteAllText(unrecognizedFilePath, "keep");

            int uninstallExitCode = await service.UninstallAsync(
                new UninstallCommandOptions
                {
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(
                        CreateCopilotCliHookFilePath(installRoot)),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                },
                CancellationToken.None);

            Assert.False(File.Exists(extensionPath));
            Assert.All(vsCodeSettingsPaths, AssertEditorChoices);
            Assert.Equal(0, uninstallExitCode);
            Assert.False(File.Exists(managedHookFilePath));
            Assert.False(File.Exists(CreateCopilotCliHookFilePath(installRoot)));
            Assert.False(File.Exists(managedEventPath));
            Assert.True(File.Exists(unrecognizedFilePath));
            Assert.All(
                vsCodeSettingsPaths,
                settingsPath => Assert.False(
                    VsCodeSettingsManager.IsHookFileRegistered(
                        settingsPath,
                        managedHookFilePath)));
        }
        finally
        {
            installRoot.Delete(recursive: true);
            publishDirectory.Delete(recursive: true);
        }

        static void AssertEditorChoices(string target)
        {
            using JsonDocument settings = JsonDocument.Parse(File.ReadAllText(target));
            Assert.False(settings.RootElement.GetProperty("chat.canvases.enabled").GetBoolean());
            Assert.True(settings.RootElement.GetProperty("chat.hookFilesLocations")
                .GetProperty("~/other/hooks.json").GetBoolean());
        }
    }

    [Fact]
    public async Task LocalSwitchAndUninstallReplanAfterSettingsFailure()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        DirectoryInfo publishDirectory = Directory.CreateTempSubdirectory();
        try
        {
            string[] paths = CreateVsCodeSettingsPaths(installRoot);
            string desktopPath = paths[0];
            string serverPath = paths[1];
            string hookPath = Path.Combine(installRoot.FullName, AppConstants.ManagedHookFileName);
            string location = HomeRelativeLocation(hookPath);
            string extensionPath = Path.Combine(
                installRoot.FullName, "copilot-home", "extensions", "coding-agent-notifier",
                "extension.mjs");
            FileInfo published = new(CreatePublishedBinary(publishDirectory));
            string binaryPath = Path.Combine(installRoot.FullName, published.Name);
            FakeProcessRunner process = new();
            process.SeedSecret(AppPaths.GetTelegramBotTokenSecretPath(), "bot-token");
            process.SeedSecret(AppPaths.GetTelegramChatIdSecretPath(), "chat-id");
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(), null, new SessionLogFileContext(),
                process, new FakeInteractiveConsole(canPrompt: false));
            InstallCommandOptions install = new()
            {
                BinaryPath = published,
                InstallRoot = installRoot,
                ManagedHookFilePath = new FileInfo(hookPath),
                CopilotCliHookFilePath = new FileInfo(CreateCopilotCliHookFilePath(installRoot)),
                VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(paths),
                SkipSecretPrompt = true,
            };
            UninstallCommandOptions uninstall = new()
            {
                InstallRoot = installRoot,
                ManagedHookFilePath = install.ManagedHookFilePath,
                CopilotCliHookFilePath = install.CopilotCliHookFilePath,
                VsCodeSettingsPaths = install.VsCodeSettingsPaths,
            };
            Dictionary<string, InstallationSnapshot> trace = [];
            File.WriteAllText(desktopPath, """
                {"editor.tabSize":7,"chat.hookFilesLocations":{"~/other/hooks.json":true}}
                """);
            File.WriteAllText(serverPath, """
                {"editor.tabSize":4,"chat.hookFilesLocations":{"~/other/hooks.json":false}}
                """);

            Assert.Equal(0, await service.InstallAsync(install, CancellationToken.None));
            string desktopJsonc = "// Keep this comment.\n" + File.ReadAllText(desktopPath);
            File.WriteAllText(desktopPath, desktopJsonc);
            JsonObject server = ReadSettings(serverPath);
            JsonObject serverHooks = server["chat.hookFilesLocations"]!.AsObject();
            Assert.True(serverHooks[location]!.GetValue<bool>());
            serverHooks.Remove(location);
            File.WriteAllText(serverPath, server.ToJsonString());
            InstallationSnapshot before = Observe("BeforeSwitch");
            Assert.True(before.Binary && before.Hook && before.Extension);
            Assert.True(before.Desktop && !before.Server);
            Assert.False(before.Edit);

            FailOnPathWriter switchFault = new(serverPath);
            using (AtomicTextFileWriter.UseWriterForTesting(switchFault))
            {
                Assert.Equal(1, await service.InstallAsync(install, CancellationToken.None));
            }

            Assert.True(switchFault.Failed);
            Assert.DoesNotContain(switchFault.Writes, write => write.Path == desktopPath);
            Assert.DoesNotContain((extensionPath, false), switchFault.Writes);
            Assert.Equal(desktopJsonc, File.ReadAllText(desktopPath));
            Assert.Equal(before, Observe("SwitchFailed"));

            Assert.Equal(0, await service.InstallAsync(install, CancellationToken.None));
            Assert.Equal(desktopJsonc, File.ReadAllText(desktopPath));
            Assert.Equal(before with { Server = true }, Observe("Switched"));

            FailOnPathWriter uninstallFault = new(serverPath, () =>
            {
                JsonObject desktop = ReadSettings(desktopPath);
                Assert.False(desktop["chat.hookFilesLocations"]!.AsObject().ContainsKey(location));
                desktop["editor.fontSize"] = 18;
                File.WriteAllText(desktopPath, desktop.ToJsonString());
            });
            using (AtomicTextFileWriter.UseWriterForTesting(uninstallFault))
            {
                Assert.Equal(1, await service.UninstallAsync(uninstall, CancellationToken.None));
            }

            Assert.True(uninstallFault.Failed);
            InstallationSnapshot failed = Observe("UninstallFailed");
            Assert.True(failed.Binary && failed.Hook);
            Assert.True(failed.Server && !failed.Desktop);
            Assert.True(failed.Edit);

            Assert.Equal(0, await service.UninstallAsync(uninstall, CancellationToken.None));
            InstallationSnapshot removed = Observe("Uninstalled");
            Assert.False(removed.Binary || removed.Hook || removed.Extension);
            Assert.False(removed.Desktop || removed.Server);
            Assert.True(removed.Edit);
            output.WriteLine("InstallationTrace " + JsonSerializer.Serialize(
                trace, JsonSerializerOptions.Web));

            InstallationSnapshot Observe(string step)
            {
                Assert.Equal(
                    "bot-token", process.GetSecret(AppPaths.GetTelegramBotTokenSecretPath()));
                Assert.Equal("chat-id", process.GetSecret(AppPaths.GetTelegramChatIdSecretPath()));
                JsonObject desktop = ReadSettings(desktopPath);
                InstallationSnapshot snapshot = new(
                    File.Exists(binaryPath), File.Exists(hookPath), File.Exists(extensionPath),
                    ReadRegistration(desktop, 7, otherEnabled: true),
                    ReadRegistration(ReadSettings(serverPath), 4, otherEnabled: false),
                    desktop["editor.fontSize"]?.GetValue<int>() == 18);
                trace.Add(step, snapshot);
                return snapshot;
            }

            bool ReadRegistration(JsonObject settings, int tabSize, bool otherEnabled)
            {
                Assert.Equal(tabSize, settings["editor.tabSize"]!.GetValue<int>());
                JsonObject hooks = settings["chat.hookFilesLocations"]!.AsObject();
                Assert.Equal(otherEnabled, hooks["~/other/hooks.json"]!.GetValue<bool>());
                bool present = hooks.TryGetPropertyValue(location, out JsonNode? managed);
                if (present)
                {
                    Assert.Equal(JsonValueKind.True, managed?.GetValueKind());
                }

                return present;
            }
        }
        finally
        {
            installRoot.Delete(recursive: true);
            publishDirectory.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task UninstallAsyncPreservesNonCliGenericManagedEntriesInCopilotCliHookFile()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        DirectoryInfo publishDirectory = Directory.CreateTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string copilotCliHookFilePath = CreateCopilotCliHookFilePath(installRoot);
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);

        try
        {
            FakeProcessRunner processRunner = new();
            processRunner.SeedSecret(AppPaths.GetTelegramBotTokenSecretPath(), "bot-token");
            processRunner.SeedSecret(AppPaths.GetTelegramChatIdSecretPath(), "chat-id");

            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                new FakeInteractiveConsole(canPrompt: false));

            int installExitCode = await service.InstallAsync(
                new InstallCommandOptions
                {
                    BinaryPath = new FileInfo(CreatePublishedBinary(publishDirectory)),
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(copilotCliHookFilePath),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                    SkipSecretPrompt = true,
                },
                CancellationToken.None);

            Assert.Equal(0, installExitCode);
            Directory.CreateDirectory(Path.GetDirectoryName(copilotCliHookFilePath)!);
            File.WriteAllText(
                copilotCliHookFilePath,
                """
                {
                  "version": 1,
                  "hooks": {
                    "Stop": [
                      {
                        "type": "command",
                        "command": "generic stop",
                        "timeout": 20,
                        "env": {
                          "HCOONA_CODING_AGENT_NOTIFIER": "1"
                        }
                      }
                    ]
                  }
                }
                """);

            int uninstallExitCode = await service.UninstallAsync(
                new UninstallCommandOptions
                {
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(copilotCliHookFilePath),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                },
                CancellationToken.None);

            Assert.Equal(0, uninstallExitCode);
            Assert.True(File.Exists(copilotCliHookFilePath));
            string copilotCliHookFileContent = await File.ReadAllTextAsync(
                copilotCliHookFilePath,
                CancellationToken.None);
            Assert.Contains("generic stop", copilotCliHookFileContent, StringComparison.Ordinal);
            Assert.Contains(
                "HCOONA_CODING_AGENT_NOTIFIER",
                copilotCliHookFileContent,
                StringComparison.Ordinal);
            Assert.False(File.Exists(managedHookFilePath));
        }
        finally
        {
            installRoot.Delete(recursive: true);
            publishDirectory.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task UninstallAsyncPreservesManagedArtifactsWhenCopilotCliHookFileCannotBeParsed()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        DirectoryInfo publishDirectory = Directory.CreateTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string copilotCliHookFilePath = CreateCopilotCliHookFilePath(installRoot);
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);

        try
        {
            FakeProcessRunner processRunner = new();
            processRunner.SeedSecret(AppPaths.GetTelegramBotTokenSecretPath(), "bot-token");
            processRunner.SeedSecret(AppPaths.GetTelegramChatIdSecretPath(), "chat-id");

            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                new FakeInteractiveConsole(canPrompt: false));

            int installExitCode = await service.InstallAsync(
                new InstallCommandOptions
                {
                    BinaryPath = new FileInfo(CreatePublishedBinary(publishDirectory)),
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(copilotCliHookFilePath),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                    SkipSecretPrompt = true,
                },
                CancellationToken.None);

            Assert.Equal(0, installExitCode);

            string installedBinaryPath = Path.Combine(
                installRoot.FullName,
                AppPaths.GetManagedExecutableName());
            string originalManagedHookFileContent = await File.ReadAllTextAsync(
                managedHookFilePath,
                CancellationToken.None);
            string[] originalSettingsContents =
                [.. vsCodeSettingsPaths.Select(File.ReadAllText)];
            const string unparsableCopilotCliHookFileContent = "{";
            Directory.CreateDirectory(Path.GetDirectoryName(copilotCliHookFilePath)!);
            await File.WriteAllTextAsync(
                copilotCliHookFilePath,
                unparsableCopilotCliHookFileContent,
                CancellationToken.None);

            int uninstallExitCode = await service.UninstallAsync(
                new UninstallCommandOptions
                {
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(copilotCliHookFilePath),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                    RemoveSecrets = true,
                },
                CancellationToken.None);

            Assert.Equal(1, uninstallExitCode);
            Assert.True(File.Exists(installedBinaryPath));
            Assert.Equal("native-aot-placeholder", File.ReadAllText(installedBinaryPath));
            Assert.True(File.Exists(managedHookFilePath));
            Assert.Equal(
                originalManagedHookFileContent,
                await File.ReadAllTextAsync(managedHookFilePath, CancellationToken.None));
            Assert.Equal(
                unparsableCopilotCliHookFileContent,
                await File.ReadAllTextAsync(copilotCliHookFilePath, CancellationToken.None));
            Assert.All(
                vsCodeSettingsPaths,
                settingsPath => Assert.True(
                    VsCodeSettingsManager.IsHookFileRegistered(
                        settingsPath,
                        managedHookFilePath)));
            Assert.Equal(originalSettingsContents[0], File.ReadAllText(vsCodeSettingsPaths[0]));
            Assert.Equal(originalSettingsContents[1], File.ReadAllText(vsCodeSettingsPaths[1]));
            Assert.Equal(
                "bot-token",
                processRunner.GetSecret(AppPaths.GetTelegramBotTokenSecretPath()));
            Assert.Equal(
                "chat-id",
                processRunner.GetSecret(AppPaths.GetTelegramChatIdSecretPath()));
        }
        finally
        {
            installRoot.Delete(recursive: true);
            publishDirectory.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task HealthAsyncReportsHealthyWhenManagedHookFileAndRegistrationExist()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        DirectoryInfo publishDirectory = Directory.CreateTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);

        try
        {
            FakeProcessRunner processRunner = new();
            processRunner.SeedSecret(AppPaths.GetTelegramBotTokenSecretPath(), "bot-token");
            processRunner.SeedSecret(AppPaths.GetTelegramChatIdSecretPath(), "chat-id");

            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                new FakeInteractiveConsole(canPrompt: false));

            int installExitCode = await service.InstallAsync(
                new InstallCommandOptions
                {
                    BinaryPath = new FileInfo(CreatePublishedBinary(publishDirectory)),
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(
                        CreateCopilotCliHookFilePath(installRoot)),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                    SkipSecretPrompt = true,
                },
                CancellationToken.None);

            int healthExitCode = await service.HealthAsync(
                new UserPathOverrides
                {
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(
                        CreateCopilotCliHookFilePath(installRoot)),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                },
                CancellationToken.None);

            Assert.Equal(0, installExitCode);
            Assert.Equal(0, healthExitCode);
        }
        finally
        {
            installRoot.Delete(recursive: true);
            publishDirectory.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task HealthAndDiagnoseAsyncReportInvalidArtifactPathConfiguration()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string installedBinaryPath = Path.Combine(
            installRoot.FullName,
            AppPaths.GetManagedExecutableName());
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);

        try
        {
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner: new FakeProcessRunner(),
                interactiveConsole: new FakeInteractiveConsole(canPrompt: false));
            UserPathOverrides invalidOptions = new()
            {
                InstallRoot = installRoot,
                ManagedHookFilePath = new FileInfo(managedHookFilePath),
                CopilotCliHookFilePath = new FileInfo(installedBinaryPath),
                VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
            };

            int healthExitCode = await service.HealthAsync(invalidOptions, CancellationToken.None);
            int diagnoseExitCode = await service.DiagnoseAsync(
                invalidOptions,
                CancellationToken.None);

            Assert.Equal(1, healthExitCode);
            Assert.Equal(1, diagnoseExitCode);
        }
        finally
        {
            installRoot.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task HealthAndDiagnoseAsyncRejectExistingInapplicableSettingsPathCollision()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        DirectoryInfo publishDirectory = Directory.CreateTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);
        VsCodeSettingsTarget[] installTargets = CreateVsCodeSettingsTargets(
            vsCodeSettingsPaths,
            serverApplicable: false);
        VsCodeSettingsTarget[] healthTargets =
        [
            installTargets[0],
            installTargets[1] with { SettingsPath = managedHookFilePath },
        ];

        try
        {
            FakeProcessRunner processRunner = new();
            processRunner.SeedSecret(AppPaths.GetTelegramBotTokenSecretPath(), "bot-token");
            processRunner.SeedSecret(AppPaths.GetTelegramChatIdSecretPath(), "chat-id");
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                new FakeInteractiveConsole(canPrompt: false));

            int installExitCode = await service.InstallAsync(
                new InstallCommandOptions
                {
                    BinaryPath = new FileInfo(CreatePublishedBinary(publishDirectory)),
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(
                        CreateCopilotCliHookFilePath(installRoot)),
                    VsCodeSettingsTargets = installTargets,
                    SkipSecretPrompt = true,
                },
                CancellationToken.None);

            UserPathOverrides invalidOptions = new()
            {
                InstallRoot = installRoot,
                ManagedHookFilePath = new FileInfo(managedHookFilePath),
                CopilotCliHookFilePath = new FileInfo(
                    CreateCopilotCliHookFilePath(installRoot)),
                VsCodeSettingsTargets = healthTargets,
            };
            int healthExitCode = await service.HealthAsync(invalidOptions, CancellationToken.None);
            int diagnoseExitCode = await service.DiagnoseAsync(
                invalidOptions,
                CancellationToken.None);

            Assert.Equal(0, installExitCode);
            Assert.Equal(1, healthExitCode);
            Assert.Equal(1, diagnoseExitCode);
        }
        finally
        {
            installRoot.Delete(recursive: true);
            publishDirectory.Delete(recursive: true);
        }
    }

    [Fact]
    public Task InstallAsyncCleansUpFreshArtifactsWhenExtensionWriteFails()
        => AssertFreshInstallCleanupAsync(failExtensionWrite: true);

    [Fact]
    public Task InstallAsyncRollsBackPriorVsCodeSettingsUpdatesWhenLaterTargetWriteFails()
        => AssertFreshInstallCleanupAsync(failExtensionWrite: false);

    private static async Task AssertFreshInstallCleanupAsync(bool failExtensionWrite)
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        DirectoryInfo publishDirectory = Directory.CreateTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string installedBinaryPath = Path.Combine(
            installRoot.FullName, AppPaths.GetManagedExecutableName());
        string copilotCliHookFilePath = CreateCopilotCliHookFilePath(installRoot);
        string extensionPath = AppPaths.GetCopilotCliExtensionFilePath(copilotCliHookFilePath);
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);

        try
        {
            const string desktop = """{ "editor.fontSize": 14 }""";
            const string server = """{ "editor.tabSize": 4 }""";
            File.WriteAllText(vsCodeSettingsPaths[0], desktop);
            File.WriteAllText(vsCodeSettingsPaths[1], server);

            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner: new FakeProcessRunner(),
                interactiveConsole: new FakeInteractiveConsole(canPrompt: false));

            string failurePath = failExtensionWrite ? extensionPath : vsCodeSettingsPaths[1];
            FailOnPathWriter fault = new(failurePath, () =>
            {
                if (failExtensionWrite)
                {
                    Assert.True(File.Exists(installedBinaryPath));
                    Assert.True(File.Exists(managedHookFilePath));
                    return;
                }

                JsonObject current = ReadSettings(vsCodeSettingsPaths[0]);
                string location = HomeRelativeLocation(managedHookFilePath);
                Assert.True(current["chat.hookFilesLocations"]![location]!.GetValue<bool>());
            });
            using IDisposable _ = AtomicTextFileWriter.UseWriterForTesting(fault);

            int exitCode = await service.InstallAsync(
                new InstallCommandOptions
                {
                    BinaryPath = new FileInfo(CreatePublishedBinary(publishDirectory)),
                    TelegramBotToken = "bot-token",
                    TelegramChatId = "chat-id",
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(copilotCliHookFilePath),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                },
                CancellationToken.None);

            Assert.Equal(1, exitCode);
            Assert.True(fault.Failed);
            Assert.Equal(desktop, File.ReadAllText(vsCodeSettingsPaths[0]));
            Assert.Equal(server, File.ReadAllText(vsCodeSettingsPaths[1]));
            Assert.False(File.Exists(managedHookFilePath));
            Assert.False(File.Exists(copilotCliHookFilePath));
            Assert.False(File.Exists(extensionPath));
            Assert.False(File.Exists(installedBinaryPath));
        }
        finally
        {
            installRoot.Delete(recursive: true);
            publishDirectory.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task FailedUpgradePreservesExistingManagedInstallation()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        DirectoryInfo publishDirectory = Directory.CreateTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string copilotCliHookFilePath = CreateCopilotCliHookFilePath(installRoot);
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);
        string publishedBinaryPath = CreatePublishedBinary(publishDirectory);
        string installedBinaryPath = Path.Combine(
            installRoot.FullName,
            AppPaths.GetManagedExecutableName());
        string extensionFilePath = AppPaths.GetCopilotCliExtensionFilePath(
            copilotCliHookFilePath);

        try
        {
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner: new FakeProcessRunner(),
                interactiveConsole: new FakeInteractiveConsole(canPrompt: false));
            InstallCommandOptions options = new()
            {
                BinaryPath = new FileInfo(publishedBinaryPath),
                TelegramBotToken = "bot-token",
                TelegramChatId = "chat-id",
                InstallRoot = installRoot,
                ManagedHookFilePath = new FileInfo(managedHookFilePath),
                CopilotCliHookFilePath = new FileInfo(copilotCliHookFilePath),
                VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
            };

            int initialExitCode = await service.InstallAsync(
                options,
                CancellationToken.None);
            File.WriteAllText(publishedBinaryPath, "updated-native-aot-placeholder");

            FailOnPathWriter fault = new(extensionFilePath);
            using IDisposable _ = AtomicTextFileWriter.UseWriterForTesting(fault);
            int upgradeExitCode = await service.InstallAsync(
                options,
                CancellationToken.None);

            Assert.Equal(0, initialExitCode);
            Assert.Equal(1, upgradeExitCode);
            Assert.True(fault.Failed);
            Assert.True(File.Exists(installedBinaryPath));
            Assert.True(
                UserHookConfigurationManager.IsManagedHookFileInstalled(
                    managedHookFilePath));
            Assert.True(
                CopilotCliExtensionManager.IsInstalled(
                    extensionFilePath,
                    installedBinaryPath));
            Assert.All(
                vsCodeSettingsPaths,
                settingsPath => Assert.True(
                    VsCodeSettingsManager.IsHookFileRegistered(
                        settingsPath,
                        managedHookFilePath)));
        }
        finally
        {
            installRoot.Delete(recursive: true);
            publishDirectory.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task InstallAndHealthAsyncIgnoreNonApplicableVsCodeSettingsTargets()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        DirectoryInfo publishDirectory = Directory.CreateTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);
        VsCodeSettingsTarget[] settingsTargets = CreateVsCodeSettingsTargets(
            vsCodeSettingsPaths,
            serverApplicable: false);

        try
        {
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner: new FakeProcessRunner(),
                interactiveConsole: new FakeInteractiveConsole(canPrompt: false));

            int installExitCode = await service.InstallAsync(
                new InstallCommandOptions
                {
                    BinaryPath = new FileInfo(CreatePublishedBinary(publishDirectory)),
                    TelegramBotToken = "bot-token",
                    TelegramChatId = "chat-id",
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(
                        CreateCopilotCliHookFilePath(installRoot)),
                    VsCodeSettingsTargets = settingsTargets,
                    SkipSecretPrompt = true,
                },
                CancellationToken.None);

            int healthExitCode = await service.HealthAsync(
                new UserPathOverrides
                {
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(
                        CreateCopilotCliHookFilePath(installRoot)),
                    VsCodeSettingsTargets = settingsTargets,
                },
                CancellationToken.None);

            Assert.Equal(0, installExitCode);
            Assert.Equal(0, healthExitCode);
            Assert.True(
                VsCodeSettingsManager.IsHookFileRegistered(
                    vsCodeSettingsPaths[0],
                    managedHookFilePath));
            Assert.False(File.Exists(vsCodeSettingsPaths[1]));
        }
        finally
        {
            installRoot.Delete(recursive: true);
            publishDirectory.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task InstallAsyncFailsBeforeSideEffectsWhenSettingsRegistrationCannotBePlanned()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        DirectoryInfo publishDirectory = Directory.CreateTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);

        try
        {
            File.WriteAllText(vsCodeSettingsPaths[1], "{ invalid json");
            FakeProcessRunner processRunner = new();
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                new FakeInteractiveConsole(canPrompt: false));

            int exitCode = await service.InstallAsync(
                new InstallCommandOptions
                {
                    BinaryPath = new FileInfo(CreatePublishedBinary(publishDirectory)),
                    TelegramBotToken = "bot-token",
                    TelegramChatId = "chat-id",
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(
                        CreateCopilotCliHookFilePath(installRoot)),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                },
                CancellationToken.None);

            Assert.Equal(1, exitCode);
            Assert.False(
                File.Exists(
                    Path.Combine(
                        installRoot.FullName,
                        AppPaths.GetManagedExecutableName())));
            Assert.False(File.Exists(managedHookFilePath));
            Assert.False(File.Exists(CreateCopilotCliHookFilePath(installRoot)));
            Assert.Null(processRunner.GetSecret(AppPaths.GetTelegramBotTokenSecretPath()));
            Assert.Null(processRunner.GetSecret(AppPaths.GetTelegramChatIdSecretPath()));
        }
        finally
        {
            installRoot.Delete(recursive: true);
            publishDirectory.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task InstallAsyncPreservesBinaryWhenVsCodeManagedHookCleanupReturnsNotApplied()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        DirectoryInfo publishDirectory = Directory.CreateTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string copilotCliHookFilePath = CreateCopilotCliHookFilePath(installRoot);
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);
        string installedBinaryPath = Path.Combine(
            installRoot.FullName,
            AppPaths.GetManagedExecutableName());

        try
        {
            string unparsableManagedHookFileContent = $$"""
                { "command": "\"{{installedBinaryPath}}\" hook session-start"
                """;
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner: new FakeProcessRunner(),
                interactiveConsole: new FakeInteractiveConsole(canPrompt: false));

            FailOnPathWriter fault = new(vsCodeSettingsPaths[1], () =>
                File.WriteAllText(managedHookFilePath, unparsableManagedHookFileContent));
            using IDisposable _ = AtomicTextFileWriter.UseWriterForTesting(fault);

            int exitCode = await service.InstallAsync(
                new InstallCommandOptions
                {
                    BinaryPath = new FileInfo(CreatePublishedBinary(publishDirectory)),
                    TelegramBotToken = "bot-token",
                    TelegramChatId = "chat-id",
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(copilotCliHookFilePath),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                },
                CancellationToken.None);

            Assert.Equal(1, exitCode);
            Assert.True(fault.Failed);
            Assert.True(File.Exists(installedBinaryPath));
            Assert.Equal("native-aot-placeholder", File.ReadAllText(installedBinaryPath));
            Assert.Equal(
                unparsableManagedHookFileContent,
                await File.ReadAllTextAsync(managedHookFilePath, CancellationToken.None));
            Assert.False(File.Exists(copilotCliHookFilePath));
            Assert.All(
                vsCodeSettingsPaths,
                settingsPath => Assert.False(
                    VsCodeSettingsManager.IsHookFileRegistered(
                        settingsPath,
                        managedHookFilePath)));
        }
        finally
        {
            installRoot.Delete(recursive: true);
            publishDirectory.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task InstallAsyncRejectsIdenticalHookFilePathsBeforeSideEffects()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        DirectoryInfo publishDirectory = Directory.CreateTempSubdirectory();
        string sharedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);

        try
        {
            FakeProcessRunner processRunner = new();
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                new FakeInteractiveConsole(canPrompt: false));

            int exitCode = await service.InstallAsync(
                new InstallCommandOptions
                {
                    BinaryPath = new FileInfo(CreatePublishedBinary(publishDirectory)),
                    TelegramBotToken = "bot-token",
                    TelegramChatId = "chat-id",
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(sharedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(sharedHookFilePath),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                },
                CancellationToken.None);

            Assert.Equal(1, exitCode);
            Assert.False(
                File.Exists(
                    Path.Combine(
                        installRoot.FullName,
                        AppPaths.GetManagedExecutableName())));
            Assert.False(File.Exists(sharedHookFilePath));
            Assert.Null(processRunner.GetSecret(AppPaths.GetTelegramBotTokenSecretPath()));
            Assert.Null(processRunner.GetSecret(AppPaths.GetTelegramChatIdSecretPath()));
            Assert.All(
                vsCodeSettingsPaths,
                settingsPath => Assert.False(File.Exists(settingsPath)));
        }
        finally
        {
            installRoot.Delete(recursive: true);
            publishDirectory.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task InstallAsyncRejectsCopilotCliHookPathMatchingBinaryBeforeSideEffects()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        DirectoryInfo publishDirectory = Directory.CreateTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string installedBinaryPath = Path.Combine(
            installRoot.FullName,
            AppPaths.GetManagedExecutableName());
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);

        try
        {
            FakeProcessRunner processRunner = new();
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                new FakeInteractiveConsole(canPrompt: false));

            int exitCode = await service.InstallAsync(
                new InstallCommandOptions
                {
                    BinaryPath = new FileInfo(CreatePublishedBinary(publishDirectory)),
                    TelegramBotToken = "bot-token",
                    TelegramChatId = "chat-id",
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(installedBinaryPath),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                },
                CancellationToken.None);

            Assert.Equal(1, exitCode);
            Assert.False(File.Exists(installedBinaryPath));
            Assert.False(File.Exists(managedHookFilePath));
            Assert.Null(processRunner.GetSecret(AppPaths.GetTelegramBotTokenSecretPath()));
            Assert.Null(processRunner.GetSecret(AppPaths.GetTelegramChatIdSecretPath()));
            Assert.All(
                vsCodeSettingsPaths,
                settingsPath => Assert.False(File.Exists(settingsPath)));
        }
        finally
        {
            installRoot.Delete(recursive: true);
            publishDirectory.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task InstallAsyncRejectsSymlinkedFutureArtifactPathCollisionBeforeSideEffects()
    {
        if (!OperatingSystem.IsLinux())
        {
            return;
        }

        DirectoryInfo container = CreateHomeScopedTempSubdirectory();
        DirectoryInfo publishDirectory = Directory.CreateTempSubdirectory();
        DirectoryInfo installRoot = Directory.CreateDirectory(
            Path.Combine(container.FullName, "real-install"));
        string installRootAlias = Path.Combine(container.FullName, "install-alias");
        string installedBinaryPath = Path.Combine(
            installRoot.FullName,
            AppPaths.GetManagedExecutableName());
        string aliasedManagedHookFilePath = Path.Combine(
            installRootAlias,
            AppPaths.GetManagedExecutableName());
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);

        try
        {
            Directory.CreateSymbolicLink(installRootAlias, installRoot.FullName);
            FakeProcessRunner processRunner = new();
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                new FakeInteractiveConsole(canPrompt: false));

            int exitCode = await service.InstallAsync(
                new InstallCommandOptions
                {
                    BinaryPath = new FileInfo(CreatePublishedBinary(publishDirectory)),
                    TelegramBotToken = "bot-token",
                    TelegramChatId = "chat-id",
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(aliasedManagedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(
                        CreateCopilotCliHookFilePath(installRoot)),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                },
                CancellationToken.None);

            Assert.Equal(1, exitCode);
            Assert.False(File.Exists(installedBinaryPath));
            Assert.False(File.Exists(aliasedManagedHookFilePath));
            Assert.Null(processRunner.GetSecret(AppPaths.GetTelegramBotTokenSecretPath()));
            Assert.Null(processRunner.GetSecret(AppPaths.GetTelegramChatIdSecretPath()));
            Assert.All(
                vsCodeSettingsPaths,
                settingsPath => Assert.False(File.Exists(settingsPath)));
        }
        finally
        {
            container.Delete(recursive: true);
            publishDirectory.Delete(recursive: true);
        }
    }

    [Theory]
    [InlineData("hook", ".pdb")]
    [InlineData("settings", ".dbg")]
    public async Task InstallAsyncRejectsManagedPathMatchingInstalledCompanionBeforeSideEffects(
        string conflictingArtifact,
        string companionExtension)
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        DirectoryInfo publishDirectory = Directory.CreateTempSubdirectory();
        string installedBinaryPath = Path.Combine(
            installRoot.FullName,
            AppPaths.GetManagedExecutableName());
        string companionPath = Path.ChangeExtension(installedBinaryPath, companionExtension);
        string managedHookFilePath = string.Equals(
            conflictingArtifact,
            "hook",
            StringComparison.Ordinal)
                ? companionPath
                : Path.Combine(installRoot.FullName, AppConstants.ManagedHookFileName);
        string[] vsCodeSettingsPaths = string.Equals(
            conflictingArtifact,
            "settings",
            StringComparison.Ordinal)
                ?
                [
                    companionPath,
                    Path.Combine(installRoot.FullName, "vscode-server-machine-settings.json"),
                ]
                : CreateVsCodeSettingsPaths(installRoot);

        try
        {
            FakeProcessRunner processRunner = new();
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                new FakeInteractiveConsole(canPrompt: false));

            int exitCode = await service.InstallAsync(
                new InstallCommandOptions
                {
                    BinaryPath = new FileInfo(CreatePublishedBinary(publishDirectory)),
                    TelegramBotToken = "bot-token",
                    TelegramChatId = "chat-id",
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(
                        CreateCopilotCliHookFilePath(installRoot)),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                },
                CancellationToken.None);

            Assert.Equal(1, exitCode);
            Assert.False(File.Exists(installedBinaryPath));
            Assert.False(File.Exists(companionPath));
            Assert.Null(processRunner.GetSecret(AppPaths.GetTelegramBotTokenSecretPath()));
            Assert.Null(processRunner.GetSecret(AppPaths.GetTelegramChatIdSecretPath()));
            Assert.All(
                vsCodeSettingsPaths,
                settingsPath => Assert.False(File.Exists(settingsPath)));
        }
        finally
        {
            installRoot.Delete(recursive: true);
            publishDirectory.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task InstallAsyncRejectsSourceCompanionAliasToManagedCompanionBeforeSideEffects()
    {
        if (!OperatingSystem.IsLinux())
        {
            return;
        }

        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        DirectoryInfo publishDirectory = CreateHomeScopedTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string installedBinaryPath = Path.Combine(
            installRoot.FullName,
            AppPaths.GetManagedExecutableName());
        string installedPdbPath = Path.ChangeExtension(installedBinaryPath, ".pdb");
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);

        try
        {
            string sourceBinaryPath = CreatePublishedBinary(publishDirectory);
            string sourcePdbPath = Path.ChangeExtension(sourceBinaryPath, ".pdb");
            File.WriteAllText(installedPdbPath, "existing-managed-pdb");
            File.CreateSymbolicLink(sourcePdbPath, installedPdbPath);

            FakeProcessRunner processRunner = new();
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                new FakeInteractiveConsole(canPrompt: false));

            int exitCode = await service.InstallAsync(
                new InstallCommandOptions
                {
                    BinaryPath = new FileInfo(sourceBinaryPath),
                    TelegramBotToken = "bot-token",
                    TelegramChatId = "chat-id",
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(
                        CreateCopilotCliHookFilePath(installRoot)),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                },
                CancellationToken.None);

            Assert.Equal(1, exitCode);
            Assert.False(File.Exists(installedBinaryPath));
            Assert.Equal("existing-managed-pdb", File.ReadAllText(installedPdbPath));
            Assert.False(File.Exists(managedHookFilePath));
            Assert.Null(processRunner.GetSecret(AppPaths.GetTelegramBotTokenSecretPath()));
            Assert.Null(processRunner.GetSecret(AppPaths.GetTelegramChatIdSecretPath()));
            Assert.All(
                vsCodeSettingsPaths,
                settingsPath => Assert.False(File.Exists(settingsPath)));
        }
        finally
        {
            installRoot.Delete(recursive: true);
            publishDirectory.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task InstallAsyncRejectsManagedHookPathMatchingVsCodeSettingsBeforeSideEffects()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        DirectoryInfo publishDirectory = Directory.CreateTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string[] vsCodeSettingsPaths =
        [
            managedHookFilePath,
            Path.Combine(installRoot.FullName, "vscode-server-machine-settings.json"),
        ];

        try
        {
            FakeProcessRunner processRunner = new();
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                new FakeInteractiveConsole(canPrompt: false));

            int exitCode = await service.InstallAsync(
                new InstallCommandOptions
                {
                    BinaryPath = new FileInfo(CreatePublishedBinary(publishDirectory)),
                    TelegramBotToken = "bot-token",
                    TelegramChatId = "chat-id",
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(
                        CreateCopilotCliHookFilePath(installRoot)),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                },
                CancellationToken.None);

            Assert.Equal(1, exitCode);
            Assert.False(
                File.Exists(
                    Path.Combine(
                        installRoot.FullName,
                        AppPaths.GetManagedExecutableName())));
            Assert.False(File.Exists(managedHookFilePath));
            Assert.Null(processRunner.GetSecret(AppPaths.GetTelegramBotTokenSecretPath()));
            Assert.Null(processRunner.GetSecret(AppPaths.GetTelegramChatIdSecretPath()));
            Assert.All(
                vsCodeSettingsPaths,
                settingsPath => Assert.False(File.Exists(settingsPath)));
        }
        finally
        {
            installRoot.Delete(recursive: true);
            publishDirectory.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task InstallAsyncRejectsSourceBinaryPathMatchingInstalledBinaryBeforeSideEffects()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string sourceBinaryPath = CreatePublishedBinary(installRoot);
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);

        try
        {
            FakeProcessRunner processRunner = new();
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                new FakeInteractiveConsole(canPrompt: false));

            int exitCode = await service.InstallAsync(
                new InstallCommandOptions
                {
                    BinaryPath = new FileInfo(sourceBinaryPath),
                    TelegramBotToken = "bot-token",
                    TelegramChatId = "chat-id",
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(
                        CreateCopilotCliHookFilePath(installRoot)),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                },
                CancellationToken.None);

            Assert.Equal(1, exitCode);
            Assert.True(File.Exists(sourceBinaryPath));
            Assert.Equal("native-aot-placeholder", File.ReadAllText(sourceBinaryPath));
            Assert.False(File.Exists(managedHookFilePath));
            Assert.Null(processRunner.GetSecret(AppPaths.GetTelegramBotTokenSecretPath()));
            Assert.Null(processRunner.GetSecret(AppPaths.GetTelegramChatIdSecretPath()));
            Assert.All(
                vsCodeSettingsPaths,
                settingsPath => Assert.False(File.Exists(settingsPath)));
        }
        finally
        {
            installRoot.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task UninstallAsyncRejectsIdenticalHookFilePathsBeforeSideEffects()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        string sharedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);
        string installedBinaryPath = Path.Combine(
            installRoot.FullName,
            AppPaths.GetManagedExecutableName());

        try
        {
            File.WriteAllText(installedBinaryPath, "installed-binary");
            ConfigurationApplyResult hookFileResult =
                UserHookConfigurationManager.InstallManagedHookFile(
                    sharedHookFilePath,
                    $"\"{installedBinaryPath}\" hook session-start",
                    $"\"{installedBinaryPath}\" hook user-prompt-submit",
                    $"\"{installedBinaryPath}\" hook pre-tool-use",
                    $"\"{installedBinaryPath}\" hook stop",
                    "2026-03-14T00:00:00.0000000Z");
            Assert.True(hookFileResult.Applied);

            foreach (string settingsPath in vsCodeSettingsPaths)
            {
                ConfigurationApplyResult settingsResult = VsCodeSettingsManager.RegisterHookFile(
                    settingsPath,
                    sharedHookFilePath,
                    "2026-03-14T00:00:00.0000000Z");
                Assert.True(settingsResult.Applied);
            }

            string originalHookFileContent = await File.ReadAllTextAsync(
                sharedHookFilePath,
                CancellationToken.None);
            string[] originalSettingsContents =
                [.. vsCodeSettingsPaths.Select(File.ReadAllText)];
            FakeProcessRunner processRunner = new();
            processRunner.SeedSecret(AppPaths.GetTelegramBotTokenSecretPath(), "bot-token");
            processRunner.SeedSecret(AppPaths.GetTelegramChatIdSecretPath(), "chat-id");
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                new FakeInteractiveConsole(canPrompt: false));

            int exitCode = await service.UninstallAsync(
                new UninstallCommandOptions
                {
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(sharedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(sharedHookFilePath),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                    RemoveSecrets = true,
                },
                CancellationToken.None);

            Assert.Equal(1, exitCode);
            Assert.True(File.Exists(sharedHookFilePath));
            Assert.Equal(
                originalHookFileContent,
                await File.ReadAllTextAsync(sharedHookFilePath, CancellationToken.None));
            Assert.True(
                UserHookConfigurationManager.IsManagedHookFileInstalled(sharedHookFilePath));
            Assert.True(File.Exists(installedBinaryPath));
            Assert.Equal("installed-binary", File.ReadAllText(installedBinaryPath));
            Assert.All(
                vsCodeSettingsPaths,
                settingsPath => Assert.True(
                    VsCodeSettingsManager.IsHookFileRegistered(
                        settingsPath,
                        sharedHookFilePath)));
            Assert.Equal(originalSettingsContents[0], File.ReadAllText(vsCodeSettingsPaths[0]));
            Assert.Equal(originalSettingsContents[1], File.ReadAllText(vsCodeSettingsPaths[1]));
            Assert.Equal(
                "bot-token",
                processRunner.GetSecret(AppPaths.GetTelegramBotTokenSecretPath()));
            Assert.Equal(
                "chat-id",
                processRunner.GetSecret(AppPaths.GetTelegramChatIdSecretPath()));
        }
        finally
        {
            installRoot.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task UninstallAsyncRejectsInapplicableSettingsPathCollisionBeforeSideEffects()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string copilotCliHookFilePath = CreateCopilotCliHookFilePath(installRoot);
        string installedBinaryPath = Path.Combine(
            installRoot.FullName,
            AppPaths.GetManagedExecutableName());
        string[] vsCodeSettingsPaths =
        [
            Path.Combine(installRoot.FullName, "vscode-user-settings.json"),
            managedHookFilePath,
        ];

        try
        {
            File.WriteAllText(installedBinaryPath, "installed-binary");
            ConfigurationApplyResult hookFileResult =
                UserHookConfigurationManager.InstallManagedHookFile(
                    managedHookFilePath,
                    $"\"{installedBinaryPath}\" hook session-start",
                    $"\"{installedBinaryPath}\" hook user-prompt-submit",
                    $"\"{installedBinaryPath}\" hook pre-tool-use",
                    $"\"{installedBinaryPath}\" hook stop",
                    "2026-03-14T00:00:00.0000000Z");
            Assert.True(hookFileResult.Applied);
            ConfigurationApplyResult copilotCliHookFileResult =
                UserHookConfigurationManager.InstallManagedCopilotCliHookFile(
                    copilotCliHookFilePath,
                    $"\"{installedBinaryPath}\" hook session-start",
                    $"\"{installedBinaryPath}\" hook user-prompt-submit",
                    $"\"{installedBinaryPath}\" hook stop",
                    "2026-03-14T00:00:00.0000000Z");
            Assert.True(copilotCliHookFileResult.Applied);

            FakeProcessRunner processRunner = new();
            processRunner.SeedSecret(AppPaths.GetTelegramBotTokenSecretPath(), "bot-token");
            processRunner.SeedSecret(AppPaths.GetTelegramChatIdSecretPath(), "chat-id");
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                new FakeInteractiveConsole(canPrompt: false));

            int exitCode = await service.UninstallAsync(
                new UninstallCommandOptions
                {
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(copilotCliHookFilePath),
                    VsCodeSettingsTargets = CreateVsCodeSettingsTargets(
                        vsCodeSettingsPaths,
                        serverApplicable: false),
                    RemoveSecrets = true,
                },
                CancellationToken.None);

            Assert.Equal(1, exitCode);
            Assert.True(File.Exists(copilotCliHookFilePath));
            Assert.True(File.Exists(installedBinaryPath));
            Assert.True(File.Exists(managedHookFilePath));
            Assert.Equal(
                "bot-token",
                processRunner.GetSecret(AppPaths.GetTelegramBotTokenSecretPath()));
            Assert.Equal(
                "chat-id",
                processRunner.GetSecret(AppPaths.GetTelegramChatIdSecretPath()));
        }
        finally
        {
            installRoot.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task UninstallAsyncRejectsCopilotCliHookPathMatchingBinaryBeforeSideEffects()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string installedBinaryPath = Path.Combine(
            installRoot.FullName,
            AppPaths.GetManagedExecutableName());
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);

        try
        {
            File.WriteAllText(installedBinaryPath, "installed-binary");
            FakeProcessRunner processRunner = new();
            processRunner.SeedSecret(AppPaths.GetTelegramBotTokenSecretPath(), "bot-token");
            processRunner.SeedSecret(AppPaths.GetTelegramChatIdSecretPath(), "chat-id");
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                new FakeInteractiveConsole(canPrompt: false));

            int exitCode = await service.UninstallAsync(
                new UninstallCommandOptions
                {
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(installedBinaryPath),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                    RemoveSecrets = true,
                },
                CancellationToken.None);

            Assert.Equal(1, exitCode);
            Assert.True(File.Exists(installedBinaryPath));
            Assert.Equal("installed-binary", File.ReadAllText(installedBinaryPath));
            Assert.Equal(
                "bot-token",
                processRunner.GetSecret(AppPaths.GetTelegramBotTokenSecretPath()));
            Assert.Equal(
                "chat-id",
                processRunner.GetSecret(AppPaths.GetTelegramChatIdSecretPath()));
        }
        finally
        {
            installRoot.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task UninstallAsyncPreservesLocalFilesOnSettingsFailureAndCanBeRetried()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        DirectoryInfo publishDirectory = Directory.CreateTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);

        try
        {
            FakeProcessRunner processRunner = new();
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                new FakeInteractiveConsole(canPrompt: false));

            foreach (string target in vsCodeSettingsPaths)
            {
                await File.WriteAllTextAsync(target, """{"editor.tabSize":7}""");
            }

            int installExitCode = await service.InstallAsync(
                new InstallCommandOptions
                {
                    BinaryPath = new FileInfo(CreatePublishedBinary(publishDirectory)),
                    TelegramBotToken = "bot-token",
                    TelegramChatId = "chat-id",
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(
                        CreateCopilotCliHookFilePath(installRoot)),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                    SkipSecretPrompt = true,
                },
                CancellationToken.None);

            Assert.Equal(0, installExitCode);

            UninstallCommandOptions uninstall = new()
            {
                InstallRoot = installRoot,
                ManagedHookFilePath = new FileInfo(managedHookFilePath),
                CopilotCliHookFilePath = new FileInfo(CreateCopilotCliHookFilePath(installRoot)),
                VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                RemoveSecrets = true,
            };
            FailOnPathWriter fault = new(vsCodeSettingsPaths[1], () =>
            {
                JsonObject current = ReadSettings(vsCodeSettingsPaths[0]);
                string location = HomeRelativeLocation(managedHookFilePath);
                Assert.Null(current["chat.hookFilesLocations"]?[location]);
            });
            using (AtomicTextFileWriter.UseWriterForTesting(fault))
            {
                Assert.Equal(1, await service.UninstallAsync(uninstall, CancellationToken.None));
            }

            Assert.True(fault.Failed);
            Assert.True(
                File.Exists(
                    Path.Combine(
                        installRoot.FullName,
                        AppPaths.GetManagedExecutableName())));
            Assert.True(File.Exists(managedHookFilePath));
            Assert.False(File.Exists(CreateCopilotCliHookFilePath(installRoot)));
            Assert.True(
                VsCodeSettingsManager.IsHookFileRegistered(
                    vsCodeSettingsPaths[0],
                    managedHookFilePath));
            Assert.True(
                VsCodeSettingsManager.IsHookFileRegistered(
                    vsCodeSettingsPaths[1],
                    managedHookFilePath));
            Assert.Equal(
                "bot-token",
                processRunner.GetSecret(AppPaths.GetTelegramBotTokenSecretPath()));
            Assert.Equal(
                "chat-id",
                processRunner.GetSecret(AppPaths.GetTelegramChatIdSecretPath()));

            Assert.Equal(0, await service.UninstallAsync(uninstall, CancellationToken.None));
            Assert.False(File.Exists(managedHookFilePath));
            Assert.False(File.Exists(Path.Combine(
                installRoot.FullName,
                AppPaths.GetManagedExecutableName())));
            Assert.False(File.Exists(AppPaths.GetCopilotCliExtensionFilePath(
                CreateCopilotCliHookFilePath(installRoot))));
            foreach (string target in vsCodeSettingsPaths)
            {
                Assert.False(VsCodeSettingsManager.IsHookFileRegistered(
                    target, managedHookFilePath));
                using JsonDocument settings = JsonDocument.Parse(
                    await File.ReadAllTextAsync(target));
                Assert.Equal(7, settings.RootElement.GetProperty("editor.tabSize").GetInt32());
            }
        }
        finally
        {
            installRoot.Delete(recursive: true);
            publishDirectory.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task UninstallAsyncPreservesBinaryAndSecretsWhenManagedHookFileCannotBeParsed()
    {
        DirectoryInfo installRoot = CreateHomeScopedTempSubdirectory();
        string managedHookFilePath = Path.Combine(
            installRoot.FullName,
            AppConstants.ManagedHookFileName);
        string copilotCliHookFilePath = CreateCopilotCliHookFilePath(installRoot);
        string[] vsCodeSettingsPaths = CreateVsCodeSettingsPaths(installRoot);
        string installedBinaryPath = Path.Combine(
            installRoot.FullName,
            AppPaths.GetManagedExecutableName());

        try
        {
            File.WriteAllText(installedBinaryPath, "installed-binary");
            File.WriteAllText(managedHookFilePath, "{ invalid json");
            ConfigurationApplyResult copilotCliHookFileResult =
                UserHookConfigurationManager.InstallManagedCopilotCliHookFile(
                    copilotCliHookFilePath,
                    $"\"{installedBinaryPath}\" hook session-start",
                    $"\"{installedBinaryPath}\" hook user-prompt-submit",
                    $"\"{installedBinaryPath}\" hook stop",
                    "2026-03-14T00:00:00.0000000Z");
            Assert.True(copilotCliHookFileResult.Applied);

            foreach (string settingsPath in vsCodeSettingsPaths)
            {
                ConfigurationApplyResult settingsResult = VsCodeSettingsManager.RegisterHookFile(
                    settingsPath,
                    managedHookFilePath,
                    "2026-03-14T00:00:00.0000000Z");
                Assert.True(settingsResult.Applied);
            }

            FakeProcessRunner processRunner = new();
            processRunner.SeedSecret(AppPaths.GetTelegramBotTokenSecretPath(), "bot-token");
            processRunner.SeedSecret(AppPaths.GetTelegramChatIdSecretPath(), "chat-id");
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                new FakeInteractiveConsole(canPrompt: false));

            int uninstallExitCode = await service.UninstallAsync(
                new UninstallCommandOptions
                {
                    InstallRoot = installRoot,
                    ManagedHookFilePath = new FileInfo(managedHookFilePath),
                    CopilotCliHookFilePath = new FileInfo(copilotCliHookFilePath),
                    VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(vsCodeSettingsPaths),
                    RemoveSecrets = true,
                },
                CancellationToken.None);

            Assert.Equal(1, uninstallExitCode);
            Assert.True(File.Exists(installedBinaryPath));
            Assert.Equal("installed-binary", File.ReadAllText(installedBinaryPath));
            Assert.Equal("{ invalid json", File.ReadAllText(managedHookFilePath));
            Assert.False(File.Exists(copilotCliHookFilePath));
            Assert.All(
                vsCodeSettingsPaths,
                settingsPath => Assert.False(
                    VsCodeSettingsManager.IsHookFileRegistered(
                        settingsPath,
                        managedHookFilePath)));
            Assert.Equal(
                "bot-token",
                processRunner.GetSecret(AppPaths.GetTelegramBotTokenSecretPath()));
            Assert.Equal(
                "chat-id",
                processRunner.GetSecret(AppPaths.GetTelegramChatIdSecretPath()));
        }
        finally
        {
            installRoot.Delete(recursive: true);
        }
    }

    [Fact]
    public async Task SecretAsyncSupportsSetAndReadModes()
    {
        DirectoryInfo installRoot = Directory.CreateTempSubdirectory();

        try
        {
            FakeProcessRunner processRunner = new();
            UserCommandService service = CreateUserCommandService(
                new RecordingHttpMessageHandler(),
                loggerFactory: null,
                new SessionLogFileContext(),
                processRunner,
                new FakeInteractiveConsole(canPrompt: false));

            int setExitCode = await service.SecretAsync(
                new SecretCommandOptions
                {
                    TelegramBotToken = "set-token",
                    TelegramChatId = "set-chat-id",
                    InstallRoot = installRoot,
                },
                CancellationToken.None);

            int readExitCode = await service.SecretAsync(
                new SecretCommandOptions
                {
                    InstallRoot = installRoot,
                },
                CancellationToken.None);

            Assert.Equal(0, setExitCode);
            Assert.Equal(0, readExitCode);
            Assert.Equal(
                "set-token",
                processRunner.GetSecret(AppPaths.GetTelegramBotTokenSecretPath()));
            Assert.Equal(
                "set-chat-id",
                processRunner.GetSecret(AppPaths.GetTelegramChatIdSecretPath()));
        }
        finally
        {
            installRoot.Delete(recursive: true);
        }
    }

    private static UserCommandService CreateUserCommandService(
        RecordingHttpMessageHandler handler,
        ILoggerFactory? loggerFactory,
        SessionLogFileContext logContext,
        IProcessRunner? processRunner = null,
        IInteractiveConsole? interactiveConsole = null)
    {
        HttpClient httpClient = new(handler)
        {
            BaseAddress = new Uri("https://api.telegram.org/"),
        };

        IProcessRunner effectiveProcessRunner = processRunner
            ?? new NoExternalToolsProcessRunner();
        IInteractiveConsole effectiveInteractiveConsole = interactiveConsole
            ?? new SystemInteractiveConsole();
        TelegramCredentialProvider credentialProvider = new(
            effectiveProcessRunner,
            effectiveInteractiveConsole,
            CreateLogger<TelegramCredentialProvider>(loggerFactory));

        return new UserCommandService(
            new TelegramBotClient(httpClient, CreateLogger<TelegramBotClient>(loggerFactory)),
            credentialProvider,
            logContext,
            TimeProvider.System,
            CreateLogger<UserCommandService>(loggerFactory));
    }

    private static ILogger<T> CreateLogger<T>(ILoggerFactory? loggerFactory)
        => loggerFactory?.CreateLogger<T>() ?? NullLogger<T>.Instance;

    private static string CreatePublishedBinary(DirectoryInfo directory)
    {
        string binaryPath = Path.Combine(directory.FullName, AppPaths.GetManagedExecutableName());
        File.WriteAllText(binaryPath, "native-aot-placeholder");

        if (!OperatingSystem.IsWindows())
        {
            try
            {
                File.SetUnixFileMode(
                    binaryPath,
                    UnixFileMode.UserRead | UnixFileMode.UserWrite | UnixFileMode.UserExecute);
            }
            catch (PlatformNotSupportedException)
            {
            }
        }

        return binaryPath;
    }

    private static DirectoryInfo CreateHomeScopedTempSubdirectory()
    {
        string path = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),
            ".tmp",
            "hcoona-coding-agent-notifier-tests",
            Guid.NewGuid().ToString("n"));
        return Directory.CreateDirectory(path);
    }

    private static string[] CreateVsCodeSettingsPaths(DirectoryInfo installRoot)
    {
        return
        [
            Path.Combine(installRoot.FullName, "vscode-user-settings.json"),
            Path.Combine(installRoot.FullName, "vscode-server-machine-settings.json"),
        ];
    }

    private static string CreateCopilotCliHookFilePath(DirectoryInfo installRoot)
        => Path.Combine(
            installRoot.FullName,
            "copilot-home",
            "hooks",
            AppConstants.CopilotCliHookFileName);

    private static void TamperCopilotCliHookFile(string hookFilePath, string invalidEntryKind)
    {
        UserHookSettingsDocument document = JsonSerializer.Deserialize(
                File.ReadAllText(hookFilePath),
                AppJsonSerializerContext.Default.UserHookSettingsDocument)
            ?? throw new InvalidOperationException("Expected a valid hook settings document.");

        UserHookEntry sessionStartEntry = document.Hooks["SessionStart"][0];
        UserHookEntry userPromptSubmitEntry = document.Hooks["UserPromptSubmit"][0];
        UserHookEntry stopEntry = document.Hooks["Stop"][0];
        switch (invalidEntryKind)
        {
            case "wrong-command":
                userPromptSubmitEntry.Command = sessionStartEntry.Command;
                break;
            case "wrong-type":
                sessionStartEntry.Type = "shell";
                break;
            case "wrong-timeout":
                stopEntry.TimeoutSec = 10;
                break;
            case "wrong-event-env":
                userPromptSubmitEntry.Env[AppConstants.ManagedHookEventEnvironmentVariable] =
                    "SessionStart";
                break;
            case "missing-event-env":
                stopEntry.Env.Remove(AppConstants.ManagedHookEventEnvironmentVariable);
                break;
            default:
                throw new ArgumentOutOfRangeException(
                    nameof(invalidEntryKind),
                    invalidEntryKind,
                    "Unexpected invalid entry kind.");
        }

        File.WriteAllText(
            hookFilePath,
            JsonSerializer.Serialize(
                document,
                AppJsonSerializerContext.Default.UserHookSettingsDocument));
    }

    private static FileInfo[] CreateVsCodeSettingsOverrides(IEnumerable<string> settingsPaths)
        => [.. settingsPaths.Select(static settingsPath => new FileInfo(settingsPath))];

    private static string HomeRelativeLocation(string hookPath)
    {
        string home = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        return "~/" + Path.GetRelativePath(home, hookPath).Replace('\\', '/');
    }

    private static JsonObject ReadSettings(string path) =>
        JsonNode.Parse(File.ReadAllText(path), documentOptions: new JsonDocumentOptions
        {
            CommentHandling = JsonCommentHandling.Skip,
        })!.AsObject();

    private static Dictionary<string, string> ReadDirectoryFileContents(string directoryPath)
    {
        return Directory.EnumerateFiles(directoryPath, "*", SearchOption.AllDirectories)
            .OrderBy(static filePath => filePath, StringComparer.Ordinal)
            .ToDictionary(
                filePath => Path.GetRelativePath(directoryPath, filePath),
                File.ReadAllText,
                StringComparer.Ordinal);
    }

    private static VsCodeSettingsTarget[] CreateVsCodeSettingsTargets(
        string[] settingsPaths,
        bool serverApplicable)
    {
        return
        [
            new VsCodeSettingsTarget(
                settingsPaths[0],
                IsApplicable: true,
                DisplayName: "VS Code desktop user settings"),
            new VsCodeSettingsTarget(
                settingsPaths[1],
                IsApplicable: serverApplicable,
                DisplayName: "VS Code Server Machine settings",
                InapplicableReason: serverApplicable
                    ? null
                    : "No same-host VS Code Server installation was detected under "
                    + "'~/.vscode-server'."),
        ];
    }

    private sealed class FakeProcessRunner : IProcessRunner
    {
        private readonly Dictionary<string, string> secrets = new(StringComparer.Ordinal);

        public Task<ProcessExecutionResult> RunAsync(
            string fileName,
            IReadOnlyList<string> arguments,
            string? workingDirectory,
            string? standardInput,
            ProcessLogOptions? logOptions,
            CancellationToken cancellationToken)
        {
            if (!string.Equals(fileName, "gopass", StringComparison.Ordinal))
            {
                throw new InvalidOperationException($"Unexpected process '{fileName}'.");
            }

            if (arguments.Count == 1
                && string.Equals(arguments[0], "version", StringComparison.Ordinal))
            {
                return Task.FromResult(new ProcessExecutionResult(0, "gopass 1.0.0", string.Empty));
            }

            if (arguments.Count >= 2
                && string.Equals(arguments[0], "show", StringComparison.Ordinal))
            {
                string secretPath = arguments[1];
                return Task.FromResult(
                    secrets.TryGetValue(secretPath, out string? value)
                        ? new ProcessExecutionResult(0, value + Environment.NewLine, string.Empty)
                        : new ProcessExecutionResult(1, string.Empty, "secret not found"));
            }

            if (arguments.Count >= 4
                && string.Equals(arguments[0], "insert", StringComparison.Ordinal))
            {
                string secretPath = arguments[^1];
                secrets[secretPath] = (standardInput ?? string.Empty).TrimEnd('\r', '\n');
                return Task.FromResult(new ProcessExecutionResult(0, string.Empty, string.Empty));
            }

            if (arguments.Count >= 3
                && string.Equals(arguments[0], "rm", StringComparison.Ordinal))
            {
                secrets.Remove(arguments[^1]);
                return Task.FromResult(new ProcessExecutionResult(0, string.Empty, string.Empty));
            }

            throw new InvalidOperationException(
                $"Unexpected gopass invocation: {string.Join(' ', arguments)}");
        }

        public void SeedSecret(string secretPath, string value)
            => secrets[secretPath] = value;

        public string? GetSecret(string secretPath)
            => secrets.TryGetValue(secretPath, out string? value) ? value : null;
    }

    private sealed record InstallationSnapshot(
        bool Binary, bool Hook, bool Extension, bool Desktop, bool Server, bool Edit);

    private sealed class FailOnPathWriter(string failurePath, Action? beforeFailure = null)
        : ITextFileWriter
    {
        public bool Failed { get; private set; }

        public List<(string Path, bool ExistedBeforeWrite)> Writes { get; } = [];

        public void WriteAllText(string path, string content)
        {
            Writes.Add((path, File.Exists(path)));
            if (path == failurePath)
            {
                beforeFailure?.Invoke();
                Failed = true;
                throw new IOException("Simulated write failure.");
            }

            File.WriteAllText(path, content);
        }
    }

    private sealed class FakeInteractiveConsole(
        bool canPrompt,
        IEnumerable<bool>? confirmResponses = null) : IInteractiveConsole
    {
        private readonly Queue<bool> confirmQueue = new(confirmResponses ?? []);

        public bool CanPrompt { get; } = canPrompt;

        public List<string> ConfirmationPrompts { get; } = [];

        public List<string> SecretPrompts { get; } = [];

        public List<string> LinePrompts { get; } = [];

        public bool Confirm(string prompt, bool defaultAnswer)
        {
            ConfirmationPrompts.Add(prompt);
            return confirmQueue.Count > 0 ? confirmQueue.Dequeue() : defaultAnswer;
        }

        public string ReadSecret(string prompt)
        {
            SecretPrompts.Add(prompt);
            return string.Empty;
        }

        public string ReadLine(string prompt)
        {
            LinePrompts.Add(prompt);
            return string.Empty;
        }
    }
}
