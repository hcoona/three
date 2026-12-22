using System.Diagnostics;
using System.Net;
using System.Text.Json;
using Hcoona.CodingAgentNotifier.Commands;
using Hcoona.CodingAgentNotifier.Logging;
using Hcoona.CodingAgentNotifier.Notifications;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace Hcoona.CodingAgentNotifier.Tests;

[Collection(TelegramEnvironmentTestGroup.Name)]
public sealed class CopilotCliNotificationServiceTests(ITestOutputHelper output)
{
    public static TheoryData<int, bool, bool, bool, bool, bool> Windows()
    {
        var cases = new TheoryData<int, bool, bool, bool, bool, bool>();
        using var table = JsonDocument.Parse(
            File.ReadAllBytes(Path.Join(AppContext.BaseDirectory, "requests.json")));
        foreach (JsonElement row in table.RootElement.EnumerateArray())
        {
            cases.Add(row[0].GetInt32(), row[1].GetInt32() == 1, row[2].GetInt32() == 1,
                row[3].GetInt32() == 1, row[4].GetInt32() == 1, row[5].GetInt32() == 1);
        }

        return cases;
    }

    [Theory]
    [MemberData(nameof(Windows))]
    public async Task OnlyUnansweredRequestsSurviveRootIdle(
        int order, bool abort, bool first, bool second, bool input, bool complete)
    {
        using TemporaryDirectory directory = new();
        string[] workers = await CopilotCliExtensionManagerTests.AnswerAsync(
            directory.Path, order, abort);
        Dictionary<string, bool> expected = new()
        {
            ["ask-1"] = first,
            ["ask-2"] = second,
            ["ask-3"] = input,
        };
        if (complete)
        {
            expected.Add("idle-now", true);
        }

        // The SDK substitute holds every launch until after the idle callbacks.
        // Consume the extension's actual files and cancellation markers.
        foreach (string path in workers)
        {
            Assert.Equal(Path.Combine(directory.Path, "spool"), Path.GetDirectoryName(path));
            using var file = JsonDocument.Parse(
                await File.ReadAllBytesAsync(path, TestContext.Current.CancellationToken));
            JsonElement payload = file.RootElement;
            string id = payload.GetProperty("event_id").GetString()!;
            Assert.True(expected.Remove(id, out bool send), $"Unexpected launch: {id}");
            Assert.Equal(directory.Path, payload.GetProperty("cwd").GetString());
            Assert.Equal("root-session", payload.GetProperty("session_id").GetString());
            Assert.Equal(id switch
            {
                "idle-now" => "session_idle",
                "ask-3" => "user_input_requested",
                _ => "elicitation_requested",
            }, payload.GetProperty("event_type").GetString());
            bool cancelled = File.Exists(path + ".cancelled");
            RecordingHttpMessageHandler handler = new();
            using HttpClient client = CreateHttpClient(handler);
            int exit = await CreateService(client).HandleSessionEventFileAsync(
                new FileInfo(path), CancellationToken.None);
            Assert.Equal(0, exit);
            Assert.True(handler.Requests.Count == (send ? 1 : 0),
                $"{id}: expected send={send}, observed {handler.Requests.Count} requests");
            Assert.Equal(!send, cancelled);
            if (send)
            {
                using var request = JsonDocument.Parse(Assert.Single(handler.Requests).Body);
                JsonElement body = request.RootElement;
                Assert.Equal("HTML", body.GetProperty("parse_mode").GetString());
                string text = body.GetProperty("text").GetString()!;
                Assert.Contains($"<code>{id}</code>", text, StringComparison.Ordinal);
                Assert.Contains("<code>root-session</code>", text, StringComparison.Ordinal);
                Assert.Contains(id == "idle-now" ? "已完成当前工作" : "需要人工介入",
                    text, StringComparison.Ordinal);
                Assert.Contains(id == "idle-now" ? "Root reply" : "Choose A &amp; B",
                    text, StringComparison.Ordinal);
            }
        }

        Assert.Empty(expected);
        Assert.Empty(Directory.GetFileSystemEntries(Path.Combine(directory.Path, "spool")));
    }

