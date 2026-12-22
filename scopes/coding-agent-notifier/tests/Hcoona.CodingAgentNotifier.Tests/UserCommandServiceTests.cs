using System.CommandLine;
using System.Text.Json;
using System.Text.Json.Nodes;
using Hcoona.CodingAgentNotifier.Commands;
using Hcoona.CodingAgentNotifier.Logging;
using Hcoona.CodingAgentNotifier.Notifications;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;
using Xunit.Abstractions;

namespace Hcoona.CodingAgentNotifier.Tests;

[Collection(TelegramEnvironmentTestGroup.Name)]
public sealed class UserCommandServiceTests
{
    private readonly ITestOutputHelper output;

    public UserCommandServiceTests(ITestOutputHelper output) => this.output = output;

    [Theory]
    [InlineData(false, false)]
    [InlineData(true, false)]
    [InlineData(false, true)]
    [InlineData(true, true)]
    public async Task DiagnosticUsesOnlyExplicitOverridesWithoutChangingTheInstallation(
        bool token, bool chat)
    {
        using TestInstallation files = new();
        Assert.Equal(0, await files.InstallAsync());
        string source = File.ReadAllText(files.Extension);
        Assert.DoesNotContain("stored-token", source, StringComparison.Ordinal);
        Assert.DoesNotContain("stored-chat", source, StringComparison.Ordinal);
        using var handler = new RecordingHttpMessageHandler();
        var service = CreateUserCommandService(
            handler, null, new SessionLogFileContext(), files.Secrets, files.Prompts);
        try
        {
            Environment.SetEnvironmentVariable("TG_BOT_TOKEN", token ? "override-token" : null);
            Environment.SetEnvironmentVariable("TG_CHAT_ID", chat ? "override-chat" : null);
            int exit = await service.TestNotificationAsync(
                new TestNotificationCommandOptions { InstallRoot = files.Root, Message = "A & B" },
                CancellationToken.None);
            Assert.Equal(0, exit);
            CapturedHttpRequest request = Assert.Single(handler.Requests);
            Assert.Equal(token ? "/botoverride-token/sendMessage" : "/botstored-token/sendMessage",
                request.RequestUri!.AbsolutePath);
            using var payload = JsonDocument.Parse(request.Body);
            Assert.Equal(chat ? "override-chat" : "stored-chat",
                payload.RootElement.GetProperty("chat_id").GetString());
            Assert.Contains("A &amp; B", payload.RootElement.GetProperty("text").GetString()!,
                StringComparison.Ordinal);
            files.AssertStoredCredentials();
            Assert.Equal(source, File.ReadAllText(files.Extension));
        }
        finally
        {
            // The nonparallel collection fixture rejects ambient overrides.
            Environment.SetEnvironmentVariable("TG_BOT_TOKEN", null);
            Environment.SetEnvironmentVariable("TG_CHAT_ID", null);
        }
    }

