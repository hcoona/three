using System.Diagnostics;
using System.Net;
using System.Text.Json;
using Hcoona.CodingAgentNotifier.Commands;
using Hcoona.CodingAgentNotifier.Logging;
using Hcoona.CodingAgentNotifier.Notifications;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;
using Xunit.Abstractions;

namespace Hcoona.CodingAgentNotifier.Tests;

public sealed class CopilotCliNotificationServiceTests(ITestOutputHelper output)
{
    [Fact]
    public async Task StartupRecoveryRestoresAnAbandonedClaimAndDeliversIt()
    {
        using TemporaryDirectory directory = new();
        string path = await CreateSpoolEventAsync(directory.Path, 3600);
        File.Move(path, path + ".working");

        string workerPath = Assert.Single(
            await CopilotCliExtensionManagerTests.RecoverAsync(directory.Path));
        Assert.Equal(path + ".working", workerPath);
        Assert.False(File.Exists(path));
        Assert.True(File.Exists(workerPath));
        RecordingHttpMessageHandler handler = new();
        using HttpClient client = CreateHttpClient(handler);
        int result = await CreateService(client).HandleSessionEventFileAsync(
            new FileInfo(workerPath), CancellationToken.None);
        Assert.Equal(0, result);
        Assert.Single(handler.Requests);
        Assert.False(File.Exists(path));
        Assert.False(File.Exists(path + ".working"));
    }

    private static async Task<string> CreateSpoolEventAsync(string root, int ageSeconds)
    {
        string spool = Directory.CreateDirectory(Path.Combine(root, "spool")).FullName;
        string path = Path.Combine(spool, new string('a', 64) + ".json");
        File.Move(await WriteEventAsync(spool), path);
        File.SetLastWriteTimeUtc(path, DateTime.UtcNow.AddSeconds(-ageSeconds));
        return path;
    }

    [Theory]
    [InlineData(0)]
    [InlineData(3600)]
    public async Task StartupRecoverySettlesTheEventWhileAnotherWorkerIsSending(int ageSeconds)
    {
        using TemporaryDirectory directory = new();
        string path = await CreateSpoolEventAsync(directory.Path, ageSeconds);
        using PausedDelivery first = new();
        using PausedDelivery second = new();
        using HttpClient firstClient = CreateHttpClient(first);
        using HttpClient secondClient = CreateHttpClient(second);
        List<string> trace = [];

        void Observe()
        {
            string file = (File.Exists(path), File.Exists(path + ".working")) switch
            {
                (true, false) => "ready",
                (false, true) => "working",
                (false, false) => "absent",
                _ => "both",
            };
            trace.Add($"{file}-{first.InFlight + second.InFlight}");
        }

        Observe();
        Task<int> delivery = CreateService(firstClient).HandleSessionEventFileAsync(
            new FileInfo(path), CancellationToken.None);
        try
        {
            await first.Started.Task.WaitAsync(TimeSpan.FromSeconds(10));
            Observe();
            Assert.True(File.Exists(path + ".working"));
            string[] attempts = await CopilotCliExtensionManagerTests.RecoverAsync(directory.Path);
            if (ageSeconds == 0)
            {
                Assert.Empty(attempts);
            }
            else
            {
                Assert.Equal(path + ".working", Assert.Single(attempts));
            }

            Observe();
            Task<int> contender = CreateService(secondClient).HandleSessionEventFileAsync(
                new FileInfo(attempts.SingleOrDefault() ?? path), CancellationToken.None);
            try
            {
                await Task.WhenAny(second.Started.Task, contender)
                    .WaitAsync(TimeSpan.FromSeconds(10));
                Observe();
            }
            finally
            {
                second.Resume.TrySetResult();
                Assert.Equal(0, await contender);
            }

            Observe();
        }
        finally
        {
            first.Resume.TrySetResult();
            Assert.Equal(0, await delivery);
        }

        Observe();
        output.WriteLine($"SpoolTrace {ageSeconds} {string.Join(' ', trace)}");
        Assert.False(File.Exists(path));
        Assert.False(File.Exists(path + ".working"));
        Assert.False(File.Exists(path + ".cancelled"));
        Assert.False(second.Started.Task.IsCompleted);
    }