    public static TheoryData<int, int, int, string> Parts()
    {
        var cases = new TheoryData<int, int, int, string>();
        using var table = JsonDocument.Parse(
            File.ReadAllBytes(Path.Join(AppContext.BaseDirectory, "parts.json")));
        foreach (JsonElement row in table.RootElement.EnumerateArray())
        {
            cases.Add(row[0].GetInt32(), row[1].GetInt32(), row[2].GetInt32(), row[3].GetString()!);
        }

        return cases;
    }

    [Theory]
    [MemberData(nameof(Parts))]
    public async Task RetryOnlyBeforeTheFirstAcknowledgedPart(
        int reject, int attempts, int exit, string file)
    {
        using TemporaryDirectory directory = new();
        string first = Directory.CreateDirectory(
            Path.Join(directory.Path, "fixture-repository", "first")).FullName;
        string second = Directory.CreateDirectory(Path.Join(directory.Path, "second")).FullName;
        string[] paths = await CopilotCliExtensionManagerTests.TurnsAsync(directory.Path);
        Assert.Equal(2, paths.Length);
        Assert.NotEqual(paths[0], paths[1]);
        CancellationToken cancellation = TestContext.Current.CancellationToken;
        byte[] original = await File.ReadAllBytesAsync(paths[0], cancellation);

        // Deliver out of order, after the Node session has exited.
        using var fallback = new RecordingHttpMessageHandler();
        using var later = CreateHttpClient(fallback);
        var sent = new DeliveryClock();
        Assert.Equal(0, await CreateService(later, clock: sent).HandleSessionEventFileAsync(
            new FileInfo(paths[1]), CancellationToken.None));
        string missing = Message(Assert.Single(fallback.Requests), "idle-second", second);
        Assert.Contains("未捕获到最终回复。", missing, StringComparison.Ordinal);
        Assert.DoesNotContain("Child", missing, StringComparison.Ordinal);
        Assert.DoesNotContain("fixture-branch", missing, StringComparison.Ordinal);
        Assert.DoesNotContain("&amp;", missing, StringComparison.Ordinal);
        Assert.DoesNotContain("Interim", missing, StringComparison.Ordinal);
        Assert.False(File.Exists(paths[1]));
        Assert.Equal(original, await File.ReadAllBytesAsync(paths[0], cancellation));

        using var handler = new RecordingHttpMessageHandler(
            Enumerable.Range(1, attempts).Select(i => i == reject
                ? RecordingHttpMessageHandler.CreateJsonResponse(
                    HttpStatusCode.BadRequest, """{"ok":false,"description":"rejected"}""")
                : RecordingHttpMessageHandler.CreateJsonResponse(
                    HttpStatusCode.OK, """{"ok":true}""")));
        using var earlier = CreateHttpClient(handler);
        int observed = await CreateService(earlier, first, sent).HandleSessionEventFileAsync(
            new FileInfo(paths[0]), CancellationToken.None);
        Assert.Equal(exit, observed);
        Assert.Equal(attempts, handler.Requests.Count);
        Assert.False(File.Exists(paths[0] + ".working"));
        Assert.Equal(file == "ready", File.Exists(paths[0]));
        string[] parts = CheckParts(handler.Requests, first);
        if (file == "ready")
        {
            Assert.Equal(original, await File.ReadAllBytesAsync(paths[0], cancellation));
            string recovered = Assert.Single(
                await CopilotCliExtensionManagerTests.RecoverAsync(directory.Path));
            Assert.Equal(paths[0], recovered);
            using var retry = new RecordingHttpMessageHandler();
            using var fresh = CreateHttpClient(retry);
            Assert.Equal(0, await CreateService(fresh, first, sent).HandleSessionEventFileAsync(
                new FileInfo(recovered), CancellationToken.None));
            Assert.Equal(2, retry.Requests.Count);
            string[] retried = CheckParts(retry.Requests, first);
            Assert.Equal(parts[0], retried[0]);
        }

        Assert.Empty(Directory.GetFileSystemEntries(Path.Combine(directory.Path, "spool")));
    }

