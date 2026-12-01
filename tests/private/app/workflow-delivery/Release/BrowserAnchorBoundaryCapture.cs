using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using WorkflowDelivery.Destinations;
using WorkflowDelivery.Platform;
using WorkflowDelivery.Release;

namespace WorkflowDelivery.Tests.Release;

public sealed partial class GithubReleaseTests
{
    private const string CaptureRoot = "WORKFLOW_DELIVERY_RELEASE_CAPTURE_ROOT";
    private const string CaptureJob = "WORKFLOW_DELIVERY_RELEASE_CAPTURE_JOB";
    private const string StoreVersion = "1.2.0.7";
    private const string StoreSemVer = "1.2.0";
    private const string ExtensionUnit = "steam-account-history-to-csv";
    private const string ChromeFile = ExtensionUnit + "-" + StoreSemVer + "-chrome.zip";
    private const string ChromePath = "originals/" + ChromeFile;
    private static readonly JsonSerializerOptions CaptureJson = new(JsonSerializerDefaults.Web)
    {
        WriteIndented = true,
    };

    private sealed record CapturedWrite(string Destination, string Action, string Target,
        bool Accepted);
    private sealed record CapturedBoundary(string Job, int Pid, string Action, int Exit,
        bool PrimaryReceipt, bool AnchorReceipt, CapturedWrite[] Writes);
    private sealed record Job(string Run, string Service, string Name, bool LoseAnchor = false,
        int? RejectWrite = null);

    // Each job invokes ReleaseCli with persisted envelopes. The controlled Prepare override
    // supplies known bytes and qualification; only observation through completion is real.
    [TestMethod]
    [DoNotParallelize]
    [TestCategory("DeliveryTlcConformance")]
    public async Task CaptureOfficialChromeAnchorJobEnvelopes()
    {
        if (Environment.GetEnvironmentVariable(CaptureJob) is { } jobFile)
        {
            ExecuteCaptureJob(ReadCapture<Job>(jobFile));
            return;
        }
        string root = Environment.GetEnvironmentVariable(CaptureRoot) ??
            Directory.CreateTempSubdirectory("browser-anchor-capture-").FullName;
        Directory.CreateDirectory(root);
        Assert.IsEmpty(Directory.EnumerateFileSystemEntries(root).ToArray());
        await RunCaseAsync("normal", "first");
        await RunCaseAsync("refresh", "first", refresh: true);
        await RunCaseAsync("loss", "first", loseAnchor: true);
        await RunCaseAsync("recovery", "first", rejectWrite: 2);
        await RunCaseAsync("recovery", "second", skipPrimary: true);

        async Task RunCaseAsync(string scenario, string generation, bool refresh = false,
            bool loseAnchor = false, bool skipPrimary = false, int? rejectWrite = null)
        {
            string scenarioRoot = Directory.CreateDirectory(Path.Combine(root, scenario))
                .FullName;
            string service = Directory.CreateDirectory(Path.Combine(scenarioRoot, "service"))
                .FullName;
            string run = Path.Combine(scenarioRoot, generation);
            Directory.CreateDirectory(run);
            await InvokeAsync("prepare");
            await InvokeAsync("observe");
            if (refresh)
            {
                File.WriteAllText(Path.Combine(service, "chrome.txt"), "PUBLISHED");
                File.WriteAllText(Path.Combine(run, "fixture-event.txt"),
                    "Chrome fixture advanced to PUBLISHED between observe and publish.\n");
            }
            if (!skipPrimary) await InvokeAsync("publish");
            await InvokeAsync("anchor-gate");
            Assert.AreEqual("true", File.ReadAllText(Path.Combine(run, "gate.txt")).Trim());
            await InvokeAsync("publish-anchor");
            await InvokeAsync("verify");
            string trace = Path.Combine(run, "boundaries.json");
            var outcome = JsonSerializer.Deserialize(
                File.ReadAllText(Path.Combine(run, "outcome.json")),
                TransferJson.Default.ReleaseCompletionResult);
            Assert.IsNotNull(outcome);
            bool incomplete = loseAnchor || rejectWrite.HasValue;
            Assert.AreEqual(incomplete, outcome.Outcome.State != ReleaseBusinessState.Satisfied);
            if (loseAnchor) Assert.AreEqual(ReleaseBusinessState.Unknown, outcome.Outcome.State);
            CapturedBoundary[] boundaries = ReadCapture<CapturedBoundary[]>(trace);
            CapturedBoundary completed = boundaries.Single(entry =>
                entry.Action == "complete-browser-store");
            Assert.AreEqual(!skipPrimary, completed.PrimaryReceipt);
            Assert.AreEqual(!loseAnchor, completed.AnchorReceipt);
            CapturedWrite[] writes = boundaries.SelectMany(entry => entry.Writes).ToArray();
            Assert.AreEqual(skipPrimary || refresh ? 0 : 2,
                writes.Count(write => write.Destination == "primary" && write.Accepted));
            Assert.AreEqual(skipPrimary ? 0 : 1,
                writes.Count(write => write.Action == "create" && write.Accepted));
            Assert.AreEqual(rejectWrite.HasValue ? 0 : 1,
                writes.Count(write => write.Destination == "anchor" &&
                    write.Action == "upload" && write.Accepted));

            async Task InvokeAsync(string name)
            {
                string path = Path.Combine(run, "job-" + name + ".json");
                WriteCapture(path, new Job(run, service, name, loseAnchor, rejectWrite));
                string test = typeof(GithubReleaseTests).FullName + "." +
                    nameof(CaptureOfficialChromeAnchorJobEnvelopes);
                NativeCommandResult process = await NativeProcess.ExecuteAsync(
                    new("dotnet", run, [typeof(GithubReleaseTests).Assembly.Location, "--filter",
                        "FullyQualifiedName=" + test, "--minimum-expected-tests", "1"], 60,
                        new Dictionary<string, string?> { [CaptureJob] = path }),
                    context.CancellationToken);
                File.WriteAllText(Path.Combine(run, "job-" + name + ".log"),
                    process.Stdout + process.Stderr);
                Assert.IsTrue(process.Succeeded, process.Stdout + process.Stderr);
            }
        }
    }