    [Fact]
    public void LocalCleanupPathsAreAcceptedOnlyByInstallAndUninstall()
    {
        using HttpClient client = new(new RecordingHttpMessageHandler());
        using ServiceProvider services = new ServiceCollection()
            .AddLogging()
            .AddSingleton(client)
            .AddSingleton(TimeProvider.System)
            .AddSingleton<SessionLogFileContext>()
            .AddSingleton<IProcessRunner>(new FakeProcessRunner())
            .AddSingleton<IInteractiveConsole>(new FakeInteractiveConsole(canPrompt: false))
            .AddSingleton<TelegramCredentialProvider>()
            .AddSingleton<TelegramBotClient>()
            .AddSingleton<GitRepositoryProbe>()
            .AddSingleton<CopilotCliNotificationService>()
            .AddSingleton<UserCommandService>()
            .BuildServiceProvider();
        RootCommand root = CliFactory.CreateRootCommand(services);

        Assert.DoesNotContain(root.Subcommands, command => command.Name == "hook");
        Assert.NotEmpty(root.Parse(["hook", "stop"]).Errors);
        var copilot = Assert.Single(root.Subcommands, command => command.Name == "copilot-cli");
        Assert.Contains(copilot.Subcommands, command => command.Name == "session-event");
        foreach (string option in new[] { "--vscode-settings-path", "--hook-file-path" })
        {
            Assert.Empty(root.Parse(["user", "install", option, "legacy.json"]).Errors);
            Assert.Empty(root.Parse(["user", "uninstall", option, "legacy.json"]).Errors);
            foreach (string verb in new[] { "health", "diagnose", "secret", "test-notification" })
            {
                Assert.Empty(root.Parse(["user", verb]).Errors);
                Assert.NotEmpty(root.Parse(["user", verb, option, "legacy.json"]).Errors);
            }
        }
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task FreshInstallIgnoresUnrelatedSettingsAndKeepsStoredCredentials(
        bool invalidDesktopSettings)
    {
        using TestInstallation files = new(prompt: true);
        const string invalid = "{ unfinished editor settings";
        if (invalidDesktopSettings)
        {
            File.WriteAllText(files.Desktop, invalid);
        }

        Assert.Equal(0, await files.InstallAsync());

        files.AssertCopilotInstalled();
        files.AssertStoredCredentials();
        Assert.Equal(
            [
                "Telegram bot token is already stored. Overwrite it?",
                "Telegram chat id is already stored. Overwrite it?",
            ],
            files.Prompts.ConfirmationPrompts);
        Assert.Empty(files.Prompts.SecretPrompts);
        Assert.Empty(files.Prompts.LinePrompts);
        Assert.False(File.Exists(files.Hook));
        Assert.False(File.Exists(files.Server));
        Assert.Equal(invalidDesktopSettings, File.Exists(files.Desktop));
        if (invalidDesktopSettings)
        {
            Assert.Equal(invalid, File.ReadAllText(files.Desktop));
        }
    }

    [Fact]
    public async Task UpgradeCleansLocalAndRetriesAfterSettingsFailure()
    {
        using TestInstallation files = new();
        files.SeedLegacyInstallation();
        Dictionary<string, InstallationSnapshot> trace = [];
        InstallationSnapshot before = Observe("BeforeUpgrade");
        Assert.Equal(new InstallationSnapshot(
            Binary: true, Legacy: true, Hook: true, Extension: true,
            Desktop: true, Server: true, Edit: false, Queue: true), before);

        InstallationSnapshot? atServerWrite = null;
        PathWriter fault = new(files.Server, () =>
        {
            atServerWrite = files.Snapshot();
            EditFontSize(files.Desktop, 18);
        });
        using (AtomicTextFileWriter.UseWriterForTesting(fault))
        {
            Assert.Equal(1, await files.InstallAsync());
        }

        Assert.True(fault.Intercepted);
        Assert.True(atServerWrite is { Desktop: false, Server: true, Legacy: true, Hook: true });
        Assert.Equal(before with { Desktop = false, Edit = true }, Observe("UpgradeFailed"));
        Assert.Equal(LegacyHookFiles.Local(files.Binary), File.ReadAllText(files.Hook));
        Assert.Equal(TestInstallation.PendingEvent, File.ReadAllText(files.Queue));

        Assert.Equal(0, await files.InstallAsync());
        InstallationSnapshot upgraded = Observe("Upgraded");
        Assert.Equal(new InstallationSnapshot(
            Binary: true, Legacy: false, Hook: false, Extension: true,
            Desktop: false, Server: false, Edit: true, Queue: true), upgraded);
        files.AssertCopilotInstalled();
        Assert.Equal(TestInstallation.PendingEvent, File.ReadAllText(files.Queue));

        Assert.Equal(0, await files.InstallAsync());
        Assert.Equal(upgraded, files.Snapshot());
        files.AssertCopilotInstalled();
        files.AssertStoredCredentials();
        Assert.Equal(TestInstallation.PendingEvent, File.ReadAllText(files.Queue));

        Assert.Equal(0, await files.UninstallAsync());
        Assert.Equal(upgraded with { Binary = false, Extension = false, Queue = false },
            Observe("Uninstalled"));
        output.WriteLine("InstallationTrace " + JsonSerializer.Serialize(
            trace, JsonSerializerOptions.Web));

        InstallationSnapshot Observe(string checkpoint)
        {
            files.AssertStoredCredentials();
            files.AssertEditorChoices();
            Assert.Equal("user data", File.ReadAllText(files.OtherSpoolFile));
            InstallationSnapshot snapshot = files.Snapshot();
            trace.Add(checkpoint, snapshot);
            return snapshot;
        }
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task UpgradeAndUninstallPreserveRegisteredUserHooks(bool sharedWithLocal)
    {
        using TestInstallation files = new();
        files.SeedLegacyInstallation();
        const string userHooks = """
            {
              "model": "user-choice",
              "hooks": {
                "Stop": [{
                  "type": "command", "command": "echo user", "timeout": null,
                  "env": {"HCOONA_CODING_AGENT_NOTIFIER": "0", "KEEP": "yes"},
                  "options": {"labels": ["one", "two"]}
                }],
                "Notification": [{"type": "command", "command": "echo notify"}]
              }
            }
            """;
        JsonNode original = JsonNode.Parse(userHooks)!;
        if (sharedWithLocal)
        {
            JsonNode managed = ReadObject(files.Hook)["hooks"]!;
            foreach ((string name, JsonNode? entries) in managed.AsObject())
            {
                JsonNode hooks = original["hooks"]!;
                hooks[name] ??= new JsonArray();
                hooks[name]!.AsArray().Insert(0, entries![0]!.DeepClone());
            }
        }

        File.WriteAllText(files.Hook, original.ToJsonString());
        Assert.Equal(0, await files.InstallAsync());
        files.AssertCopilotInstalled();
        AssertUserHooks();

        Assert.Equal(0, await files.UninstallAsync());
        Assert.False(File.Exists(files.Binary));
        AssertUserHooks();

        void AssertUserHooks()
        {
            string remaining = File.ReadAllText(files.Hook);
            Assert.True(JsonNode.DeepEquals(JsonNode.Parse(userHooks), JsonNode.Parse(remaining)),
                remaining);
            files.AssertEditorChoices();
            Assert.True(ReadObject(files.Desktop)["chat.hookFilesLocations"]![files.HomeAlias]!
                .GetValue<bool>());
            Assert.True(ReadObject(files.Server)["chat.hookFilesLocations"]![files.Hook]!
                .GetValue<bool>());
        }
    }

    [Fact]
    public async Task UpgradeRemovesTheLastRegistrationWithoutCreatingServerSettings()
    {
        using TestInstallation files = new();
        files.SeedLegacyInstallation();
        files.SeedCliHook();
        File.Delete(files.Server);
        File.WriteAllText(files.Desktop, $$"""
            {
              "editor.tabSize": 3,
              "chat.hookFilesLocations": {
                {{JsonSerializer.Serialize(files.HomeAlias)}}: true,
                {{JsonSerializer.Serialize(files.Hook.Replace('\\', '/'))}}: false
              }
            }
            """);

        Assert.Equal(0, await files.InstallAsync());

        files.AssertCopilotInstalled();
        Assert.False(File.Exists(files.Hook));
        Assert.False(File.Exists(files.Server));
        Assert.True(JsonNode.DeepEquals(
            JsonNode.Parse("""{"editor.tabSize":3}"""), ReadObject(files.Desktop)));
    }

    [Fact]
    public async Task UpgradePreservesForeignHookFileMetadata()
    {
        using TestInstallation files = new();
        files.SeedLegacyInstallation();
        JsonObject hook = ReadObject(files.Hook);
        hook["version"] = 1;
        hook["custom"] = JsonNode.Parse("""{"enabled":false,"profile":"work"}""");
        File.WriteAllText(files.Hook, hook.ToJsonString());

        PathWriter fault = new(files.Hook);
        using (AtomicTextFileWriter.UseWriterForTesting(fault))
        {
            Assert.Equal(1, await files.InstallAsync());
        }

        Assert.True(fault.Intercepted);
        Assert.True(JsonNode.DeepEquals(hook, ReadObject(files.Hook)));
        Assert.Equal(TestInstallation.LegacyWorker, File.ReadAllText(files.Binary));
        Assert.Equal(0, await files.InstallAsync());

        JsonObject retained = ReadObject(files.Hook);
        Assert.Equal(1, retained["version"]!.GetValue<int>());
        Assert.False(retained["custom"]!["enabled"]!.GetValue<bool>());
        Assert.Equal("work", retained["custom"]!["profile"]!.GetValue<string>());
        Assert.Empty(retained["hooks"]?.AsObject() ?? new JsonObject());
        InstallationSnapshot state = files.Snapshot();
        Assert.False(state.Desktop);
        Assert.False(state.Server);
    }

    [Fact]
    public async Task UpgradePreservesAnInterveningServerEditAndRetriesRemainingCleanup()
    {
        using TestInstallation files = new();
        files.SeedLegacyInstallation();
        PathWriter edit = new(files.Desktop, () => EditFontSize(files.Server, 24), fail: false);
        using (AtomicTextFileWriter.UseWriterForTesting(edit))
        {
            Assert.Equal(1, await files.InstallAsync());
        }

        Assert.True(edit.Intercepted);
        Assert.True(files.Snapshot() is { Desktop: false, Server: true });
        Assert.Equal(24, ReadObject(files.Server)["editor.fontSize"]!.GetValue<int>());
        files.AssertLegacyWorkerAndQueue();

        Assert.Equal(0, await files.InstallAsync());
        Assert.Equal(24, ReadObject(files.Server)["editor.fontSize"]!.GetValue<int>());
        Assert.False(files.Snapshot().Server);
        Assert.False(File.Exists(files.Hook));
    }

    [Fact]
    public async Task UninstallKeepsReferencedFilesAndRemovesSecretsOnlyAfterSuccessfulRetry()
    {
        using TestInstallation files = new();
        files.SeedLegacyInstallation();
        string server = File.ReadAllText(files.Server);
        string spool = Path.GetDirectoryName(files.Queue)!;
        File.WriteAllText(Path.Combine(spool, new string('b', 64) + ".json.working"), "{}");
        File.WriteAllText(Path.Combine(spool, new string('c', 64) + ".json.cancelled"), "");
        File.WriteAllText(Path.Combine(spool, $".{Guid.NewGuid():D}.tmp"), "unfinished");
        PathWriter fault = new(files.Server);
        using (AtomicTextFileWriter.UseWriterForTesting(fault))
        {
            Assert.Equal(1, await files.UninstallAsync(removeSecrets: true));
        }

        Assert.True(fault.Intercepted);
        Assert.True(files.Snapshot() is { Desktop: false, Server: true, Extension: false });
        Assert.Equal(server, File.ReadAllText(files.Server));
        files.AssertLegacyWorkerAndQueue();

        Assert.Equal(0, await files.UninstallAsync(removeSecrets: true));
        Assert.Equal(new InstallationSnapshot(
            Binary: false, Legacy: false, Hook: false, Extension: false,
            Desktop: false, Server: false, Edit: false, Queue: false), files.Snapshot());
        files.AssertEditorChoices();
        Assert.Equal(files.OtherSpoolFile, Assert.Single(Directory.GetFiles(spool)));
        Assert.Equal("user data", File.ReadAllText(files.OtherSpoolFile));
        Assert.Null(files.Secrets.GetSecret(AppPaths.GetTelegramBotTokenSecretPath()));
        Assert.Null(files.Secrets.GetSecret(AppPaths.GetTelegramChatIdSecretPath()));
    }

    [Theory]
    [InlineData("local", false)]
    [InlineData("server", false)]
    [InlineData("cli", false)]
    [InlineData("local", true)]
    [InlineData("cli", true)]
    public async Task MalformedCleanupInputProtectsWorkerAndSecrets(string target, bool uninstall)
    {
        using TestInstallation files = new();
        files.SeedLegacyInstallation();
        string brokenPath = target switch
        {
            "local" => files.Hook,
            "server" => files.Server,
            "cli" => files.CliHook,
            _ => throw new ArgumentOutOfRangeException(nameof(target)),
        };
        string malformed = target == "server"
            ? """{"chat.hookFilesLocations":{"""
            : """{"hooks":{"Stop":[{"env":{"HCOONA_CODING_AGENT_NOTIFIER":"1"}""";
        Directory.CreateDirectory(Path.GetDirectoryName(brokenPath)!);
        File.WriteAllText(brokenPath, malformed);
        string hook = File.ReadAllText(files.Hook);
        string desktop = File.ReadAllText(files.Desktop);
        string server = File.ReadAllText(files.Server);

        int result = uninstall
            ? await files.UninstallAsync(removeSecrets: true)
            : await files.InstallAsync();

        Assert.Equal(1, result);
        Assert.Equal(malformed, File.ReadAllText(brokenPath));
        Assert.Equal(hook, File.ReadAllText(files.Hook));
        Assert.Equal(desktop, File.ReadAllText(files.Desktop));
        Assert.Equal(server, File.ReadAllText(files.Server));
        if (target == "cli")
        {
            Assert.True(File.Exists(files.Extension));
        }

        Assert.Equal(TestInstallation.LegacyWorker, File.ReadAllText(files.Binary));
        Assert.Equal(TestInstallation.PendingEvent, File.ReadAllText(files.Queue));
        files.AssertStoredCredentials();
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task ExtensionWriteFailureCleansOnlyAFreshInstallation(bool upgrade)
    {
        using TestInstallation files = new();
        if (upgrade)
        {
            Assert.Equal(0, await files.InstallAsync());
            files.SeedQueue();
            File.WriteAllText(files.Options.BinaryPath!.FullName, "next-native-worker");
        }

        PathWriter fault = new(files.Extension);
        using (AtomicTextFileWriter.UseWriterForTesting(fault))
        {
            Assert.Equal(1, await files.InstallAsync());
        }

        Assert.True(fault.Intercepted);
        Assert.Equal(upgrade, File.Exists(files.Binary));
        Assert.Equal(upgrade, File.Exists(files.Extension));
        Assert.False(File.Exists(files.Hook));
        Assert.False(File.Exists(files.Desktop));
        Assert.False(File.Exists(files.Server));
        files.AssertStoredCredentials();
        if (upgrade)
        {
            Assert.True(CopilotCliExtensionManager.IsInstalled(files.Extension, files.Binary));
            Assert.Equal(TestInstallation.PendingEvent, File.ReadAllText(files.Queue));
            Assert.Equal(0, await files.Service.HealthAsync(files.Options, CancellationToken.None));
        }
    }

    [Fact]
    public async Task HealthAndDiagnoseInspectCopilotWithoutLocalState()
    {
        using TestInstallation files = new();
        Assert.Equal(0, await files.InstallAsync());
        File.WriteAllText(files.Hook, "{invalid Local hook");
        File.WriteAllText(files.Desktop, "{invalid desktop settings");
        File.WriteAllText(files.Server, "{invalid server settings");

        using StringWriter report = new();
        TextWriter original = Console.Out;
        try
        {
            Console.SetOut(report);
            Assert.Equal(0, await files.Service.HealthAsync(files.Options, CancellationToken.None));
            string health = report.ToString();
            AssertNoLocalReport(health);
            string[] checks = health.Split(Environment.NewLine);
            Assert.Contains($"[OK] Installed binary: {files.Binary}", checks);
            Assert.Contains($"[OK] Copilot CLI extension: {files.Extension}", checks);
            Assert.Contains($"[OK] Legacy Copilot CLI hooks absent: {files.CliHook}", checks);
            report.GetStringBuilder().Clear();
            Assert.Equal(0, await files.Service.DiagnoseAsync(
                files.Options, CancellationToken.None));
            string diagnosis = report.ToString();
            AssertNoLocalReport(diagnosis);
            string[] details = diagnosis.Split(Environment.NewLine);
            Assert.Contains($"Installed binary : {files.Binary}", details);
            Assert.Contains($"Copilot CLI extension path : {files.Extension}", details);
            Assert.Contains("Copilot CLI extension installed : True", details);
            Assert.Contains("Legacy Copilot CLI hooks absent : True", details);
        }
        finally
        {
            Console.SetOut(original);
        }

        File.Delete(files.Hook);
        files.SeedCliHook();
        Assert.Equal(1, await files.Service.HealthAsync(files.Options, CancellationToken.None));
        Assert.Equal(0, await files.InstallAsync());
        Assert.False(File.Exists(files.CliHook));
        Assert.Equal(0, await files.Service.HealthAsync(files.Options, CancellationToken.None));
        File.AppendAllText(files.Extension, "// unexpected content");
        Assert.Equal(1, await files.Service.HealthAsync(files.Options, CancellationToken.None));

        void AssertNoLocalReport(string text)
        {
            Assert.DoesNotContain(files.Hook, text, StringComparison.Ordinal);
            Assert.DoesNotContain(files.Desktop, text, StringComparison.Ordinal);
            Assert.DoesNotContain(files.Server, text, StringComparison.Ordinal);
            Assert.DoesNotContain("VS Code Local", text, StringComparison.Ordinal);
            Assert.DoesNotContain("Managed hook file", text, StringComparison.Ordinal);
        }
    }

    [Theory]
    [InlineData("shared-hook")]
    [InlineData("server-hook")]
    [InlineData("server-log")]
    public async Task UninstallRejectsLegacyArtifactCollisionsBeforeChangingFiles(string collision)
    {
        using TestInstallation files = new();
        files.SeedLegacyInstallation();
        files.SeedCliHook();
        string server = collision switch
        {
            "server-hook" => files.Hook,
            "server-log" => AppPaths.GetUserLogPath(files.Root.FullName),
            _ => files.Server,
        };
        UninstallCommandOptions invalid = new()
        {
            InstallRoot = files.Root,
            ManagedHookFilePath = new FileInfo(
                collision == "shared-hook" ? files.CliHook : files.Hook),
            CopilotCliHookFilePath = new FileInfo(files.CliHook),
            VsCodeSettingsPaths = CreateVsCodeSettingsOverrides([files.Desktop, server]),
            RemoveSecrets = true,
        };
        var original = ReadDirectoryFileContents(files.Root.FullName);

        Assert.Equal(1, await files.Service.UninstallAsync(invalid, CancellationToken.None));

        Assert.Equal(original, ReadDirectoryFileContents(files.Root.FullName));
        files.AssertStoredCredentials();
    }

    [Fact]
    public async Task DiagnosticsDoNotAppendLogsToAliasedVsCodeSettings()
    {
        if (!OperatingSystem.IsLinux())
        {
            return;
        }

        using TestInstallation files = new();
        Assert.Equal(0, await files.InstallAsync());
        const string settings = """{"editor.tabSize":4}""";
        File.WriteAllText(files.Desktop, settings);
        File.CreateSymbolicLink(AppPaths.GetUserLogPath(files.Root.FullName), files.Desktop);

        SessionLogFileContext context = new();
        using ILoggerFactory loggers = LoggerFactory.Create(builder =>
            builder.AddProvider(new SessionFileLoggerProvider(context)));
        UserCommandService service = CreateUserCommandService(
            new RecordingHttpMessageHandler(), loggers, context, files.Secrets, files.Prompts);

        int health = await service.HealthAsync(files.Options, CancellationToken.None);
        int diagnose = await service.DiagnoseAsync(files.Options, CancellationToken.None);

        Assert.Equal(settings, File.ReadAllText(files.Desktop));
        Assert.Equal(1, health);
        Assert.Equal(1, diagnose);
    }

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
    public async Task DiagnosticsAcceptTheCliOverrideAtTheUnusedLocalDefaultAfterUpgrade()
    {
        using TestInstallation files = new();
        DirectoryInfo root = files.Root.CreateSubdirectory("hooks");
        FileInfo cli = new(Path.Combine(root.FullName, "coding-agent-notifier.hooks.json"));
        string binary = Path.Combine(root.FullName, AppPaths.GetManagedExecutableName());
        File.WriteAllText(binary, TestInstallation.LegacyWorker);
        File.WriteAllText(files.Hook, LegacyHookFiles.Local(binary));
        File.WriteAllText(files.Desktop, $$"""
            { "chat.hookFilesLocations": { {{JsonSerializer.Serialize(files.HomeAlias)}}: true } }
            """);
        InstallCommandOptions upgrade = new()
        {
            InstallRoot = root,
            BinaryPath = files.Options.BinaryPath,
            ManagedHookFilePath = files.Options.ManagedHookFilePath,
            CopilotCliHookFilePath = cli,
            VsCodeSettingsPaths = files.Options.VsCodeSettingsPaths,
            SkipSecretPrompt = true,
        };
        Assert.Equal(0, await files.Service.InstallAsync(upgrade, CancellationToken.None));
        Assert.False(File.Exists(files.Hook));
        Assert.Empty(ReadObject(files.Desktop));

        UserPathOverrides diagnostics = new()
        {
            InstallRoot = root,
            CopilotCliHookFilePath = cli,
        };
        Assert.Equal(0, await files.Service.HealthAsync(diagnostics, CancellationToken.None));
        Assert.Equal(0, await files.Service.DiagnoseAsync(diagnostics, CancellationToken.None));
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

    private static JsonObject ReadObject(string path)
        => JsonNode.Parse(File.ReadAllText(path), documentOptions: new JsonDocumentOptions
        {
            CommentHandling = JsonCommentHandling.Skip,
            AllowTrailingCommas = true,
        })!.AsObject();

    private static void EditFontSize(string path, int size)
    {
        JsonObject settings = ReadObject(path);
        settings["editor.fontSize"] = size;
        File.WriteAllText(path, settings.ToJsonString());
    }

    private sealed record InstallationSnapshot(
        bool Binary, bool Legacy, bool Hook, bool Extension,
        bool Desktop, bool Server, bool Edit, bool Queue);

    private sealed class TestInstallation : IDisposable
    {
        public const string LegacyWorker = "native-worker-1.0.0";
        public const string PendingEvent = """
            {
              "session_id":"session-1", "event_id":"idle-1", "event_type":"session_idle",
              "cwd":"/synthetic", "timestamp":"2026-03-20T12:00:00.000Z",
              "summary":"Queued before upgrade.", "summary_source":"assistant.message"
            }
            """;

        private readonly DirectoryInfo publish = Directory.CreateTempSubdirectory();

        public TestInstallation(bool prompt = false)
        {
            Secrets.SeedSecret(AppPaths.GetTelegramBotTokenSecretPath(), "stored-token");
            Secrets.SeedSecret(AppPaths.GetTelegramChatIdSecretPath(), "stored-chat");
            Prompts = new FakeInteractiveConsole(prompt, confirmResponses: [false, false]);
            Service = CreateUserCommandService(new RecordingHttpMessageHandler(), null,
                new SessionLogFileContext(), Secrets, Prompts);
            string[] paths = CreateVsCodeSettingsPaths(Root);
            Desktop = paths[0];
            Server = paths[1];
            Options = new InstallCommandOptions
            {
                InstallRoot = Root,
                BinaryPath = new FileInfo(CreatePublishedBinary(publish)),
                CopilotCliHookFilePath = new FileInfo(CliHook),
                ManagedHookFilePath = new FileInfo(Hook),
                VsCodeSettingsPaths = CreateVsCodeSettingsOverrides(paths),
                SkipSecretPrompt = !prompt,
            };
        }

        public DirectoryInfo Root { get; } = CreateHomeScopedTempSubdirectory();
        public FakeProcessRunner Secrets { get; } = new();
        public FakeInteractiveConsole Prompts { get; }
        public UserCommandService Service { get; }
        public InstallCommandOptions Options { get; }
        public string Desktop { get; }
        public string Server { get; }
        public string Binary => Path.Combine(Root.FullName, AppPaths.GetManagedExecutableName());
        public string Hook => Path.Combine(Root.FullName, "coding-agent-notifier.hooks.json");
        public string HomeAlias => "~/" + Path.GetRelativePath(
            Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), Hook)
            .Replace('\\', '/');
        public string CliHook => CreateCopilotCliHookFilePath(Root);
        public string Extension => Path.Combine(Root.FullName, "copilot-home", "extensions",
            "coding-agent-notifier", "extension.mjs");
        public string Queue => Path.Combine(Root.FullName, "copilot-cli-events",
            new string('a', 64) + ".json");
        public string OtherSpoolFile => Path.Combine(
            Root.FullName, "copilot-cli-events", "user.json");

        public Task<int> InstallAsync() => Service.InstallAsync(Options, CancellationToken.None);

        public Task<int> UninstallAsync(bool removeSecrets = false)
            => Service.UninstallAsync(new UninstallCommandOptions
            {
                InstallRoot = Root,
                CopilotCliHookFilePath = Options.CopilotCliHookFilePath,
                ManagedHookFilePath = Options.ManagedHookFilePath,
                VsCodeSettingsPaths = Options.VsCodeSettingsPaths,
                RemoveSecrets = removeSecrets,
            }, CancellationToken.None);

        public void SeedLegacyInstallation()
        {
            File.WriteAllText(Binary, LegacyWorker);
            Directory.CreateDirectory(Path.GetDirectoryName(Extension)!);
            File.WriteAllText(Extension, "// Managed by hcoona-coding-agent-notifier.\n// 1.0.0");
            File.WriteAllText(Hook, LegacyHookFiles.Local(Binary));
            File.WriteAllText(Desktop, $$"""
                {
                  // Desktop settings allow comments and trailing commas.
                  "editor.tabSize": 7,
                  "chat.canvases.enabled": false,
                  "chat.hookFilesLocations": {
                    "~/other/hooks.json": true,
                    {{JsonSerializer.Serialize(HomeAlias)}}: true,
                  },
                }
                """);
            File.WriteAllText(Server, $$"""
                {
                  "editor.tabSize": 4,
                  "chat.hookFilesLocations": {
                    "~/other/hooks.json": false,
                    {{JsonSerializer.Serialize(Hook)}}: true
                  }
                }
                """);
            SeedQueue();
        }

        public void SeedQueue()
        {
            Directory.CreateDirectory(Path.GetDirectoryName(Queue)!);
            File.WriteAllText(Queue, PendingEvent);
            File.WriteAllText(OtherSpoolFile, "user data");
        }

        public void SeedCliHook()
        {
            Directory.CreateDirectory(Path.GetDirectoryName(CliHook)!);
            File.WriteAllText(CliHook, LegacyHookFiles.CopilotCli(Binary));
        }

        public InstallationSnapshot Snapshot()
        {
            JsonObject desktop = ReadObject(Desktop);
            bool binary = File.Exists(Binary);
            return new InstallationSnapshot(
                binary, binary && File.ReadAllText(Binary) == LegacyWorker,
                File.Exists(Hook), File.Exists(Extension),
                HasRegistration(desktop), HasRegistration(ReadObject(Server)),
                desktop["editor.fontSize"]?.GetValue<int>() == 18, File.Exists(Queue));
        }

        public void AssertEditorChoices()
        {
            JsonObject desktop = ReadObject(Desktop);
            JsonObject server = ReadObject(Server);
            Assert.False(desktop["chat.canvases.enabled"]!.GetValue<bool>());
            Assert.Equal(7, desktop["editor.tabSize"]!.GetValue<int>());
            Assert.Equal(4, server["editor.tabSize"]!.GetValue<int>());
            const string other = "~/other/hooks.json";
            Assert.True(desktop["chat.hookFilesLocations"]![other]!.GetValue<bool>());
            Assert.False(server["chat.hookFilesLocations"]![other]!.GetValue<bool>());
        }

        public void AssertStoredCredentials()
        {
            Assert.Equal("stored-token",
                Secrets.GetSecret(AppPaths.GetTelegramBotTokenSecretPath()));
            Assert.Equal("stored-chat", Secrets.GetSecret(AppPaths.GetTelegramChatIdSecretPath()));
        }

        public void AssertLegacyWorkerAndQueue()
        {
            Assert.Equal(LegacyWorker, File.ReadAllText(Binary));
            Assert.Equal(LegacyHookFiles.Local(Binary), File.ReadAllText(Hook));
            Assert.Equal(PendingEvent, File.ReadAllText(Queue));
            AssertStoredCredentials();
        }

        public void AssertCopilotInstalled()
        {
            Assert.Equal("native-aot-placeholder", File.ReadAllText(Binary));
            Assert.Equal(Extension, Assert.Single(
                Directory.GetFiles(Root.FullName, "extension.mjs", SearchOption.AllDirectories)));
            Assert.True(CopilotCliExtensionManager.IsInstalled(Extension, Binary));
            Assert.False(File.Exists(CliHook));
        }

        public void Dispose()
        {
            Root.Delete(recursive: true);
            publish.Delete(recursive: true);
        }

        private bool HasRegistration(JsonObject settings)
        {
            JsonObject locations = settings["chat.hookFilesLocations"]!.AsObject();
            return locations.ContainsKey(HomeAlias) || locations.ContainsKey(Hook)
                || locations.ContainsKey(Hook.Replace('\\', '/'));
        }
    }

    private sealed class PathWriter(string target, Action? intervene = null, bool fail = true)
        : ITextFileWriter
    {
        public bool Intercepted { get; private set; }

        public void WriteAllText(string path, string content)
        {
            if (!Intercepted && path == target)
            {
                intervene?.Invoke();
                Intercepted = true;
                if (fail)
                {
                    throw new IOException($"Simulated write failure at {target}.");
                }
            }

            File.WriteAllText(path, content);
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

    private static FileInfo[] CreateVsCodeSettingsOverrides(IEnumerable<string> settingsPaths)
        => [.. settingsPaths.Select(static settingsPath => new FileInfo(settingsPath))];

    private static Dictionary<string, string> ReadDirectoryFileContents(string directoryPath)
    {
        return Directory.EnumerateFiles(directoryPath, "*", SearchOption.AllDirectories)
            .OrderBy(static filePath => filePath, StringComparer.Ordinal)
            .ToDictionary(
                filePath => Path.GetRelativePath(directoryPath, filePath),
                File.ReadAllText,
                StringComparer.Ordinal);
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