    [Fact]
    public async Task SeparateRecoveryProcessCannotSettleALiveClaim()
    {
        using TemporaryDirectory directory = new();
        string path = await CreateSpoolEventAsync(directory.Path, 3600);
        using PausedDelivery first = new();
        using HttpClient client = CreateHttpClient(first);
        Task<int> delivery = CreateService(client).HandleSessionEventFileAsync(
            new FileInfo(path), CancellationToken.None);
        try
        {
            await first.Started.Task.WaitAsync(TimeSpan.FromSeconds(10));
            // Even a broken contender will observe cancellation before looking up credentials.
            await File.WriteAllTextAsync(path + ".cancelled", string.Empty);
            string worker = typeof(CopilotCliNotificationService).Assembly.Location;
            using Process contender = new()
            {
                StartInfo = new ProcessStartInfo("dotnet")
                {
                    ArgumentList = { worker, "copilot-cli", "session-event", "--event-file",
                        path + ".working" },
                    WorkingDirectory = directory.Path,
                    UseShellExecute = false,
                },
            };
            contender.Start();
            try
            {
                await contender.WaitForExitAsync().WaitAsync(TimeSpan.FromSeconds(20));
            }
            finally
            {
                if (!contender.HasExited)
                {
                    contender.Kill(entireProcessTree: true);
                    await contender.WaitForExitAsync();
                }
            }

            Assert.Equal(0, contender.ExitCode);
            Assert.True(File.Exists(path + ".working"));
            Assert.True(File.Exists(path + ".cancelled"));
        }
        finally
        {
            first.Resume.TrySetResult();
            Assert.Equal(0, await delivery);
        }

        Assert.False(File.Exists(path + ".working"));
        Assert.False(File.Exists(path + ".cancelled"));
    }

    private sealed class PausedDelivery : HttpMessageHandler
    {
        public TaskCompletionSource Started { get; } =
            new(TaskCreationOptions.RunContinuationsAsynchronously);
        public TaskCompletionSource Resume { get; } =
            new(TaskCreationOptions.RunContinuationsAsynchronously);
        public int InFlight => Started.Task.IsCompleted && !Resume.Task.IsCompleted ? 1 : 0;