    private static void ExecuteCaptureJob(Job job)
    {
        string githubFile = Path.Combine(job.Service, "github.json");
        string chromeFile = Path.Combine(job.Service, "chrome.txt");
        using var github = new FakeGithub { RejectWrite = job.RejectWrite };
        if (File.Exists(githubFile)) github.Restore(ReadCapture<FakeGithub.Snapshot>(githubFile));
        var chromeWrites = new List<CapturedWrite>();
        using var chromeHandler = new ScriptedHttpHandler(Chrome);
        using var chromeClient = new HttpClient(chromeHandler);
        string prepared = At("preparation.json");
        string initial = At("primary-initial.json");
        string anchorInitial = At("anchor-initial.json");
        string primaryPublication = At("primary-publication.json");
        string anchorPublication = At("anchor-publication.json");
        string final = At("primary-final.json");
        string anchorFinal = At("anchor-final.json");
        string journal = At("boundaries.json");
        List<CapturedBoundary> observations =
            File.Exists(journal) ? [.. ReadCapture<CapturedBoundary[]>(journal)] : [];
        string Optional(string path) => File.Exists(path) ? path : "-";
        var ports = new ReleaseCliOverrides(Prepare: PrepareAsync,
            HttpClientFactory: github.CreateClient,
            BrowserStoreFactory: (prep, _, _) => new ChromeWebStore(chromeClient,
                prep.Prepared.Subject, prep.Target!, StoreVersion, "fixture-token"),
            Environment: name => name == "GITHUB_TOKEN" ? "fixture-token" : null);

        switch (job.Name)
        {
            case "prepare":
                string request = At("preparation-request.json");
                var subject = new ReleaseSubject(Revision, "refs/heads/main", ExtensionUnit,
                    BrowserStorePreparation.DefaultUnit.Declaration, "official",
                    "chrome-web-store", false);
                File.WriteAllText(request, JsonSerializer.Serialize(
                    new ReleasePreparationRequest(subject, job.Run, job.Run,
                        new("chrome-web-store", "fixture-item", "fixture-publisher")),
                    TransferJson.Default.ReleasePreparationRequest));
                Run(prepared, 0, "prepare-browser-store", request);
                break;
            case "observe":
                Run(initial, 0, "observe-browser-store", prepared, job.Run);
                Run(null, 0, "observe-github-anchor", prepared, job.Run, anchorInitial);
                break;
            case "publish":
                Run(primaryPublication, 0, "publish-browser-store", prepared, job.Run, initial);
                break;
            case "anchor-gate":
                Run(At("gate.txt"), 0, "may-publish-github-anchor", prepared, initial,
                    anchorInitial, Optional(primaryPublication));
                break;
            case "publish-anchor":
                Assert.AreEqual("true", File.ReadAllText(At("gate.txt")).Trim());
                Run(anchorPublication, job.RejectWrite.HasValue ? 1 : 0,
                    "publish-github-anchor", prepared, job.Run, initial, anchorInitial,
                    Optional(primaryPublication));
                break;
            case "verify":
                string received = Directory.CreateDirectory(At("verify-receipts")).FullName;
                string receivedPrimary = Path.Combine(received, "primary-publication.json");
                string receivedAnchor = Path.Combine(received, "anchor-publication.json");
                if (File.Exists(primaryPublication)) File.Copy(primaryPublication, receivedPrimary);
                if (!job.LoseAnchor && File.Exists(anchorPublication))
                    File.Copy(anchorPublication, receivedAnchor);
                Run(final, 0, "observe-browser-store", prepared, job.Run);
                Run(null, 0, "observe-github-anchor", prepared, job.Run, anchorFinal);
                Run(At("outcome.json"), job.LoseAnchor || job.RejectWrite.HasValue ? 1 : 0,
                    "complete-browser-store", prepared, initial, final,
                    Optional(receivedPrimary), anchorInitial, anchorFinal,
                    Optional(receivedAnchor));
                break;
            default:
                throw new InvalidDataException("Unknown capture job.");
        }
        WriteCapture(githubFile, github.Save());
        WriteCapture(journal, observations);

        string At(string name) => Path.Combine(job.Run, name);

        void Run(string? outputPath, int exit, string action, params string[] arguments)
        {
            int primaryStart = chromeWrites.Count;
            int anchorStart = github.CapturedWrites.Count;
            using var output = new StringWriter();
            int? actual = ReleaseCli.Run(["release", action, .. arguments], output, ports);
            if (outputPath is not null) File.WriteAllText(outputPath, output.ToString());
            Assert.AreEqual(exit, actual, output.ToString());
            string receiptRoot = job.Name == "verify" ? At("verify-receipts") : job.Run;
            observations.Add(new(job.Name, Environment.ProcessId, action, actual!.Value,
                File.Exists(Path.Combine(receiptRoot, "primary-publication.json")),
                File.Exists(Path.Combine(receiptRoot, "anchor-publication.json")),
                [.. chromeWrites.Skip(primaryStart), .. github.CapturedWrites.Skip(anchorStart)]));
        }

        HttpResponseMessage Chrome(HttpRequestMessage request, int _)
        {
            string path = request.RequestUri!.AbsolutePath;
            if (request.Method == HttpMethod.Get && path.EndsWith(":fetchStatus",
                    StringComparison.Ordinal))
            {
                string state = File.Exists(chromeFile) ? File.ReadAllText(chromeFile) : "ABSENT";
                string version = state == "ABSENT" ? "1.2.0.6" : StoreVersion;
                return Json($$$"""
                    {"publishedItemRevisionStatus":{"state":"PUBLISHED",
                    "distributionChannels":[{"crxVersion":"{{{version}}}"}]}}
                    """);
            }
            Assert.AreEqual(HttpMethod.Post, request.Method);
            if (path.EndsWith(":upload", StringComparison.Ordinal))
            {
                byte[] bytes = request.Content!.ReadAsByteArrayAsync().GetAwaiter().GetResult();
                CollectionAssert.AreEqual(File.ReadAllBytes(At(ChromePath)), bytes);
                chromeWrites.Add(new("primary", "upload", ChromeFile, Accepted: true));
                return Json("""{"uploadState":"SUCCEEDED"}""");
            }
            Assert.EndsWith(":publish", path);
            File.WriteAllText(chromeFile, "PUBLISHED");
            chromeWrites.Add(new("primary", "publish", StoreVersion, Accepted: true));
            return Json("""{"state":"PUBLISHED"}""");
        }

        static HttpResponseMessage Json(string json) => new(HttpStatusCode.OK)
        {
            Content = new StringContent(json, Encoding.UTF8, "application/json"),
        };
    }