    private static string[] CheckParts(List<CapturedHttpRequest> requests, string first)
    {
        var parts = new List<string>();
        foreach (var request in requests)
        {
            string text = Message(request, "idle-first", first);
            Assert.Contains($"（{parts.Count + 1}/2）", text, StringComparison.Ordinal);
            Assert.Contains("<code>fixture-branch</code>", text, StringComparison.Ordinal);
            Assert.Contains("<code>0123456789ab</code>", text, StringComparison.Ordinal);
            Assert.Contains("<code>fixture-repository</code>", text, StringComparison.Ordinal);
            Assert.DoesNotContain("Interim", text, StringComparison.Ordinal);
            const string separator = "</code>\n";
            int header = text.LastIndexOf(separator, StringComparison.Ordinal);
            Assert.True(header >= 0);
            parts.Add(text[(header + separator.Length)..]);
        }

        if (parts.Count == 2)
        {
            string summary = string.Concat(parts).Split('\n')[0].TrimEnd('\r');
            Assert.Equal("摘要：" + new string('&', 1000) + "End", WebUtility.HtmlDecode(summary));
        }

        return [.. parts];
    }

    private static string Message(CapturedHttpRequest request, string id, string workspace)
    {
        Assert.Equal(HttpMethod.Post, request.Method);
        Assert.Equal("https://api.telegram.org/bot123456:token/sendMessage",
            request.RequestUri!.AbsoluteUri);
        using var payload = JsonDocument.Parse(request.Body);
        JsonElement body = payload.RootElement;
        Assert.Equal("chat-id", body.GetProperty("chat_id").GetString());
        Assert.Equal("HTML", body.GetProperty("parse_mode").GetString());
        string text = body.GetProperty("text").GetString()!;
        Assert.True(text.Length <= 3900);
        Assert.Contains("Copilot 已完成当前工作", text, StringComparison.Ordinal);
        Assert.Contains($"<code>{id}</code>", text, StringComparison.Ordinal);
        Assert.Contains("<code>root-session</code>", text, StringComparison.Ordinal);
        Assert.Contains($"<code>{WebUtility.HtmlEncode(workspace)}</code>", text,
            StringComparison.Ordinal);
        Assert.Contains("<b>发送时间：</b><code>2026-03-20T12:02:03.456Z</code>", text,
            StringComparison.Ordinal);
        string when = id == "idle-first" ? "2026-03-20T12:00:00.000Z" : "2026-03-20T12:01:00.000Z";
        Assert.Contains($"<b>事件时间：</b><code>{when}</code>", text, StringComparison.Ordinal);
        return text;
    }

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
        CancellationToken cancellation = TestContext.Current.CancellationToken;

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
            await first.Started.Task.WaitAsync(TimeSpan.FromSeconds(10), cancellation);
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
                    .WaitAsync(TimeSpan.FromSeconds(10), cancellation);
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
            CancellationToken cancellation = TestContext.Current.CancellationToken;
            await first.Started.Task.WaitAsync(TimeSpan.FromSeconds(10), cancellation);
            // Even a broken contender will observe cancellation before looking up credentials.
            await File.WriteAllTextAsync(path + ".cancelled", string.Empty, cancellation);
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
                await contender.WaitForExitAsync(cancellation)
                    .WaitAsync(TimeSpan.FromSeconds(20), cancellation);
            }
            finally
            {
                if (!contender.HasExited)
                {
                    contender.Kill(entireProcessTree: true);
                    await contender.WaitForExitAsync(CancellationToken.None);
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

    private sealed class DeliveryClock : TimeProvider
    {
        public override DateTimeOffset GetUtcNow()
            => new(2026, 3, 20, 12, 2, 3, 456, TimeSpan.Zero);
    }

    private static CopilotCliNotificationService CreateService(
        HttpClient httpClient, string? repository = null, TimeProvider? clock = null)
    {
        TestProcessRunner processRunner = new(repository);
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
            clock ?? TimeProvider.System,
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

    private sealed class TestProcessRunner(string? repository) : IProcessRunner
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
                if (repository is not null && workingDirectory == repository
                    && arguments is ["-C", var cwd, var command, var option] && cwd == repository)
                {
                    string value = (command, option) switch
                    {
                        ("rev-parse", "--show-toplevel") => Path.GetDirectoryName(cwd)!,
                        ("branch", "--show-current") => "fixture-branch",
                        ("rev-parse", "HEAD") => "0123456789abcdef0123456789abcdef01234567",
                        _ => throw new InvalidOperationException("Unexpected git query."),
                    };
                    return Task.FromResult(new ProcessExecutionResult(0, value, string.Empty));
                }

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