        protected override async Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Started.TrySetResult();
            await Resume.Task.WaitAsync(cancellationToken);
            return RecordingHttpMessageHandler.CreateJsonResponse(
                HttpStatusCode.OK, """{"ok":true}""");
        }
    }

    [Fact]
    public async Task SuccessfulDeliveryDeletesTheClaimedEvent()
    {
        using TemporaryDirectory temporaryDirectory = new();
        RecordingHttpMessageHandler handler = new();
        string eventPath = await WriteEventAsync(temporaryDirectory.Path);
        using HttpClient httpClient = CreateHttpClient(handler);
        CopilotCliNotificationService service = CreateService(httpClient);

        int exitCode = await service.HandleSessionEventFileAsync(
            new FileInfo(eventPath),
            CancellationToken.None);

        Assert.Equal(0, exitCode);
        Assert.Single(handler.Requests);
        Assert.False(File.Exists(eventPath));
        Assert.False(File.Exists(eventPath + ".working"));
        Assert.False(File.Exists(eventPath + ".cancelled"));
    }

    [Fact]
    public async Task CancellationSuppressesDeliveryAndDeletesEventFiles()
    {
        using TemporaryDirectory temporaryDirectory = new();
        RecordingHttpMessageHandler handler = new();
        string eventPath = await WriteEventAsync(temporaryDirectory.Path);
        await File.WriteAllTextAsync(
            eventPath + ".cancelled",
            string.Empty,
            CancellationToken.None);
        using HttpClient httpClient = CreateHttpClient(handler);
        CopilotCliNotificationService service = CreateService(httpClient);

        int exitCode = await service.HandleSessionEventFileAsync(
            new FileInfo(eventPath),
            CancellationToken.None);

        Assert.Equal(0, exitCode);
        Assert.Empty(handler.Requests);
        Assert.False(File.Exists(eventPath));
        Assert.False(File.Exists(eventPath + ".working"));
        Assert.False(File.Exists(eventPath + ".cancelled"));
    }

    [Fact]
    public async Task DeliveryFailureRestoresReadyEventForStartupRecovery()
    {
        using TemporaryDirectory temporaryDirectory = new();
        RecordingHttpMessageHandler handler = new(
        [
            RecordingHttpMessageHandler.CreateJsonResponse(
                HttpStatusCode.BadRequest,
                """{"ok":false,"error_code":400,"description":"chat not found"}"""),
        ]);
        string eventPath = await WriteEventAsync(temporaryDirectory.Path);
        using HttpClient httpClient = CreateHttpClient(handler);
        CopilotCliNotificationService service = CreateService(httpClient);

        int exitCode = await service.HandleSessionEventFileAsync(
            new FileInfo(eventPath),
            CancellationToken.None);

        Assert.Equal(1, exitCode);
        Assert.Single(handler.Requests);
        Assert.True(File.Exists(eventPath));
        Assert.False(File.Exists(eventPath + ".working"));
    }

    [Fact]
    public async Task MalformedTelegramErrorResponseRestoresReadyEvent()
    {
        using TemporaryDirectory temporaryDirectory = new();
        RecordingHttpMessageHandler handler = new(
        [
            new HttpResponseMessage(HttpStatusCode.BadGateway)
            {
                Content = new StringContent("<html>Bad Gateway</html>"),
            },
        ]);
        string eventPath = await WriteEventAsync(temporaryDirectory.Path);
        using HttpClient httpClient = CreateHttpClient(handler);
        CopilotCliNotificationService service = CreateService(httpClient);

        int exitCode = await service.HandleSessionEventFileAsync(
            new FileInfo(eventPath),
            CancellationToken.None);

        Assert.Equal(1, exitCode);
        Assert.Single(handler.Requests);
        Assert.True(File.Exists(eventPath));
        Assert.False(File.Exists(eventPath + ".working"));
    }

    [Fact]
    public async Task InvalidEventIsDiscardedInsteadOfRetried()
    {
        using TemporaryDirectory temporaryDirectory = new();
        RecordingHttpMessageHandler handler = new();
        string eventPath = Path.Combine(temporaryDirectory.Path, "invalid.json");
        await File.WriteAllTextAsync(eventPath, "{}", CancellationToken.None);
        using HttpClient httpClient = CreateHttpClient(handler);
        CopilotCliNotificationService service = CreateService(httpClient);

        int exitCode = await service.HandleSessionEventFileAsync(
            new FileInfo(eventPath),
            CancellationToken.None);

        Assert.Equal(1, exitCode);
        Assert.Empty(handler.Requests);
        Assert.False(File.Exists(eventPath));
        Assert.False(File.Exists(eventPath + ".working"));
    }

    private static CopilotCliNotificationService CreateService(HttpClient httpClient)
    {
        TestProcessRunner processRunner = new();
        TelegramBotClient telegramBotClient = new(
            httpClient,
            NullLogger<TelegramBotClient>.Instance);
        TelegramCredentialProvider credentialProvider = new(
            processRunner,
            new NonInteractiveConsole(),
            NullLogger<TelegramCredentialProvider>.Instance);
        GitRepositoryProbe gitRepositoryProbe = new(
            processRunner,
            NullLogger<GitRepositoryProbe>.Instance);

        return new CopilotCliNotificationService(
            telegramBotClient,
            credentialProvider,
            gitRepositoryProbe,
            new SessionLogFileContext(),
            TimeProvider.System,
            NullLogger<CopilotCliNotificationService>.Instance);
    }

    private static HttpClient CreateHttpClient(HttpMessageHandler handler)
        => new(handler)
        {
            BaseAddress = new Uri("https://api.telegram.org/"),
        };

    private static async Task<string> WriteEventAsync(string directoryPath)
    {
        string eventPath = Path.Combine(directoryPath, "event.json");
        CopilotCliSessionEventInput input = new()
        {
            SessionId = "session-1",
            Timestamp = "2026-03-20T12:00:00.000Z",
            Cwd = directoryPath,
            EventId = "idle-1",
            EventType = "session_idle",
            DeliverAfter = "2026-03-20T12:00:00.000Z",
            Summary = "Completed the requested work.",
            SummarySource = "assistant.message",
        };
        await using FileStream stream = File.Create(eventPath);
        await JsonSerializer.SerializeAsync(
            stream,
            input,
            AppJsonSerializerContext.Default.CopilotCliSessionEventInput,
            CancellationToken.None);
        return eventPath;
    }

    private sealed class TestProcessRunner : IProcessRunner
    {
        public Task<ProcessExecutionResult> RunAsync(
            string fileName,
            IReadOnlyList<string> arguments,
            string? workingDirectory,
            string? standardInput,
            ProcessLogOptions? logOptions,
            CancellationToken cancellationToken)
        {
            if (fileName == "git")
            {
                return Task.FromResult(
                    new ProcessExecutionResult(1, string.Empty, "not a repository"));
            }

            if (fileName == "gopass"
                && arguments.Count == 2
                && arguments[0] == "show")
            {
                string value = arguments[1] == AppPaths.GetTelegramBotTokenSecretPath()
                    ? "123456:token"
                    : "chat-id";
                return Task.FromResult(
                    new ProcessExecutionResult(0, value + Environment.NewLine, string.Empty));
            }

            throw new InvalidOperationException(
                $"Unexpected process invocation: {fileName} {string.Join(' ', arguments)}");
        }
    }

    private sealed class NonInteractiveConsole : IInteractiveConsole
    {
        public bool CanPrompt => false;

        public bool Confirm(string prompt, bool defaultAnswer) => defaultAnswer;

        public string ReadSecret(string prompt) => string.Empty;

        public string ReadLine(string prompt) => string.Empty;
    }

    private sealed class TemporaryDirectory : IDisposable
    {
        public TemporaryDirectory()
        {
            Path = Directory.CreateTempSubdirectory().FullName;
        }

        public string Path { get; }

        public void Dispose()
        {
            Directory.Delete(Path, recursive: true);
        }
    }
}