    private static Task<ReleasePreparationResult> PrepareAsync(
        ReleasePreparationRequest request, CancellationToken _)
    {
        const string notes = "### Added\n\n- Controlled Chrome fixture.";
        byte[] bytes = "PK controlled Chrome fixture bytes"u8.ToArray();
        string path = Path.Combine(request.Scratch, ChromePath);
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        File.WriteAllBytes(path, bytes);
        string hash = Convert.ToHexStringLower(SHA256.HashData(bytes));
        ReleaseFile primary = new("browser-extensions", "chrome-zip", "chrome-extension-zip",
            ExtensionUnit, StoreVersion, ChromePath, bytes.Length, hash);
        ReleaseFile anchor = primary with { Name = ChromeFile, Version = StoreSemVer };
        string prefix = ExtensionUnit + "-" + StoreSemVer;
        string[] required = ["native-input", "build", "contents", "consumer", "original-bytes"];
        return Task.FromResult(new ReleasePreparationResult(new(request.Subject, [primary],
            required, [.. required.Select(id => new ReleaseCheck(id, ReleaseCheckStatus.Passed))],
            ReleaseNotes: notes, Anchor: new([anchor], notes,
                [prefix + "-firefox.zip", prefix + "-sources.zip", prefix + "-edge.zip"])),
            new(StringComparer.Ordinal),
            [new("build", new("pnpm", request.Checkout, ["run", "zip"], 600),
                new(NativeTermination.Exited, 0, "", "", 0, null))], [], Target: request.Target));
    }

    private static T ReadCapture<T>(string path) =>
        JsonSerializer.Deserialize<T>(File.ReadAllText(path), CaptureJson)!;

    private static void WriteCapture<T>(string path, T value) =>
        File.WriteAllText(path, JsonSerializer.Serialize(value, CaptureJson) + "\n");
}
