using System.IO.Compression;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.Json.Serialization.Metadata;
using WorkflowDelivery.Destinations;
using WorkflowDelivery.Ecosystems;
using WorkflowDelivery.Platform;
using WorkflowDelivery.Release;
using WorkflowDelivery.Repository;
using GitFixture = WorkflowDelivery.Tests.Repository.GitReaderTests.GitFixture;

namespace WorkflowDelivery.Tests.Release;

// Scenarios of the ImageOcclusionEditor GitHub Release: Windows preparation with a
// controlled native toolchain, then observation, publication and readback against a
// controlled GitHub that keeps tags, releases and asset bytes.
[TestClass]
public sealed partial class GithubReleaseTests(TestContext context)
{
    private const string Revision = "0123456789abcdef0123456789abcdef01234567";
    private const string Version = "2.0.0-beta.5";
    private const string PreviewSdk = "11.0.100-preview.2";
    private static readonly byte[] Setup = Encoding.ASCII.GetBytes("MZ controlled setup");
    private static readonly byte[] Portable = Encoding.ASCII.GetBytes("PK controlled zip");

    [TestMethod]
    public async Task WindowsPreparationBuildsOnceAndConsumesBothPackages()
    {
        using var fixture = await PreparationFixture.CreateAsync(context.CancellationToken);
        ReleasePreparationResult result = await fixture.RunAsync(context.CancellationToken);

        Assert.IsEmpty(result.Errors, string.Join("; ", result.Errors));
        ReleaseAdapters.GithubRelease.ValidatePreparation(result);
        string version = result.Native["version"];
        Assert.AreEqual("buddy/image-occlusion-editor/v" + version, result.Native["tag"]);
        CollectionAssert.AreEquivalent(new[]
        {
            "ImageOcclusionEditor-" + version + "-win-x64-setup.exe",
            "ImageOcclusionEditor-" + version + "-win-x64-portable.zip",
        }, result.Prepared.Files.Select(file => file.Name).ToArray());
        // Each product script runs once; both packages come from that one build.
        foreach (string script in new[] { "Update-LocalSvgEditor.ps1",
            "Publish-ImageOcclusionEditor.ps1", "Build-InnoInstaller.ps1" })
            Assert.ContainsSingle(result.Commands.Where(command =>
                command.Command.Arguments.Any(value => value.EndsWith(script,
                    StringComparison.Ordinal))));
        ReleaseCommand install = Assert.ContainsSingle(result.Commands.Where(command =>
            command.Check == "installer-consumer"));
        Assert.Contains("/VERYSILENT", install.Command.Arguments);
        Assert.Contains("/SUPPRESSMSGBOXES", install.Command.Arguments);
        foreach (ReleaseCommand command in result.Commands)
        {
            var environment = command.Command.Environment!;
            Assert.AreEqual(result.Prepared.Subject.SelectedRef, environment["GITHUB_REF"]);
            Assert.AreEqual(Revision.Length, environment["GITHUB_SHA"]!.Length);
            Assert.IsNull(environment["GITHUB_TOKEN"]);
            Assert.IsNull(environment["GH_TOKEN"]);
        }
        foreach (ReleaseFile file in result.Prepared.Files)
        {
            byte[] bytes = File.ReadAllBytes(Path.Combine(fixture.Scratch, file.Path));
            Assert.AreEqual(file.Sha256, Convert.ToHexStringLower(SHA256.HashData(bytes)));
        }
        // The portable package carries exactly the published tree.
        using ZipArchive archive = ZipFile.OpenRead(Path.Combine(fixture.Scratch,
            result.Prepared.Files.Single(file => file.Kind == "portable-zip").Path));
        CollectionAssert.AreEquivalent(PreparationFixture.Published.Keys.ToArray(),
            archive.Entries.Select(entry => entry.FullName).ToArray());
    }

    [TestMethod]
    [DataRow(false, true, null, null, 0, "native-input")]
    [DataRow(true, true, "svg-edit/index.html", null, 0, "contents")]
    [DataRow(true, true, null, null, 5, "installer-consumer")]
    [DataRow(true, true, null, "ImageOcclusionEditor.exe", 0, "installer-consumer")]
    [DataRow(true, false, null, null, 0, "native-input")]
    public async Task PreparationStopsAtFirstUnqualifiedCheck(bool windows, bool publicRelease,
        string? missingBuildFile, string? missingInstalledFile, int installerExit, string failed)
    {
        using var fixture = await PreparationFixture.CreateAsync(context.CancellationToken);
        fixture.Windows = windows;
        fixture.PublicRelease = publicRelease;
        fixture.MissingBuildFile = missingBuildFile;
        fixture.MissingInstalledFile = missingInstalledFile;
        fixture.InstallerExit = installerExit;
        if (!publicRelease) fixture.Subject = Subject(official: true) with
        { Revision = fixture.Subject.Revision };
        ReleasePreparationResult result = await fixture.RunAsync(context.CancellationToken);

        Assert.IsNotEmpty(result.Errors);
        ReleaseCheck[] checks = result.Prepared.Checks;
        Assert.AreEqual(ReleaseCheckStatus.Failed, checks.Single(check => check.Id == failed)
            .Status);
        int index = Array.IndexOf(GithubReleasePreparation.Required, failed);
        Assert.IsTrue(checks.Skip(index + 1).All(check =>
            check.Status == ReleaseCheckStatus.Skipped));
        Assert.IsEmpty(result.Prepared.Files);
        Assert.ThrowsExactly<InvalidDataException>(() =>
            ReleaseAdapters.GithubRelease.ValidatePreparation(result));
    }

    [TestMethod]
    [DoNotParallelize]
    [DataRow(false)]
    [DataRow(true)]
    public void AbsentReleaseIsCreatedOnceThenReadBackByteForByte(bool official)
    {
        using var github = new FakeGithub();
        using var originals = new Originals();
        string preparation = originals.Save("prepared.json", Preparation(official),
            TransferJson.Default.ReleasePreparationResult);
        var (initial, initialPath) = Execute("observe", ["release", "observe-github-release",
            preparation, originals.Root], TransferJson.Default.ReleaseObservationResult);
        Assert.IsTrue(initial.Observation.Files.All(file =>
            file.State == ReleaseFileState.Absent));

        var (publication, publicationPath) = Execute("publish",
            ["release", "publish-github-release", preparation, originals.Root, initialPath],
            TransferJson.Default.ReleasePublicationResult);
        Assert.IsEmpty(publication.Errors);
        Assert.IsTrue(publication.Steps is
            [{ Kind: "container", Acknowledged: true }, { Kind: "upload", Target: "installer" },
            { Kind: "upload", Target: "portable" }]);
        Assert.AreEqual(Revision, github.TagCommit);
        Assert.AreEqual((official ? "release/" : "buddy/") + "image-occlusion-editor/v" +
            Version, github.Release!.Tag);
        Assert.AreEqual(!official, github.Release!.Prerelease);
        Assert.AreEqual("image-occlusion-editor v" + Version, github.Release.Name);
        Assert.AreEqual("### Added\n\n- Prepared release notes.", github.Release.Body);
        Assert.AreEqual(official ? null : "false", github.Release.MakeLatest);

        var (final, finalPath) = Execute("verify", ["release", "observe-github-release",
            preparation, originals.Root], TransferJson.Default.ReleaseObservationResult);
        Assert.IsTrue(final.Observation.Files.All(file => file.State == ReleaseFileState.Exact));
        var (completion, _) = Execute("complete",
            ["release", "complete-github-release", preparation, initialPath, finalPath,
                publicationPath], TransferJson.Default.ReleaseCompletionResult);
        Assert.AreEqual(ReleaseBusinessState.Satisfied, completion.Outcome.State,
            string.Join("; ", completion.Outcome.Reasons));
        Assert.IsTrue(completion.MutationAttempted);
        Assert.IsTrue(github.Requests.Where(request => request.Method == HttpMethod.Post)
            .All(request => request.Headers.Authorization?.ToString() ==
                "Bearer controlled-token"));

        (T Result, string Path) Execute<T>(string phase, string[] arguments, JsonTypeInfo<T> type)
        {
            string? previous = Environment.GetEnvironmentVariable("GITHUB_TOKEN");
            try
            {
                Environment.SetEnvironmentVariable("GITHUB_TOKEN", "controlled-token");
                using var output = new StringWriter();
                Assert.AreEqual(0, ReleaseCli.Run(arguments, output,
                    new(HttpClientFactory: github.CreateClient)));
                string path = Path.Combine(originals.Root, phase + ".json");
                File.WriteAllText(path, output.ToString());
                return (ReleaseCli.Read(path, type), path);
            }
            finally
            {
                Environment.SetEnvironmentVariable("GITHUB_TOKEN", previous);
            }
        }
    }

    [TestMethod]
    public async Task IdenticalExistingReleaseIsSatisfiedWithoutWrites()
    {
        using var github = new FakeGithub();
        github.Publish(Revision, prerelease: true, ("setup", Setup), ("portable", Portable));
        ReleasePreparationResult preparation = Preparation(false);
        PreparedRelease prepared = preparation.Prepared;
        ReleaseObservationResult observed = await github.Destination().ObserveAsync(
            DestinationBindings.GithubRelease(prepared), context.CancellationToken);

        Assert.IsTrue(observed.Observation.Files.All(file =>
            file.State == ReleaseFileState.Exact));
        Assert.IsEmpty(Planned(preparation, observed));
        ReleaseCompletionResult completion = ReleaseEngine.Complete(ReleaseAdapters.GithubRelease,
            preparation, observed,
            observed, null);
        Assert.AreEqual(ReleaseBusinessState.Satisfied, completion.Outcome.State);
        Assert.IsFalse(completion.MutationAttempted);
        Assert.IsFalse(github.Requests.Any(request => request.Method != HttpMethod.Get));
        // Served asset bytes are downloaded, not trusted from metadata.
        Assert.HasCount(2, github.Requests.Where(request =>
            request.Headers.Accept.Any(value => value.MediaType == "application/octet-stream")));
    }

    private static readonly string[] ExpectedChromeWrite = ["upload chrome-zip", "publish"];
    private static readonly string[] ExpectedChromeAnchorWrites =
    [
        "create release release/steam-account-history-to-csv/v1.2.0",
        "upload steam-account-history-to-csv-1.2.0-chrome.zip",
    ];

    [TestMethod]
    [DoNotParallelize]
    public void OfficialAnchorOrdersPrimaryFirstSharesMultiStoreReleaseAndFoldsCompletion()
    {
        using var github = new FakeGithub();
        using var root = new Originals();
        const string StoreVersion = "1.2.0.7";
        const string SemVer = "1.2.0";
        const string Tag = "release/steam-account-history-to-csv/v" + SemVer;
        const string Notes = "### Added\n\n- Store changelog.";
        const string Prefix = "originals/steam-account-history-to-csv-" + SemVer + "-";
        const string ChromePath = Prefix + "chrome.zip";
        const string FirefoxPath = Prefix + "firefox.zip";
        const string SourcesPath = Prefix + "sources.zip";
        byte[] chromeBytes = "PK chrome"u8.ToArray();
        byte[] firefoxBytes = "PK firefox"u8.ToArray();
        byte[] sourcesBytes = "PK sources"u8.ToArray();
        File.WriteAllBytes(Path.Combine(root.Root, ChromePath), chromeBytes);
        File.WriteAllBytes(Path.Combine(root.Root, FirefoxPath), firefoxBytes);
        File.WriteAllBytes(Path.Combine(root.Root, SourcesPath), sourcesBytes);

        // 1. Dry-run reports both the primary store write and the GitHub Release anchor.
        ReleasePreparationResult chromeDry = StorePrep("chrome-web-store", dryRun: true,
            [StoreFile("chrome-zip", "chrome-extension-zip", StoreVersion,
                ChromePath, chromeBytes)],
            [AnchorFile("chrome-zip", "chrome-extension-zip", "chrome.zip",
                ChromePath, chromeBytes)],
            ["steam-account-history-to-csv-1.2.0-firefox.zip",
                "steam-account-history-to-csv-1.2.0-sources.zip",
                "steam-account-history-to-csv-1.2.0-edge.zip"]);
        string chromeDryPath = root.Save("chrome-dry.json", chromeDry,
            TransferJson.Default.ReleasePreparationResult);
        string chromeDryObs = root.Save("chrome-dry-obs.json",
            BrowserStoreDestinationAdapter.Unobserved(chromeDry),
            TransferJson.Default.ReleaseObservationResult);
        string chromeDryAnchorObs = Path.Combine(root.Root, "chrome-dry-anchor.json");
        PreparedGithubAnchor originalAnchor = chromeDry.Prepared.Anchor!;
        foreach (PreparedGithubAnchor foreign in new[]
                 {
                     originalAnchor with { AllowedSiblingAssets = ["foreign.zip"] },
                     originalAnchor with
                     {
                         Assets = [originalAnchor.Assets[0] with { Name = "foreign.zip" }]
                     },
                     originalAnchor with
                     {
                         Assets =
                         [
                             originalAnchor.Assets[0] with
                             {
                                 Path = FirefoxPath,
                                 Size = firefoxBytes.Length,
                                 Sha256 = Convert.ToHexStringLower(SHA256.HashData(firefoxBytes))
                             }
                         ]
                     },
                 })
        {
            string path = root.Save("foreign.json", chromeDry with
            { Prepared = chromeDry.Prepared with { Anchor = foreign } },
                TransferJson.Default.ReleasePreparationResult);
            Assert.ThrowsExactly<InvalidDataException>(() => RunCli(
                ["release", "observe-github-anchor", path, root.Root, chromeDryAnchorObs]));
        }
        Assert.IsEmpty(github.Requests);
        Assert.AreEqual(0, RunCli(["release", "observe-github-anchor", chromeDryPath,
            root.Root, chromeDryAnchorObs]));
        ReleaseDryRun dry = RunJson(["release", "describe-browser-store", chromeDryPath,
            chromeDryObs, chromeDryAnchorObs], TransferJson.Default.ReleaseDryRun);
        Assert.IsTrue(dry.Ready);
        CollectionAssert.AreEqual(ExpectedChromeWrite, dry.HypotheticalWrites);
        CollectionAssert.AreEqual(ExpectedChromeAnchorWrites, dry.HypotheticalAnchorWrites);

        // 2. Primary-before-anchor: absent/unacknowledged primary blocks anchor writes completely.
        ReleasePreparationResult chromeLive = chromeDry with
        {
            Prepared = chromeDry.Prepared with
            {
                Subject = chromeDry.Prepared.Subject with { DryRun = false }
            }
        };
        string chromePrepPath = root.Save("chrome-prep.json", chromeLive,
            TransferJson.Default.ReleasePreparationResult);
        ReleaseObservationResult chromeInitial = StoreObserved(chromeLive, StoreState.Absent);
        string chromeInitialPath = root.Save("chrome-initial.json", chromeInitial,
            TransferJson.Default.ReleaseObservationResult);
        string chromeAnchorInitialPath = Path.Combine(root.Root, "chrome-anchor-initial.json");
        Assert.AreEqual(0, RunCli(["release", "observe-github-anchor", chromePrepPath,
            root.Root, chromeAnchorInitialPath]));
        AssertGate("-", false);
        Assert.ThrowsExactly<InvalidDataException>(() => RunCli(
            ["release", "publish-github-anchor", chromePrepPath, root.Root, chromeInitialPath,
                chromeAnchorInitialPath, "-"]));
        Assert.IsFalse(github.Requests.Any(request => request.Method == HttpMethod.Post));

        // 3. Chrome Web Store PublishAsync returns After = null after acknowledged upload +
        // publish steps; verify-result performs the read-only observation later.
        const string ChromeAbsentBody = "{\"publishedItemRevisionStatus\":{\"state\":" +
            "\"PUBLISHED\",\"distributionChannels\":[{\"crxVersion\":\"1.2.0.6\"}]}}";
        using var chromeFailHttp = new ScriptedHttpHandler((_, call) => call switch
        {
            0 => new(HttpStatusCode.OK) { Content = new StringContent(ChromeAbsentBody) },
            1 => new(HttpStatusCode.OK)
            { Content = new StringContent("""{"uploadState":"SUCCEEDED"}""") },
            _ => new(HttpStatusCode.InternalServerError) { Content = new StringContent("{}") },
        });
        using var chromeFailClient = new HttpClient(chromeFailHttp);
        ReleasePublicationResult chromeFailedPub = RunJson(
            ["release", "publish-browser-store", chromePrepPath, root.Root, chromeInitialPath],
            TransferJson.Default.ReleasePublicationResult, expectedExit: 1,
            storeFactory: (prep, _, _) => new ChromeWebStore(chromeFailClient,
                prep.Prepared.Subject, prep.Target!, StoreVersion, "token"));
        string chromeFailedPubPath = root.Save("chrome-failed-pub.json", chromeFailedPub,
            TransferJson.Default.ReleasePublicationResult);
        AssertGate(chromeFailedPubPath, false);
        Assert.ThrowsExactly<InvalidDataException>(() => RunCli(
            ["release", "publish-github-anchor", chromePrepPath, root.Root, chromeInitialPath,
                chromeAnchorInitialPath, chromeFailedPubPath]));
        Assert.IsFalse(github.Requests.Any(request => request.Method == HttpMethod.Post));

        using var chromeOkHttp = new ScriptedHttpHandler((_, call) => call switch
        {
            0 => new(HttpStatusCode.OK) { Content = new StringContent(ChromeAbsentBody) },
            1 => new(HttpStatusCode.OK)
            { Content = new StringContent("""{"uploadState":"SUCCEEDED"}""") },
            _ => new(HttpStatusCode.OK)
            { Content = new StringContent("""{"state":"PENDING_REVIEW"}""") },
        });
        using var chromeOkClient = new HttpClient(chromeOkHttp);
        ReleasePublicationResult chromePub = RunJson(
            ["release", "publish-browser-store", chromePrepPath, root.Root, chromeInitialPath],
            TransferJson.Default.ReleasePublicationResult,
            storeFactory: (prep, _, _) => new ChromeWebStore(chromeOkClient,
                prep.Prepared.Subject, prep.Target!, StoreVersion, "token"));
        Assert.IsNull(chromePub.After);
        string chromePubPath = root.Save("chrome-pub.json", chromePub,
            TransferJson.Default.ReleasePublicationResult);
        AssertGate(chromePubPath, true);
        ReleaseObservationResult chromePending = StoreObserved(chromeLive, StoreState.InReview);
        string chromePendingPath = root.Save("chrome-pending.json", chromePending,
            TransferJson.Default.ReleaseObservationResult);

        // Missing anchor publication record when anchor writes were needed leaves Unknown (exit 1).
        ReleaseCompletionResult missingAnchor = RunJson(["release", "complete-browser-store",
            chromePrepPath, chromeInitialPath, chromePendingPath, chromePubPath,
            chromeAnchorInitialPath, chromeAnchorInitialPath, "-"],
            TransferJson.Default.ReleaseCompletionResult, expectedExit: 1);
        Assert.AreEqual(ReleaseBusinessState.Unknown, missingAnchor.Outcome.State);

        ReleasePublicationResult chromeAnchorPub = RunJson(["release", "publish-github-anchor",
            chromePrepPath, root.Root, chromeInitialPath, chromeAnchorInitialPath, chromePubPath],
            TransferJson.Default.ReleasePublicationResult);
        Assert.IsEmpty(chromeAnchorPub.Errors);
        Assert.AreEqual(Tag, github.Release!.Tag);
        Assert.AreEqual(Revision, github.TagCommit);
        Assert.IsFalse(github.Release.Prerelease);
        Assert.AreEqual(Notes, github.Release.Body);
        string chromeAnchorPubPath = root.Save("chrome-anchor-pub.json", chromeAnchorPub,
            TransferJson.Default.ReleasePublicationResult);
        string chromeAnchorFinalPath = Path.Combine(root.Root, "chrome-anchor-final.json");
        Assert.AreEqual(0, RunCli(["release", "observe-github-anchor", chromePrepPath,
            root.Root, chromeAnchorFinalPath]));
        ReleaseCompletionResult chromeCompleted = RunJson(["release", "complete-browser-store",
            chromePrepPath, chromeInitialPath, chromePendingPath, chromePubPath,
            chromeAnchorInitialPath, chromeAnchorFinalPath, chromeAnchorPubPath],
            TransferJson.Default.ReleaseCompletionResult);
        Assert.AreEqual(ReleaseBusinessState.Satisfied, chromeCompleted.Outcome.State);

        // Verification may lose the primary receipt the gate used, independently
        // of anchor delivery.
        foreach (bool deliveredAnchor in new[] { true, false })
        {
            ReleaseCompletionResult independentLoss = RunJson(["release", "complete-browser-store",
                chromePrepPath, chromeInitialPath, chromePendingPath, "-", chromeAnchorInitialPath,
                chromeAnchorFinalPath, deliveredAnchor ? chromeAnchorPubPath : "-"],
                TransferJson.Default.ReleaseCompletionResult, expectedExit: 1);
            Assert.AreEqual(ReleaseBusinessState.Unknown, independentLoss.Outcome.State);
            Assert.IsNull(independentLoss.Publication);
            Assert.AreEqual(
                deliveredAnchor ? true : (bool?)null, independentLoss.MutationAttempted);
            Assert.AreEqual(
                deliveredAnchor ? ReleaseBusinessState.Satisfied : ReleaseBusinessState.Unknown,
                independentLoss.AnchorOutcome!.State);
            if (deliveredAnchor)
                CollectionAssert.AreEqual(
                    chromeAnchorPub.Steps, independentLoss.AnchorPublication!.Steps);
            else Assert.IsNull(independentLoss.AnchorPublication);
        }

        // 4. Sibling store (Firefox) on anchor-repair rerun (primary already Published inside
        // publisher with no store writes) tolerates Chrome's existing asset and uploads only
        // Firefox's two zips to the shared release.
        ReleasePreparationResult firefoxLive = StorePrep("firefox-amo", dryRun: false,
            [StoreFile("firefox-zip", "firefox-extension-zip", StoreVersion,
                FirefoxPath, firefoxBytes),
                StoreFile("firefox-sources", "firefox-source-zip", StoreVersion,
                    SourcesPath, sourcesBytes)],
            [AnchorFile("firefox-zip", "firefox-extension-zip", "firefox.zip",
                FirefoxPath, firefoxBytes),
                AnchorFile("firefox-sources", "firefox-source-zip", "sources.zip",
                    SourcesPath, sourcesBytes)],
            ["steam-account-history-to-csv-1.2.0-chrome.zip",
                "steam-account-history-to-csv-1.2.0-edge.zip"]);
        string firefoxPrepPath = root.Save("firefox-prep.json", firefoxLive,
            TransferJson.Default.ReleasePreparationResult);
        ReleaseObservationResult firefoxInitial =
            BrowserStoreDestinationAdapter.Unobserved(firefoxLive);
        string firefoxInitialPath = root.Save("firefox-initial.json", firefoxInitial,
            TransferJson.Default.ReleaseObservationResult);
        ReleaseObservationResult firefoxPublished = StoreObserved(firefoxLive,
            StoreState.Published);
        string firefoxUnverifiedPubPath = root.Save("firefox-unverified-pub.json",
            new ReleasePublicationResult(firefoxLive.Prepared.Subject, firefoxInitial,
                [ReleaseWriteStep.FromStore("upload", true, "Uploaded."),
                    ReleaseWriteStep.FromStore("publish", true, "Published.")],
                null, []),
            TransferJson.Default.ReleasePublicationResult);
        string firefoxAnchorInitialPath = Path.Combine(root.Root, "firefox-anchor-initial.json");
        Assert.AreEqual(0, RunCli(["release", "observe-github-anchor", firefoxPrepPath,
            root.Root, firefoxAnchorInitialPath]));
        Assert.ThrowsExactly<InvalidDataException>(() => RunCli(
            ["release", "publish-github-anchor", firefoxPrepPath, root.Root, firefoxInitialPath,
                firefoxAnchorInitialPath, firefoxUnverifiedPubPath]));
        string firefoxRejectedPubPath = root.Save("firefox-rejected-pub.json",
            new ReleasePublicationResult(firefoxLive.Prepared.Subject,
                StoreObserved(firefoxLive, StoreState.Absent),
                [ReleaseWriteStep.FromStore("upload", true, "Package upload validated."),
                    ReleaseWriteStep.FromStore("create-version", false,
                        "Version create status 409.")],
                StoreObserved(firefoxLive, StoreState.InReview),
                ["create-version: Version create status 409."]),
            TransferJson.Default.ReleasePublicationResult);
        Assert.ThrowsExactly<InvalidDataException>(() => RunCli(
            ["release", "publish-github-anchor", firefoxPrepPath, root.Root, firefoxInitialPath,
                firefoxAnchorInitialPath, firefoxRejectedPubPath]));
        ReleaseCompletionResult firefoxMissingAnchor = RunJson(
            ["release", "complete-browser-store", firefoxPrepPath, firefoxInitialPath, "-",
                firefoxRejectedPubPath, firefoxAnchorInitialPath, firefoxAnchorInitialPath, "-"],
            TransferJson.Default.ReleaseCompletionResult, expectedExit: 1);
        Assert.AreEqual(ReleaseBusinessState.Unknown, firefoxMissingAnchor.Outcome.State);
        Assert.AreEqual(ReleaseBusinessState.Unknown, firefoxMissingAnchor.AnchorOutcome!.State);
        string firefoxPubPath = root.Save("firefox-pub.json", new ReleasePublicationResult(
            firefoxLive.Prepared.Subject, firefoxPublished, [], firefoxPublished, []),
            TransferJson.Default.ReleasePublicationResult);
        int releaseCreatesBefore = github.Requests.Count(request =>
            request.Method == HttpMethod.Post &&
            request.Uri.AbsolutePath == "/repos/hcoona/three/releases");

        ReleasePublicationResult firefoxAnchorPub = RunJson(["release", "publish-github-anchor",
            firefoxPrepPath, root.Root, firefoxInitialPath, firefoxAnchorInitialPath,
            firefoxPubPath],
            TransferJson.Default.ReleasePublicationResult);
        Assert.IsEmpty(firefoxAnchorPub.Errors);
        Assert.AreEqual(releaseCreatesBefore, github.Requests.Count(request =>
            request.Method == HttpMethod.Post &&
            request.Uri.AbsolutePath == "/repos/hcoona/three/releases"));
        Assert.HasCount(3, github.Release.Assets);
        string firefoxAnchorPubPath = root.Save("firefox-anchor-pub.json", firefoxAnchorPub,
            TransferJson.Default.ReleasePublicationResult);
        string firefoxAnchorFinalPath = Path.Combine(root.Root, "firefox-anchor-final.json");
        Assert.AreEqual(0, RunCli(["release", "observe-github-anchor", firefoxPrepPath,
            root.Root, firefoxAnchorFinalPath]));
        ReleaseCompletionResult firefoxCompleted = RunJson(["release", "complete-browser-store",
            firefoxPrepPath, firefoxInitialPath, "-", firefoxPubPath,
            firefoxAnchorInitialPath, firefoxAnchorFinalPath, firefoxAnchorPubPath],
            TransferJson.Default.ReleaseCompletionResult);
        Assert.AreEqual(ReleaseBusinessState.Satisfied, firefoxCompleted.Outcome.State);

        // 5. Empty, null or altered Official release notes fail closed even when bytes match.
        foreach (string? badNotes in new string?[] { null, "", "### Added\n\n- Tampered notes." })
        {
            github.SetBody(badNotes);
            string badBodyObsPath = Path.Combine(root.Root, "firefox-anchor-bad-body.json");
            Assert.AreEqual(1, RunCli(["release", "observe-github-anchor", firefoxPrepPath,
                root.Root, badBodyObsPath]));
            ReleaseObservationResult badBodyObs = ReleaseCli.Read(badBodyObsPath,
                TransferJson.Default.ReleaseObservationResult);
            Assert.IsTrue(badBodyObs.Observation.Files.All(file =>
                file.State == ReleaseFileState.Conflict));
            string chromeBadBodyObsPath = Path.Combine(root.Root, "chrome-dry-bad-body.json");
            Assert.AreEqual(1, RunCli(["release", "observe-github-anchor", chromeDryPath,
                root.Root, chromeBadBodyObsPath]));
            ReleaseDryRun blockedDry = RunJson(["release", "describe-browser-store",
                chromeDryPath, chromeDryObs, chromeBadBodyObsPath],
                TransferJson.Default.ReleaseDryRun, expectedExit: 1);
            Assert.IsFalse(blockedDry.Ready);
            ReleaseCompletionResult badCompleted = RunJson(["release", "complete-browser-store",
                firefoxPrepPath, firefoxInitialPath, "-", firefoxPubPath,
                firefoxAnchorInitialPath, badBodyObsPath, firefoxAnchorPubPath],
                TransferJson.Default.ReleaseCompletionResult, expectedExit: 1);
            Assert.AreEqual(ReleaseBusinessState.Unsatisfied, badCompleted.Outcome.State);
        }
        github.SetBody(Notes);
        Assert.AreEqual(0, RunCli(["release", "observe-github-anchor", firefoxPrepPath,
            root.Root, firefoxAnchorFinalPath]));

        // 6. Foreign non-sibling asset still triggers Conflict.
        github.AddAsset("notes.txt", "uploaded", [9]);
        string conflictAnchorPath = Path.Combine(root.Root, "firefox-anchor-conflict.json");
        Assert.AreEqual(1, RunCli(["release", "observe-github-anchor", firefoxPrepPath,
            root.Root, conflictAnchorPath]));
        ReleaseObservationResult conflictObs = ReleaseCli.Read(conflictAnchorPath,
            TransferJson.Default.ReleaseObservationResult);
        Assert.IsTrue(conflictObs.Observation.Files.All(file =>
            file.State == ReleaseFileState.Conflict));
        ReleaseCompletionResult lostPrimary = RunJson(["release", "complete-browser-store",
            firefoxPrepPath, firefoxInitialPath, "-", "-", firefoxAnchorInitialPath,
            conflictAnchorPath, "-"], TransferJson.Default.ReleaseCompletionResult,
            expectedExit: 1);
        Assert.AreEqual(ReleaseBusinessState.Unsatisfied, lostPrimary.Outcome.State);
        Assert.IsNull(lostPrimary.MutationAttempted);

        // The Firefox review allowed both uploads to the shared release, not its recreation.
        github.DeleteRelease();
        int writesBefore = github.Requests.Count(request => request.Method != HttpMethod.Get);
        ReleasePublicationResult stopped = RunJson(["release", "publish-github-anchor",
            firefoxPrepPath, root.Root, firefoxInitialPath, firefoxAnchorInitialPath,
            firefoxPubPath], TransferJson.Default.ReleasePublicationResult, expectedExit: 1);
        Assert.IsEmpty(stopped.Steps);
        Assert.Contains("enlarge", Assert.ContainsSingle(stopped.Errors));
        Assert.AreEqual(writesBefore, github.Requests.Count(request =>
            request.Method != HttpMethod.Get));
        string unreviewedCreate = root.Save("firefox-unreviewed-create.json",
            stopped with { Steps = [chromeAnchorPub.Steps[0]] },
            TransferJson.Default.ReleasePublicationResult);
        Assert.ThrowsExactly<InvalidDataException>(() => RunCli(
            ["release", "complete-browser-store", firefoxPrepPath, firefoxInitialPath, "-",
                firefoxPubPath, firefoxAnchorInitialPath, "-", unreviewedCreate]));

        static ReleaseFile StoreFile(string output, string kind, string version, string path,
            byte[] bytes) =>
            new("browser-extensions", output, kind, "steam-account-history-to-csv", version, path,
                bytes.LongLength, Convert.ToHexStringLower(SHA256.HashData(bytes)));

        static ReleaseFile AnchorFile(string output, string kind, string suffix, string path,
            byte[] bytes) =>
            new("browser-extensions", output, kind,
                "steam-account-history-to-csv-" + SemVer + "-" + suffix, SemVer, path,
                bytes.LongLength, Convert.ToHexStringLower(SHA256.HashData(bytes)));

        ReleasePreparationResult StorePrep(string store, bool dryRun, ReleaseFile[] files,
            ReleaseFile[] anchorFiles, string[] siblings)
        {
            string[] required = ["native-input", "build", "contents", "consumer",
                "original-bytes"];
            var subject = new ReleaseSubject(Revision, "refs/heads/main",
                "steam-account-history-to-csv",
                BrowserStorePreparation.DefaultUnit.Declaration, "official", store, dryRun);
            var target = new BrowserStoreTarget(store, "item-id",
                store == "chrome-web-store" ? "publisher-id" : null);
            return new(new(subject, files, required,
                [.. required.Select(id => new ReleaseCheck(id, ReleaseCheckStatus.Passed))],
                Anchor: new(anchorFiles, Notes, siblings),
                ReleaseNotes: Notes),
                new(StringComparer.Ordinal),
                [new("build", new("pnpm", root.Root, ["run", "zip"], 600),
                    new(NativeTermination.Exited, 0, "", "", 0.1, null))],
                [], Target: target);
        }

        static ReleaseObservationResult StoreObserved(ReleasePreparationResult preparation,
            StoreState state) =>
            StoreHttp.Observation(preparation.Prepared.Subject, preparation.Target!, StoreVersion,
                state, [], []);

        void AssertGate(string receipt, bool permitted)
        {
            using var output = new StringWriter();
            Assert.AreEqual(0, ReleaseCli.Run(["release", "may-publish-github-anchor",
                chromePrepPath, chromeInitialPath, chromeAnchorInitialPath, receipt], output));
            Assert.AreEqual(permitted ? "true" : "false", output.ToString().Trim());
        }

        int RunCli(string[] arguments)
        {
            string? previous = Environment.GetEnvironmentVariable("GITHUB_TOKEN");
            try
            {
                Environment.SetEnvironmentVariable("GITHUB_TOKEN", "controlled-token");
                using var output = new StringWriter();
                return ReleaseCli.Run(arguments, output,
                    new(HttpClientFactory: github.CreateClient))!.Value;
            }
            finally
            {
                Environment.SetEnvironmentVariable("GITHUB_TOKEN", previous);
            }
        }

        T RunJson<T>(string[] arguments, JsonTypeInfo<T> type, int expectedExit = 0,
            Func<ReleasePreparationResult, bool, HttpClient, IBrowserStore>? storeFactory = null)
        {
            string? previous = Environment.GetEnvironmentVariable("GITHUB_TOKEN");
            try
            {
                Environment.SetEnvironmentVariable("GITHUB_TOKEN", "controlled-token");
                using var output = new StringWriter();
                Assert.AreEqual(expectedExit, ReleaseCli.Run(arguments, output,
                    new(HttpClientFactory: github.CreateClient,
                        BrowserStoreFactory: storeFactory)));
                return JsonSerializer.Deserialize(output.ToString(), type)!;
            }
            finally
            {
                Environment.SetEnvironmentVariable("GITHUB_TOKEN", previous);
            }
        }
    }

    [TestMethod]
    [DataRow("FreshUpload")]
    [DataRow("AlreadyAvailable")]
    [DataRow("MatchingTagOnly")]
    [DataRow("PartialAssetUpload")]
    [DataRow("ConflictingTag")]
    public void OfficialNuGetAnchorUsesVerifiedCoordinateAndSelectedCommit(string scenario)
    {
        using var fixture = new NuGetReleaseTestFixture(official: true);
        using var github = new FakeGithub
        {
            RejectWrite = scenario == "PartialAssetUpload" ? 2 : null,
        };
        PreparedRelease prepared = fixture.Prepared;
        ReleaseFile package = Assert.ContainsSingle(prepared.Files);
        string tag = GithubReleaseUnit.Tag(prepared.Subject, package.Version);
        if (scenario == "ConflictingTag") github.SetTag(tag, new string('b', 40));
        if (scenario == "MatchingTagOnly") github.SetTag(tag, prepared.Subject.Revision);
        string preparation = fixture.Write("preparation.json", fixture.Preparation,
            TransferJson.Default.ReleasePreparationResult);
        ReleaseObservationResult available = fixture.Observe(ReleaseFileState.Available);
        ReleaseObservationResult absent = fixture.Observe(ReleaseFileState.Absent);
        string verified = fixture.Write("verified.json", available,
            TransferJson.Default.ReleaseObservationResult);
        string absentPath = fixture.Write("absent.json", absent,
            TransferJson.Default.ReleaseObservationResult);
        string receipt = "-";
        string initial = verified;
        if (scenario == "FreshUpload")
        {
            initial = absentPath;
            receipt = fixture.Write("nuget-receipt.json",
                new ReleasePublicationResult(prepared.Subject, absent,
                    [ReleaseWriteStep.FromPush(package.Output, new(true, false, null, 1))],
                    absent, []), TransferJson.Default.ReleasePublicationResult);
        }

        string anchorInitial = Path.Combine(fixture.Root, "anchor-initial.json");
        bool conflict = scenario == "ConflictingTag";
        Run(conflict ? 1 : 0, "observe-github-anchor", preparation, fixture.Root, anchorInitial);
        Gate("-", false);
        Gate(absentPath, false);
        Assert.ThrowsExactly<InvalidDataException>(() => Run(1, "publish-github-anchor",
            preparation, fixture.Root, initial, anchorInitial, receipt, absentPath));
        Gate(verified, !conflict);

        if (conflict)
        {
            Complete(anchorInitial, anchorInitial, "-", 1, ReleaseBusinessState.Unsatisfied);
            Assert.IsFalse(github.Requests.Any(request => request.Method == HttpMethod.Post));
            return;
        }

        bool partial = scenario == "PartialAssetUpload";
        string anchorReceipt = Publish(partial ? 1 : 0, anchorInitial);
        string anchorFinal = Path.Combine(fixture.Root, "anchor-final.json");
        Run(0, "observe-github-anchor", preparation, fixture.Root, anchorFinal);
        if (partial)
        {
            Complete(anchorInitial, anchorFinal, anchorReceipt, 1,
                ReleaseBusinessState.Unknown);
            // A fresh same-revision request uploads only the missing asset.
            anchorInitial = anchorFinal;
            anchorFinal = Path.Combine(fixture.Root, "recovered.json");
            Gate(verified, true);
            anchorReceipt = Publish(0, anchorInitial);
            Run(0, "observe-github-anchor", preparation, fixture.Root, anchorFinal);
        }
        Complete(anchorInitial, anchorFinal, anchorReceipt, 0, ReleaseBusinessState.Satisfied);
        Assert.AreEqual(tag, github.Release!.Tag);
        Assert.AreEqual(prepared.Subject.Revision, github.TagCommit);
        Assert.AreEqual(prepared.Anchor!.ReleaseNotes, github.Release.Body);
        Assert.AreEqual("false", github.Release.MakeLatest);
        Assert.IsFalse(github.Release.Prerelease);
        FakeGithub.Asset asset = Assert.ContainsSingle(github.Release.Assets);
        Assert.AreEqual(Path.GetFileName(package.Path), asset.Name);
        CollectionAssert.AreEqual(File.ReadAllBytes(fixture.Archive), asset.Bytes);
        Assert.HasCount(partial ? 3 : 2, github.Requests.Where(request =>
            request.Method == HttpMethod.Post));

        // A subsequent live request observes both destinations exact and performs no writes.
        initial = verified;
        receipt = "-";
        anchorInitial = anchorFinal;
        Gate(verified, false);
        Assert.AreEqual(false, Complete(anchorFinal, anchorFinal, "-", 0,
            ReleaseBusinessState.Satisfied).MutationAttempted);

        void Gate(string proof, bool allowed) =>
            Assert.AreEqual(allowed ? "true" : "false", Run(0, "may-publish-github-anchor",
                preparation, initial, anchorInitial, receipt, proof).Trim());

        string Publish(int status, string anchor) => fixture.WriteText("anchor-receipt.json",
            Run(status, "publish-github-anchor", preparation, fixture.Root, initial,
                anchor, receipt, verified));

        ReleaseCompletionResult Complete(string before, string after, string publication,
            int exit, ReleaseBusinessState state)
        {
            ReleaseCompletionResult result = JsonSerializer.Deserialize(
                Run(exit, "complete-nuget", preparation, initial, verified, receipt,
                    before, after, publication), TransferJson.Default.ReleaseCompletionResult)!;
            Assert.AreEqual(state, result.Outcome.State);
            Assert.AreEqual(state, result.AnchorOutcome!.State);
            return result;
        }

        string Run(int expectedExit, params string[] arguments)
        {
            using var output = new StringWriter();
            Assert.AreEqual(expectedExit, ReleaseCli.Run(["release", .. arguments], output,
                new(HttpClientFactory: github.CreateClient, Environment: name =>
                    name == "GITHUB_TOKEN" ? "controlled-token" : null)), output.ToString());
            return output.ToString();
        }
    }

    [TestMethod]
    [DataRow("MZ controlled setuq")]
    [DataRow("MZ other")]
    public async Task ExistingDifferentOriginalIsNeverOverwritten(string bytes) =>
        await AssertNoMutationAsync(github => github.Publish(Revision, prerelease: true,
            ("setup", Encoding.ASCII.GetBytes(bytes))), ReleaseFileState.Conflict);

    [TestMethod]
    [DataRow("notes.txt", "uploaded", "Conflict")]
    [DataRow("", "starter", "Unknown")]
    public async Task UnexpectedOrUnfinishedAssetsBlockPublication(string name, string state,
        string expected) => await AssertNoMutationAsync(github =>
        {
            github.Publish(Revision, prerelease: true, ("setup", Setup));
            github.AddAsset(name.Length == 0 ? Name("portable-zip") : name, state, Portable);
        }, Enum.Parse<ReleaseFileState>(expected));

    [TestMethod]
    [DataRow("bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb", false, true)]
    [DataRow(Revision, true, true)]
    [DataRow(Revision, false, false)]
    public async Task WrongTagOrChannelCannotMutateRelease(string commit, bool annotated,
        bool prerelease) => await AssertNoMutationAsync(github =>
        {
            github.Publish(commit, prerelease: true, ("setup", Setup));
            github.AnnotatedTag = annotated;
            if (!prerelease) github.MarkFullRelease();
        }, ReleaseFileState.Conflict);

    [TestMethod]
    public async Task UnavailableRepositoryCannotMutateRelease() =>
        await AssertNoMutationAsync(github => github.Unavailable = true, ReleaseFileState.Unknown);

    private async Task AssertNoMutationAsync(Action<FakeGithub> arrange,
        ReleaseFileState expected)
    {
        using var github = new FakeGithub();
        using var originals = new Originals();
        arrange(github);
        ReleasePreparationResult preparation = Preparation(false);
        PreparedRelease prepared = preparation.Prepared;
        GithubReleaseDestination destination = github.Destination();
        ReleaseObservationResult observed = await destination.ObserveAsync(
            DestinationBindings.GithubRelease(prepared),
            context.CancellationToken);

        Assert.Contains(expected, observed.Observation.Files.Select(file => file.State));
        Assert.ThrowsExactly<InvalidDataException>(() =>
            Planned(preparation, observed));
        await Assert.ThrowsExactlyAsync<InvalidDataException>(() => Publish(preparation,
            originals, observed, destination));
        ReleaseOutcome outcome = ReleaseCompletion.Evaluate(prepared, observed.Observation, []);
        Assert.AreNotEqual(ReleaseBusinessState.Satisfied, outcome.State);
        Assert.IsFalse(github.Requests.Any(request => request.Method != HttpMethod.Get));
    }

    [TestMethod]
    public async Task ExistingReleaseUploadsOnlyItsMissingAsset()
    {
        using var github = new FakeGithub();
        using var originals = new Originals();
        github.Publish(Revision, prerelease: true, ("setup", Setup));
        ReleasePreparationResult preparation = Preparation(false);
        PreparedRelease prepared = preparation.Prepared;
        GithubReleaseDestination destination = github.Destination();
        GithubReleaseTarget target = DestinationBindings.GithubRelease(prepared);
        ReleaseObservationResult initial = await destination.ObserveAsync(target,
            context.CancellationToken);
        string transfer = JsonSerializer.Serialize(initial,
            TransferJson.Default.ReleaseObservationResult);
        Assert.AreEqual(ContainerPresence.Present, initial.Container);
        Assert.DoesNotContain("releaseId", transfer);
        Assert.DoesNotContain($"/releases/{github.Release!.Id}/", transfer);
        JsonObject transported = JsonNode.Parse(transfer)!.AsObject();
        transported["releaseId"] = github.Release.Id;
        Assert.ThrowsExactly<JsonException>(() => transported.Deserialize(
            TransferJson.Default.ReleaseObservationResult));

        // The semantic prerequisite is unchanged, but the replacement has a different native ID.
        github.DeleteRelease();
        github.Publish(Revision, prerelease: true, ("setup", Setup));

        ReleasePublicationResult publication = await Publish(preparation, originals,
            JsonSerializer.Deserialize(transfer, TransferJson.Default.ReleaseObservationResult)!,
            github.Destination());
        ReleaseObservationResult final = await destination.ObserveAsync(target,
            context.CancellationToken);
        ReleaseCompletionResult result = ReleaseEngine.Complete(ReleaseAdapters.GithubRelease,
            preparation, initial,
            final, publication);

        Assert.IsNull(publication.Steps.SingleOrDefault(step => step.Kind == "container")?.Command);
        Assert.AreEqual("portable", Assert.ContainsSingle(publication.Uploads).Output);
        Assert.AreEqual("uploads.github.com", Assert.ContainsSingle(github.Requests.Where(
            request => request.Method == HttpMethod.Post)).Uri.Host);
        Assert.AreEqual(ReleaseBusinessState.Satisfied, result.Outcome.State);
        Assert.IsTrue(final.Observation.Files.All(file => file.State == ReleaseFileState.Exact));
    }

    [TestMethod]
    [DataRow(true)]
    [DataRow(false)]
    public async Task ReleaseWhoseTagWasDeletedIsNeverSatisfiedOrExtended(bool complete)
    {
        using var github = new FakeGithub();
        using var originals = new Originals();
        github.Publish(Revision, prerelease: true, complete
            ? [("setup", Setup), ("portable", Portable)] : [("setup", Setup)]);
        github.DeleteTag();
        ReleasePreparationResult preparation = Preparation(false);
        GithubReleaseDestination destination = github.Destination();
        ReleaseObservationResult observed = await destination.ObserveAsync(
            DestinationBindings.GithubRelease(preparation.Prepared), context.CancellationToken);

        // Exact assets alone do not bind the release to the prepared commit.
        Assert.IsTrue(observed.Observation.Files.All(file =>
            file.State == ReleaseFileState.Conflict));
        Assert.ThrowsExactly<InvalidDataException>(() =>
            Planned(preparation, observed));
        await Assert.ThrowsExactlyAsync<InvalidDataException>(() => Publish(preparation,
            originals, observed, destination));
        ReleaseCompletionResult blocked = ReleaseEngine.Complete(ReleaseAdapters.GithubRelease,
            preparation, observed, observed, null);
        Assert.AreEqual(ReleaseBusinessState.Unsatisfied, blocked.Outcome.State);
        Assert.IsFalse(blocked.MutationAttempted);
        Assert.AreEqual(ReleaseBusinessState.Unsatisfied, ReleaseCompletion.Evaluate(
            preparation.Prepared, observed.Observation, []).State);
        Assert.IsFalse(github.Requests.Any(request => request.Method != HttpMethod.Get));
        Assert.IsNull(github.TagCommit);
    }

    [TestMethod]
    public async Task BuddyAndOfficialOfOneVersionUseDistinctTags()
    {
        using var github = new FakeGithub();
        using var originals = new Originals();
        foreach (bool official in new[] { false, true })
        {
            ReleasePreparationResult preparation = Preparation(official);
            GithubReleaseDestination destination = github.Destination();
            ReleaseObservationResult initial = await destination.ObserveAsync(
                DestinationBindings.GithubRelease(preparation.Prepared), context.CancellationToken);
            // The earlier Buddy prerelease does not occupy the Official coordinate.
            Assert.IsTrue(initial.Observation.Files.All(file =>
                file.State == ReleaseFileState.Absent));
            ReleasePublicationResult publication = await Publish(preparation, originals,
                initial, destination);
            ReleaseObservationResult final = await destination.ObserveAsync(
                DestinationBindings.GithubRelease(preparation.Prepared), context.CancellationToken);
            ReleaseCompletionResult completion =
                ReleaseEngine.Complete(ReleaseAdapters.GithubRelease,
                preparation, initial, final, publication);
            Assert.AreEqual(ReleaseBusinessState.Satisfied, completion.Outcome.State);
        }
        CollectionAssert.AreEquivalent(new[]
        {
            "buddy/image-occlusion-editor/v" + Version,
            "release/image-occlusion-editor/v" + Version,
        }, github.Tags.ToArray());
    }

    [TestMethod]
    public async Task ConflictAppearingBeforeWritesStopsPublication()
    {
        using var github = new FakeGithub();
        using var originals = new Originals();
        ReleasePreparationResult preparation = Preparation(false);
        GithubReleaseDestination destination = github.Destination();
        ReleaseObservationResult initial = await destination.ObserveAsync(
            DestinationBindings.GithubRelease(preparation.Prepared), context.CancellationToken);
        // Another writer publishes different bytes after the reviewed observation.
        github.Publish(Revision, prerelease: true, ("setup", Encoding.ASCII.GetBytes(
            "MZ other bytes!!!!")));

        ReleasePublicationResult publication = await Publish(preparation, originals,
            initial, destination);
        Assert.IsNotEmpty(publication.Errors);
        Assert.IsNull(publication.Steps.SingleOrDefault(step => step.Kind == "container")?.Command);
        Assert.IsEmpty(publication.Uploads);
        Assert.IsFalse(github.Requests.Any(request => request.Method != HttpMethod.Get));
    }

    [TestMethod]
    public async Task DisappearingReleaseCannotEnlargeReviewedUploads()
    {
        using var github = new FakeGithub();
        using var originals = new Originals();
        ReleasePreparationResult preparation = Preparation(false);
        GithubReleaseDestination destination = github.Destination();
        github.Publish(Revision, prerelease: true);
        ReleaseObservationResult initial = await destination.ObserveAsync(
            DestinationBindings.GithubRelease(preparation.Prepared),
            context.CancellationToken);
        github.DeleteRelease();

        ReleasePublicationResult publication = await Publish(preparation, originals, initial,
            destination);

        Assert.IsEmpty(github.Requests.Where(request => request.Method != HttpMethod.Get));
        Assert.IsEmpty(publication.Steps);
        Assert.Contains("enlarge", Assert.ContainsSingle(publication.Errors));
        ReleaseObservationResult final = await destination.ObserveAsync(
            DestinationBindings.GithubRelease(preparation.Prepared),
            context.CancellationToken);
        ReleaseCompletionResult result = ReleaseEngine.Complete(ReleaseAdapters.GithubRelease,
            preparation, initial, final, publication);
        Assert.IsFalse(result.MutationAttempted);
        Assert.AreEqual(ReleaseBusinessState.Unsatisfied, result.Outcome.State);
    }

    [TestMethod]
    public async Task CompletionRejectsStepsOutsideTheReviewedReleaseCreationSequence()
    {
        using var github = new FakeGithub();
        using var originals = new Originals();
        ReleasePreparationResult preparation = Preparation(false);
        GithubReleaseDestination destination = github.Destination();
        Task<ReleaseObservationResult> Observe() =>
            destination.ObserveAsync(
                DestinationBindings.GithubRelease(preparation.Prepared), context.CancellationToken);

        github.Publish(Revision, prerelease: true);
        ReleaseObservationResult uploadsOnly = await Observe();
        github.AddAsset(Name("portable-zip"), "uploaded", Portable);
        ReleaseObservationResult installerOnly = await Observe();
        github.DeleteRelease();
        ReleaseObservationResult absent = await Observe();
        ReleasePublicationResult publication = await Publish(preparation, originals, absent,
            destination);
        ReleaseObservationResult final = await Observe();
        ReleaseWriteStep create = publication.Steps[0];
        ReleaseWriteStep installer = publication.Steps[1];

        Reject(uploadsOnly, absent, [create]);
        Reject(installerOnly, uploadsOnly, [installer]);
        Reject(absent, absent, [installer]);
        Reject(absent, absent, [installer, create]);

        void Reject(ReleaseObservationResult reviewed, ReleaseObservationResult fresh,
            ReleaseWriteStep[] steps) =>
            Assert.ThrowsExactly<InvalidDataException>(() => ReleaseEngine.Complete(
                ReleaseAdapters.GithubRelease, preparation, reviewed, final,
                publication with { Before = fresh, Steps = steps }));
    }

    [TestMethod]
    public async Task CancellationAfterCreationRetainsTheAttemptWithoutUploadingAnAsset()
    {
        using var github = new FakeGithub();
        using var originals = new Originals();
        using var cancel =
            CancellationTokenSource.CreateLinkedTokenSource(context.CancellationToken);
        ReleasePreparationResult prep = Preparation(false);
        GithubReleaseDestination port = github.Destination();
        GithubReleaseTarget target = DestinationBindings.GithubRelease(prep.Prepared);
        ReleaseObservationResult initial = await port.ObserveAsync(target, cancel.Token);
        DestinationPublishPlan native = DestinationPublishPlan.GithubRelease(prep.Prepared,
            port.OpenPublisher(target, originals.Root));
        ReleasePublicationResult receipt = await ReleaseEngine.PublishAsync(
            ReleaseAdapters.GithubRelease, prep, originals.Root, initial, native with
            {
                InvokeAsync = async (operation, token) =>
                {
                    DestinationInvocation created = await native.InvokeAsync(operation, token);
                    cancel.Cancel();
                    return created;
                },
            }, cancel.Token);

        Assert.AreEqual("container", Assert.ContainsSingle(receipt.Steps).Kind);
        Assert.Contains("interrupted", Assert.ContainsSingle(receipt.Errors));
        Assert.ContainsSingle(github.Requests.Where(request => request.Method == HttpMethod.Post));
        var final = await port.ObserveAsync(target, context.CancellationToken);
        var completion = ReleaseEngine.Complete(
            ReleaseAdapters.GithubRelease, prep, initial, final, receipt);
        Assert.IsTrue(completion.MutationAttempted);
        Assert.AreEqual(ReleaseBusinessState.Unsatisfied, completion.Outcome.State);
    }

    [TestMethod]
    [DataRow(0)]
    [DataRow(-1)]
    public async Task InvalidCreatedReleaseIdPreventsAssetUploads(int id)
    {
        using var github = new FakeGithub { CreatedId = id };
        using var originals = new Originals();
        ReleasePreparationResult preparation = Preparation(false);
        GithubReleaseDestination destination = github.Destination();
        ReleaseObservationResult initial = await destination.ObserveAsync(
            DestinationBindings.GithubRelease(preparation.Prepared), context.CancellationToken);

        ReleasePublicationResult publication = await Publish(preparation, originals,
            initial, destination);

        ReleaseWriteStep? creation = publication.Steps.SingleOrDefault(step =>
            step.Kind == "container");
        Assert.AreEqual(NativeTermination.InvalidOutput, creation?.Command?.Termination);
        Assert.IsNotEmpty(publication.Errors);
        Assert.IsEmpty(publication.Uploads);
        Assert.HasCount(1, github.Requests.Where(request => request.Method == HttpMethod.Post));
    }

    [TestMethod]
    [DataRow(1, 0, 0)]
    [DataRow(2, 1, 0)]
    [DataRow(3, 2, 1)]
    public async Task FailedWriteStopsFurtherWritesAndRetainsPartialProgress(int failWrite,
        int uploads, int retainedAssets)
    {
        using var github = new FakeGithub { RejectWrite = failWrite };
        using var originals = new Originals();
        ReleasePreparationResult preparation = Preparation(false);
        GithubReleaseDestination destination = github.Destination();
        ReleaseObservationResult initial = await destination.ObserveAsync(
            DestinationBindings.GithubRelease(preparation.Prepared), context.CancellationToken);

        ReleasePublicationResult publication = await Publish(preparation, originals,
            initial, destination);
        Assert.IsNotEmpty(publication.Errors);
        Assert.HasCount(uploads, publication.Uploads);
        Assert.AreEqual(retainedAssets, github.Release?.Assets.Count ?? 0);
        Assert.HasCount(failWrite, github.Requests.Where(request =>
            request.Method == HttpMethod.Post));
        ReleaseObservationResult final = await destination.ObserveAsync(
            DestinationBindings.GithubRelease(preparation.Prepared), context.CancellationToken);
        ReleaseCompletionResult completion = ReleaseEngine.Complete(ReleaseAdapters.GithubRelease,
            preparation,
            initial, final, publication);
        Assert.AreEqual(ReleaseBusinessState.Unknown, completion.Outcome.State);
        Assert.IsTrue(completion.MutationAttempted);
        Assert.AreEqual(publication.Steps[^1], completion.Publication!.Steps[^1]);
        // Without the publication result the effects of a required write stay unknown.
        Assert.AreEqual(ReleaseBusinessState.Unknown,
            ReleaseEngine.Complete(ReleaseAdapters.GithubRelease,
            preparation, initial, final, null).Outcome.State);
    }

    [TestMethod]
    [DataRow(true, 4, 2)]
    [DataRow(true, 6, 4)]
    [DataRow(false, 4, 2)]
    [DataRow(false, 6, 4)]
    public async Task PortableReleaseRecoversOnlyMissingOriginalsAfterInterruptedUpload(
        bool official, int interruptedWrite, int retainedCount)
    {
        using var files = new Originals();
        using var github = new FakeGithub { RejectWrite = interruptedWrite };
        GithubReleaseDestination destination = github.Destination();
        ReleasePreparationResult dry = await JoinedPortableFixtureAsync(files.Root, official);
        IDestinationAdapter portable = official
            ? ReleaseAdapters.GithubRelease : new PortableFixturePublication();
        ReleasePreparationResult live = dry with
        {
            Prepared = dry.Prepared with { Subject = dry.Prepared.Subject with { DryRun = false } },
        };
        string[] roster = GithubReleaseUnit.PortableRids;
        ReleaseObservationResult dryInitial = await ObserveAsync(dry);
        ReleaseDryRun plan = ReleaseEngine.Describe(portable, dry, dryInitial);
        Assert.IsTrue(plan.Ready);
        CollectionAssert.AreEqual(roster, plan.HypotheticalWrites);
        Assert.IsEmpty(github.Requests
            .Where(request => request.Method == HttpMethod.Post).ToArray());
        portable.ValidatePreparation(live);

        ReleaseObservationResult initial = await ObserveAsync(live);
        ReleasePublicationResult interrupted = await UploadAsync(live, initial);
        Assert.IsNotEmpty(interrupted.Errors);
        Assert.HasCount(interruptedWrite, github.Requests.Where(
            request => request.Method == HttpMethod.Post));
        Assert.HasCount(retainedCount, github.Release!.Assets);
        ReleaseObservationResult partial = await ObserveAsync(live);
        CollectionAssert.AreEqual(roster[retainedCount..], ReleaseEngine.PlannedOutputs(
            portable, live, partial, "Exact subset should be recoverable."));
        Assert.AreEqual(ReleaseBusinessState.Unknown,
            ReleaseEngine.Complete(portable, live, initial, partial, interrupted).Outcome.State);

        ReleaseFile missing = live.Prepared.Files[retainedCount];
        string missingPath = Path.Combine(files.Root, "joined", missing.Path);
        byte[] saved = File.ReadAllBytes(missingPath);
        byte[] changed = saved.ToArray();
        changed[0] ^= 0xff;
        File.WriteAllBytes(missingPath, changed);
        ReleaseFile[] rebuiltFiles = live.Prepared.Files.ToArray();
        rebuiltFiles[retainedCount] = missing with { Sha256 = OwnedFile.Digest(missingPath) };
        ReleasePreparationResult rebuilt = live with
        {
            Prepared = live.Prepared with { Files = rebuiltFiles },
        };
        ReleaseEngine.VerifyOriginals(rebuilt.Prepared, Path.Combine(files.Root, "joined"));
        ReleaseObservationResult changedMissingOriginal = await ObserveAsync(rebuilt);
        Assert.IsFalse(ReleaseEngine.MayEnterPublisher(portable, rebuilt, changedMissingOriginal));
        Assert.IsTrue(changedMissingOriginal.Observation.HasConflict());
        File.WriteAllBytes(missingPath, saved);

        FakeGithub.Asset original = github.Release.Assets[0];
        byte[] different = original.Bytes.ToArray();
        different[0] ^= 0xff;
        github.Release.Assets[0] = original with { Bytes = different };
        ReleaseObservationResult conflict = await ObserveAsync(live);
        Assert.IsFalse(ReleaseEngine.MayEnterPublisher(portable, live, conflict));
        Assert.HasCount(interruptedWrite, github.Requests.Where(
            request => request.Method == HttpMethod.Post));

        github.Release.Assets[0] = original;
        ReleasePreparationResult retained = live;
        if (official)
        {
            var source = new PortableRecoverySource("10", "20");
            string branch = live.Prepared.Subject.SelectedRef["refs/heads/".Length..];
            byte[] runMetadata = Encoding.UTF8.GetBytes($$"""
            {
              "id": 10, "run_attempt": 1, "status": "completed", "event": "workflow_dispatch",
              "path": ".github/workflows/workflow-delivery-v3-github-release.yml",
              "head_sha": "{{Revision}}", "head_branch": "{{branch}}",
              "repository": { "id": 30, "full_name": "hcoona/three" },
              "head_repository": { "id": 30 }
            }
            """);
            byte[] artifactMetadata = Encoding.UTF8.GetBytes($$"""
            {
              "id": 20, "name": "github-release-prepared-10-1", "expired": false,
              "digest": "sha256:{{new string('a', 64)}}",
              "workflow_run": { "id": 10, "repository_id": 30, "head_repository_id": 30,
                "head_branch": "{{branch}}", "head_sha": "{{Revision}}" }
            }
            """);
            string originals = Path.Combine(files.Root, "joined");
            retained = BindRecoveryThroughCaller(files.Root, originals, live, source,
                runMetadata, artifactMetadata);
            ReleaseObservationResult beforeDeletion = await ObserveAsync(retained);
            string observation = Path.Combine(files.Root, "observation", "observation.json");
            File.WriteAllText(observation, JsonSerializer.Serialize(beforeDeletion,
                TransferJson.Default.ReleaseObservationResult));
            Assert.AreEqual(0, ReleaseJobInputs.Run(
                ["release", "job-inputs", "github-release", "state"], name =>
                    RecoveryEnvironment(files.Root, source).GetValueOrDefault(name)));
            Assert.AreEqual("write-needed=true", File.ReadAllText(
                Path.Combine(files.Root, "outputs")).Trim());
            using var deleted = new FakeGithub();
            ReleaseObservationResult absent = await deleted.Destination().ObserveAsync(
                DestinationBindings.GithubRelease(retained.Prepared, requireExisting: true),
                context.CancellationToken);
            Assert.IsFalse(ReleaseEngine.MayEnterPublisher(portable, retained, absent));
            ReleasePublicationResult refused = await ReleaseAdapters.GithubRelease.PublishAsync(
                retained, originals, beforeDeletion, deleted.Destination(),
                context.CancellationToken);
            Assert.IsNotEmpty(refused.Errors);
            Assert.IsFalse(deleted.Requests.Any(request => request.Method == HttpMethod.Post));
        }
        ReleaseObservationResult recoveryInitial = await ObserveAsync(retained);
        ReleasePublicationResult recovery = await UploadAsync(retained, recoveryInitial);
        Assert.IsEmpty(recovery.Errors);
        CollectionAssert.AreEqual(roster[retainedCount..],
            recovery.Uploads.Select(upload => upload.Output).ToArray());
        ReleaseObservationResult final = await ObserveAsync(retained);
        Assert.AreEqual(ReleaseBusinessState.Satisfied,
            ReleaseEngine.Complete(portable, retained, recoveryInitial, final, recovery)
                .Outcome.State);
        Assert.HasCount(7, github.Requests.Where(request => request.Method == HttpMethod.Post));
        CollectionAssert.AreEqual(live.Prepared.Files.Select(file => file.Name).ToArray(),
            github.Release.Assets.Select(asset => asset.Name).ToArray());
        foreach (ReleaseFile archive in live.Prepared.Files)
            StringAssert.Contains(github.Release.Body!, archive.Sha256);
        foreach (FakeGithub.Asset asset in github.Release.Assets)
            CollectionAssert.AreEqual(File.ReadAllBytes(Path.Combine(files.Root, "joined",
                asset.Name)), asset.Bytes);

        Task<ReleaseObservationResult> ObserveAsync(ReleasePreparationResult prepared) =>
            destination.ObserveAsync(DestinationBindings.GithubRelease(prepared.Prepared,
                requireExisting: prepared.RecoverySource is not null), context.CancellationToken);
        Task<ReleasePublicationResult> UploadAsync(ReleasePreparationResult prepared,
            ReleaseObservationResult observed) => ReleaseAdapters.PublishGithubAsync(
                portable, prepared, Path.Combine(files.Root, "joined"), observed, destination,
                null, context.CancellationToken);
    }

    private static ReleasePreparationResult BindRecoveryThroughCaller(string root, string originals,
        ReleasePreparationResult live, PortableRecoverySource source, byte[] runMetadata,
        byte[] artifactMetadata)
    {
        string prepared = Directory.CreateDirectory(Path.Combine(root, "prepared")).FullName;
        foreach (ReleaseFile file in live.Prepared.Files)
            File.Copy(Path.Combine(originals, file.Path), Path.Combine(prepared, file.Path));
        string manifest = Path.Combine(prepared, "preparation.json");
        File.WriteAllText(manifest, JsonSerializer.Serialize(live,
            TransferJson.Default.ReleasePreparationResult));
        File.WriteAllBytes(Path.Combine(root, "original-run.json"), runMetadata);
        File.WriteAllBytes(Path.Combine(root, "original-artifact.json"), artifactMetadata);

        Dictionary<string, string> env = RecoveryEnvironment(root, source);
        Refuse("RECOVERY_RUN_ID", "11", "portable-recover");
        Refuse("GITHUB_REF", "refs/heads/development", "portable-recover");
        Refuse("GITHUB_RUN_ATTEMPT", "2", "portable-recover");
        Assert.AreEqual(0, Run("portable-recover"));
        ReleasePreparationResult bound = ReleaseCli.Read(manifest,
            TransferJson.Default.ReleasePreparationResult);
        Assert.AreEqual(live.Prepared.Subject, bound.Prepared.Subject);
        Assert.AreEqual(source, bound.RecoverySource);
        Refuse("RECOVERY_ARTIFACT_ID", "21", "receive", "observation");
        Refuse("DESTINATION", GithubReleaseUnit.BuddyDestination, "receive", "observation");
        Assert.AreEqual(0, Run("receive", "observation"));
        return bound;

        int? Run(params string[] operation) =>
            ReleaseJobInputs.Run(["release", "job-inputs", "github-release", .. operation],
                env.GetValueOrDefault);

        void Refuse(string key, string wrongValue, params string[] operation)
        {
            string originalValue = env[key];
            env[key] = wrongValue;
            Assert.ThrowsExactly<InvalidDataException>(() => Run(operation));
            env[key] = originalValue;
        }
    }

    private static Dictionary<string, string> RecoveryEnvironment(string root,
        PortableRecoverySource source) => new(StringComparer.Ordinal)
        {
            ["RUNNER_TEMP"] = root,
            ["GITHUB_REPOSITORY"] = GithubReleaseDestination.Repository,
            ["GITHUB_REF"] = "refs/heads/main",
            ["GITHUB_SHA"] = new string('a', 40),
            ["GITHUB_RUN_ID"] = "12",
            ["GITHUB_RUN_ATTEMPT"] = "1",
            ["RECOVERY_RUN_ID"] = source.RunId,
            ["RECOVERY_ARTIFACT_ID"] = source.ArtifactId,
            ["DESTINATION"] = GithubReleaseUnit.OfficialDestination,
            ["DRY_RUN"] = "false",
            ["UNIT"] = "cf-ddns-updater",
            ["GITHUB_OUTPUT"] = Path.Combine(root, "outputs"),
            ["GITHUB_STEP_SUMMARY"] = Path.Combine(root, "summary"),
        };

    private async Task<ReleasePreparationResult> JoinedPortableFixtureAsync(string root,
        bool official)
    {
        GithubReleaseUnit unit = ReleaseUnitCatalog.GithubRelease(official ? "cf-ddns-updater"
            : "workflow-delivery-portable-fixture");
        var subject = new ReleaseSubject(Revision,
            official ? "refs/heads/main" : "refs/heads/development", unit.Id, unit.Declaration,
            official ? "official" : "buddy",
            official ? GithubReleaseUnit.OfficialDestination : GithubReleaseUnit.BuddyDestination,
            true);
        var plan = new PortableReleasePlan(PortableReleaseSubject.From(subject, "1", "1"), Version,
            "2.0.0-beta.5+0123456789", true, PreviewSdk, "Portable release notes.");
        var deliveries = new List<PortableReleaseDelivery>();
        foreach (string rid in GithubReleaseUnit.PortableRids)
        {
            ReleaseFile output = unit.PortableOutput(rid, Version);
            string directory = Directory.CreateDirectory(Path.Combine(root, rid)).FullName;
            string path = Path.Combine(directory, output.Name);
            File.WriteAllText(path, rid);
            (long size, string digest) = OwnedFile.Measure(path);
            ReleaseFile original = output with { Size = size, Sha256 = digest };
            ReleaseCheck[] checks = [.. PortableReleaseJoin.RequiredChecks.Select(
                check => new ReleaseCheck(check, ReleaseCheckStatus.Passed))];
            deliveries.Add(new(rid, $"1{deliveries.Count}", directory,
                new(plan.Subject, rid, original, checks)));
        }
        return await PortableArchivePreparation.JoinAsync(subject, plan, unit, deliveries,
            Directory.CreateDirectory(Path.Combine(root, "joined")).FullName,
            context.CancellationToken);
    }

    [TestMethod]
    [DataRow("2.0.0-beta.5+0123456789", Revision, true)]
    [DataRow("2.1.0-beta.5+0123456789", Revision, false)]
    [DataRow("2.0.0-beta.5+0123456789", "different-revision", false)]
    public void PortablePublishVersionMustMatchPlan(string actualVersion, string actualRevision,
        bool matches)
    {
        const string expected = "2.0.0-beta.5+0123456789";
        string output = $$"""
            {
              "Properties": {
                "AssemblyInformationalVersion": "{{actualVersion}}",
                "GitCommitId": "{{actualRevision}}"
              }
            }
            """;
        if (matches)
            PortableArchivePreparation.RequirePublishedVersion(output, expected, Revision);
        else
            Assert.ThrowsExactly<InvalidDataException>(() =>
                PortableArchivePreparation.RequirePublishedVersion(output, expected, Revision));
    }

    // Only the test owns the live substitution. All production entry points still
    // reject a live subject for the dry-run-only fixture.
    private sealed class PortableFixturePublication : IDestinationAdapter
    {
        public DestinationProfile Profile(ReleaseSubject subject) =>
            ReleaseAdapters.GithubRelease.Profile(subject);

        public PublicationBinding BindPublication(ReleasePreparationResult preparation) =>
            PublicationBinding.Files(this, preparation, createRelease: true);

        public void ValidatePreparation(ReleasePreparationResult preparation) =>
            ReleaseAdapters.GithubRelease.ValidatePreparation(preparation with
            {
                Prepared = preparation.Prepared with
                {
                    Subject = preparation.Prepared.Subject with { DryRun = true },
                },
            });

        public void ValidateObservation(ReleasePreparationResult preparation,
            ReleaseObservationResult observed) =>
            ReleaseAdapters.GithubRelease.ValidateObservation(preparation, observed);
    }

    private static Task<ReleasePublicationResult> Publish(
        ReleasePreparationResult preparation, Originals originals,
        ReleaseObservationResult initial, GithubReleaseDestination destination) =>
        ReleaseAdapters.GithubRelease.PublishAsync(preparation, originals.Root, initial,
            destination, CancellationToken.None);

    private static string[] Planned(ReleasePreparationResult preparation,
        ReleaseObservationResult observed) =>
        ReleaseEngine.PlannedOutputs(ReleaseAdapters.GithubRelease, preparation, observed,
            "Current state cannot permit creation.");

    private static ReleaseSubject Subject(bool official) => new(Revision,
        official ? "refs/heads/main" : "refs/heads/development",
        "image-occlusion-editor",
        ReleaseUnitCatalog.GithubRelease("image-occlusion-editor").Declaration,
        official ? "official" : "buddy",
        official ? GithubReleaseUnit.OfficialDestination : GithubReleaseUnit.BuddyDestination,
        false);

    private static string Name(string kind) =>
        ReleaseUnitCatalog.GithubRelease("image-occlusion-editor").Asset(kind, Version);

    [TestMethod]
    [DataRow(true)]
    [DataRow(false)]
    public void BridgeBundleAdmissionRequiresPairedBuddyOnMainForLive(bool dryRun)
    {
        GithubReleaseUnit unit = ReleaseUnitCatalog.GithubRelease("dev-credential-bridge");
        var subject = new ReleaseSubject(Revision, "refs/heads/main", unit.Id, unit.Declaration,
            "buddy", GithubReleaseUnit.BuddyDestination, dryRun);
        (GithubReleaseUnit admitted, bool official) =
            ReleaseUnitCatalog.AdmitGithubRelease(subject);
        Assert.IsFalse(official);
        Assert.IsTrue(admitted.IsPortable);
        Assert.AreEqual("dotnet/github-release-portable-bundle-v1", admitted.Build.Definition);
        Assert.IsTrue(admitted.DeclaredPortableRids.SequenceEqual(["linux-x64", "win-x64"]));
        ReleaseFile linux = admitted.PortableOutput("linux-x64", Version);
        Assert.AreEqual("portable-tar-gz", linux.Kind);
        Assert.AreEqual($"dev-credential-bridge-{Version}-linux-x64.tar.gz", linux.Name);
        ReleaseFile output = admitted.PortableOutput("win-x64", Version);
        Assert.AreEqual("portable-zip", output.Kind);
        Assert.AreEqual($"dev-credential-bridge-{Version}-win-x64.zip", output.Name);
        Assert.ThrowsExactly<InvalidDataException>(() =>
            ReleaseUnitCatalog.AdmitGithubRelease(subject with
            {
                SelectedRef = "refs/heads/feature",
                DryRun = false,
            }));
        Assert.ThrowsExactly<InvalidDataException>(() =>
            ReleaseUnitCatalog.AdmitGithubRelease(subject with
            {
                Channel = "official",
                Destination = GithubReleaseUnit.OfficialDestination,
            }));
    }

    [TestMethod]
    public void BridgeBundleRejectsUnsupportedOutputs()
    {
        GithubReleaseUnit unit = ReleaseUnitCatalog.GithubRelease("dev-credential-bridge");
        ReleaseOutput windows = unit.Build.Outputs.Single(output => output.Id == "win-x64");
        ReleaseOutput linux = unit.Build.Outputs.Single(output => output.Id == "linux-x64");
        Reject([]);
        Reject([linux]);
        Reject([windows]);
        Reject([windows, linux with { Id = "linux-arm64" }]);
        Reject([windows, windows]);
        Reject([windows with { Kind = "portable-tar-gz" }]);
        Reject([windows with { Role = "debug-symbols" }]);

        void Reject(ReleaseOutput[] outputs) =>
            Assert.ThrowsExactly<InvalidDataException>(() =>
                ReleaseUnitCatalog.ToGithubRelease(unit.Source with
                {
                    Builds = [unit.Build with { Outputs = outputs }],
                }));
    }

    [TestMethod]
    public void BridgeBundleRejectsInvalidDeclarations()
    {
        GithubReleaseUnit unit = ReleaseUnitCatalog.GithubRelease("dev-credential-bridge");
        PortableBundleQualification bundle = unit.Bundle!;
        Assert.ThrowsExactly<InvalidDataException>(() =>
            ReleaseUnitCatalog.ToGithubRelease(unit.Source with { Channels = ["official"] }));
        var windowsOnly = bundle with { WslPackagingScript = null };
        var previous = unit.Build with
        {
            Outputs = [unit.Build.Outputs.Single(output => output.Id == "win-x64")],
            Qualification = windowsOnly with { Consumer = "dev-credential-bridge-v1" },
        };
        Assert.ThrowsExactly<InvalidDataException>(() =>
            ReleaseUnitCatalog.ToGithubRelease(unit.Source with { Builds = [previous] }));
        var dryRun = unit.Source with { Channels = ["buddy-dry-run"], Builds = [previous] };
        GithubReleaseUnit previousDryRun = ReleaseUnitCatalog.ToGithubRelease(dryRun);
        Assert.AreEqual("win-x64", Assert.ContainsSingle(previousDryRun.DeclaredPortableRids));
        Assert.ThrowsExactly<InvalidDataException>(() =>
            ReleaseUnitCatalog.ToGithubRelease(dryRun with
            {
                Builds = [previous with { Qualification = windowsOnly }],
            }));
        Reject(bundle with { Consumer = "unknown" });
        Reject(windowsOnly);
        Reject(bundle with { AdditionalProjects = bundle.AdditionalProjects[..2] });
        Reject(bundle with
        {
            AdditionalProjects = [.. bundle.AdditionalProjects[..2], unit.EntryPoint],
        });
        Reject(bundle with
        {
            AdditionalProjects = [.. bundle.AdditionalProjects[..2],
                "DevCredentialBridge.Core/DevCredentialBridge.Core.csproj"],
        });

        void Reject(PortableBundleQualification recipe) =>
            Assert.ThrowsExactly<InvalidDataException>(() =>
                ReleaseUnitCatalog.ToGithubRelease(unit.Source with
                {
                    Builds = [unit.Build with { Qualification = recipe }],
                }));
    }

    [TestMethod]
    [DataRow("duplicate")]
    [DataRow("unstaged")]
    [DataRow("omitted")]
    [DataRow("parent")]
    [DataRow("length")]
    [DataRow("reparse")]
    public void BridgeBundleRejectsUnexpectedZipMembers(string change)
    {
        DirectoryInfo root = Directory.CreateTempSubdirectory("bridge-zip-");
        try
        {
            string stage = root.CreateSubdirectory("stage").FullName;
            string readme = Path.Combine(stage, "README.md");
            File.WriteAllText(readme, "Bridge");
            string archive = Path.Combine(root.FullName, "bridge.zip");
            ZipFile.CreateFromDirectory(stage, archive);
            PortableBundle.Inspect(archive, stage);
            using (ZipArchive zip = ZipFile.Open(archive, ZipArchiveMode.Update))
            {
                switch (change)
                {
                    case "duplicate": zip.CreateEntryFromFile(readme, "README.md"); break;
                    case "unstaged": zip.CreateEntryFromFile(readme, "extra.md"); break;
                    case "omitted": zip.Entries[0].Delete(); break;
                    case "parent": zip.CreateEntryFromFile(readme, "../README.md"); break;
                    case "length": File.AppendAllText(readme, "!"); break;
                    case "reparse":
                        zip.Entries[0].ExternalAttributes = (int)FileAttributes.ReparsePoint;
                        break;
                }
            }
            Assert.ThrowsExactly<InvalidDataException>(() =>
                PortableBundle.Inspect(archive, stage));
        }
        finally
        {
            root.Delete(recursive: true);
        }
    }

    [TestMethod]
    public void WindowsZipOfficialRequiresPublicMainAllOriginalsAndNotes()
    {
        GithubReleaseUnit unit = ReleaseUnitCatalog.GithubRelease("entra-auth-unofficial");
        ReleaseSubject subject = Subject(true) with
        {
            Unit = unit.Id,
            Declaration = unit.Declaration,
            SelectedRef = "refs/heads/main",
            DryRun = true,
        };
        const string releaseVersion = "1.0.0";
        ReleaseBuild build = unit.Source.Builds.Single();
        string digest = Convert.ToHexStringLower(SHA256.HashData(Portable));
        ReleaseFile[] originals = [.. build.Outputs.Select(output =>
        {
            string name = unit.WindowsZip!.Asset(output.Kind, releaseVersion);
            return new ReleaseFile(build.Id, output.Id, output.Kind, name, releaseVersion,
                "originals/" + name, Portable.LongLength, digest);
        })];
        ReleasePreparationResult baseline = Preparation(true);
        string[] checks = GithubReleasePreparation.ZipChecks;
        var preparation = baseline with
        {
            Prepared = new(subject, originals, checks,
                [.. checks.Select(id => new ReleaseCheck(id, ReleaseCheckStatus.Passed))],
                ReleaseNotes: "### Added\n\n- Windows package."),
            Native = new(baseline.Native)
            {
                ["name"] = unit.Id,
                ["version"] = releaseVersion,
                ["tag"] = GithubReleaseUnit.Tag(subject, releaseVersion),
            },
        };
        ReleaseAdapters.GithubRelease.ValidatePreparation(preparation);
        var liveSubject = subject with { DryRun = false };
        PreparedRelease live = preparation.Prepared with { Subject = liveSubject };
        ReleaseAdapters.GithubRelease.ValidatePreparation(preparation with { Prepared = live });
        GithubReleaseTarget target = DestinationBindings.GithubRelease(live);
        Assert.IsTrue(target.RequireReleaseBodyMatch);
        Assert.Contains("Windows package.", target.ReleaseNotes!);
        foreach (ReleaseFile original in originals)
        {
            Assert.Contains(original.Name, target.ReleaseNotes!);
            Assert.ThrowsExactly<InvalidDataException>(() =>
                ReleaseAdapters.GithubRelease.ValidatePreparation(preparation with
                {
                    Prepared = preparation.Prepared with
                    {
                        Files = originals.Where(file => file != original).ToArray(),
                    },
                }));
        }
        Assert.ThrowsExactly<InvalidDataException>(() =>
            ReleaseAdapters.GithubRelease.ValidatePreparation(preparation with
            {
                Prepared = live,
                Native = new(preparation.Native) { ["public-release"] = "false" },
            }));
        Assert.ThrowsExactly<InvalidDataException>(() =>
            ReleaseAdapters.GithubRelease.ValidatePreparation(preparation with
            {
                Prepared = live with { ReleaseNotes = null },
            }));
    }

    private static ReleasePreparationResult Preparation(bool official)
    {
        ReleaseFile File(string output, string kind, byte[] bytes, string path) =>
            new("windows-app", output, kind, Name(kind), Version, path, bytes.LongLength,
                Convert.ToHexStringLower(SHA256.HashData(bytes)));
        ReleaseSubject subject = Subject(official);
        return new(new(subject, [File("installer", "inno-installer", Setup, "originals/setup.exe"),
                File("portable", "portable-zip", Portable, "originals/portable.zip")],
                GithubReleasePreparation.Required, [.. GithubReleasePreparation.Required
                    .Select(id => new ReleaseCheck(id, ReleaseCheckStatus.Passed))],
                ReleaseNotes: "### Added\n\n- Prepared release notes."),
            new()
            {
                ["name"] = subject.Unit,
                ["version"] = Version,
                ["commit"] = Revision,
                ["public-release"] = "true",
                ["tag"] = GithubReleaseUnit.Tag(subject, Version),
            },
            [new("build", new("pwsh", "/", [], 1), new(NativeTermination.Exited, 0, "", "", 1,
                null))], []);
    }

    private sealed class Originals : IDisposable
    {
        internal string Root { get; } = Directory.CreateTempSubdirectory("github-originals-")
            .FullName;

        internal Originals()
        {
            Directory.CreateDirectory(Path.Combine(Root, "originals"));
            File.WriteAllBytes(Path.Combine(Root, "originals/setup.exe"), Setup);
            File.WriteAllBytes(Path.Combine(Root, "originals/portable.zip"), Portable);
        }

        internal string Save<T>(string name, T value, JsonTypeInfo<T> type)
        {
            string path = Path.Combine(Root, name);
            File.WriteAllText(path, JsonSerializer.Serialize(value, type));
            return path;
        }

        public void Dispose() => Directory.Delete(Root, true);
    }

    // A controlled GitHub with one repository: lightweight or annotated tags, at most one
    // release per tag and its assets. Writes follow the native create and upload contract.
    // Release, TagCommit and AddAsset address the most recently published release.
    private sealed class FakeGithub : IDisposable
    {
        internal sealed record Asset(long Id, string Name, string State, byte[] Bytes);
        internal sealed record Hosted(long Id, string Tag, string Name, string? Body,
            bool Prerelease, string? MakeLatest, List<Asset> Assets);

        private const string Repo = "/repos/hcoona/three";
        private long next = 100;
        private readonly Dictionary<string, string> tags = new(StringComparer.Ordinal);
        private readonly Dictionary<string, Hosted> releases = new(StringComparer.Ordinal);
        internal string? TagCommit =>
            Release is null ? null : tags.GetValueOrDefault(Release.Tag);
        internal bool AnnotatedTag { get; set; }
        internal bool Unavailable { get; set; }
        internal int? RejectWrite { get; init; }
        internal long? CreatedId { get; init; }
        private int writes;
        internal Hosted? Release { get; private set; }
        internal IReadOnlyCollection<string> Tags => tags.Keys;
        private readonly ScriptedHttpHandler handler;

        internal sealed record Snapshot(long Next, Dictionary<string, string> Tags,
            Hosted[] Releases);
        internal List<CapturedWrite> CapturedWrites { get; } = [];

        internal void Restore(Snapshot state)
        {
            next = state.Next;
            foreach (var pair in state.Tags) tags.Add(pair.Key, pair.Value);
            foreach (Hosted release in state.Releases) releases.Add(release.Tag, release);
        }

        internal Snapshot Save() => new(next, tags, [.. releases.Values]);

        internal FakeGithub() => handler = new(async (request, _, token) =>
        {
            HttpResponseMessage response = await RespondAsync(request, token);
            if (request.Method == HttpMethod.Post)
            {
                string action = request.RequestUri!.Host == "uploads.github.com" ?
                    "upload" : "create";
                string target = action == "upload" ?
                    Uri.UnescapeDataString(request.RequestUri.Query["?name=".Length..]) :
                    Release?.Tag ?? "";
                CapturedWrites.Add(new("anchor", action, target, response.IsSuccessStatusCode));
            }
            return response;
        });

        internal IReadOnlyList<ScriptedHttpHandler.Request> Requests => handler.Requests;

        internal HttpClient CreateClient() => new(handler, disposeHandler: false);

        internal GithubReleaseDestination Destination() =>
            new(CreateClient(), "controlled-token");

        public void Dispose() => handler.Dispose();

        // Publishes at the tag of the channel a prerelease flag would normally select.
        internal void Publish(string commit, bool prerelease,
            params (string Kind, byte[] Bytes)[] assets)
        {
            string tag = (prerelease ? "buddy/" : "release/") + "image-occlusion-editor/v" +
                Version;
            tags[tag] = commit;
            Release = releases[tag] = new(next++, tag, "image-occlusion-editor v" + Version,
                "existing body", prerelease, null, []);
            foreach ((string kind, byte[] bytes) in assets)
                AddAsset(Name(kind == "setup" ? "inno-installer" : "portable-zip"), "uploaded",
                    bytes);
        }

        internal void SetTag(string tag, string commit) => tags[tag] = commit;

        internal void DeleteTag() => tags.Remove(Release!.Tag);

        internal void DeleteRelease()
        {
            releases.Remove(Release!.Tag);
            Release = null;
        }

        internal void MarkFullRelease() =>
            Release = releases[Release!.Tag] = Release with { Prerelease = false };

        internal void SetBody(string? body) =>
            Release = releases[Release!.Tag] = Release with { Body = body };

        internal void AddAsset(string name, string state, byte[] bytes) =>
            Release!.Assets.Add(new(next++, name, state, bytes));

        private async Task<HttpResponseMessage> RespondAsync(
            HttpRequestMessage request, CancellationToken token)
        {
            string path = Uri.UnescapeDataString(request.RequestUri!.AbsolutePath);
            if (Unavailable) return new(HttpStatusCode.BadGateway);
            Hosted? owner = releases.Values.SingleOrDefault(value =>
                path.StartsWith(Repo + "/releases/" + value.Id + "/", StringComparison.Ordinal));
            if (request.Method == HttpMethod.Get &&
                path.StartsWith(Repo + "/git/ref/tags/", StringComparison.Ordinal))
            {
                string tag = path[(Repo + "/git/ref/tags/").Length..];
                return !tags.TryGetValue(tag, out string? commit) ? new(HttpStatusCode.NotFound)
                    : Json(new JsonObject
                    {
                        ["ref"] = "refs/tags/" + tag,
                        ["object"] = new JsonObject
                        {
                            ["type"] = AnnotatedTag ? "tag" : "commit",
                            ["sha"] = commit,
                        },
                    });
            }
            if (request.Method == HttpMethod.Get &&
                path.StartsWith(Repo + "/releases/tags/", StringComparison.Ordinal))
                return !releases.TryGetValue(path[(Repo + "/releases/tags/").Length..],
                    out Hosted? release) ? new(HttpStatusCode.NotFound) : Json(new JsonObject
                    {
                        ["id"] = release.Id,
                        ["tag_name"] = release.Tag,
                        ["body"] = release.Body,
                        ["draft"] = false,
                        ["prerelease"] = release.Prerelease,
                    });
            if (request.Method == HttpMethod.Get && owner is not null &&
                request.RequestUri.Host == "api.github.com" &&
                path == Repo + "/releases/" + owner.Id + "/assets")
                return Json(new JsonArray([.. owner.Assets.Select(asset => (JsonNode)
                    new JsonObject
                    {
                        ["id"] = asset.Id, ["name"] = asset.Name, ["state"] = asset.State,
                        ["size"] = asset.Bytes.LongLength,
                    })]));
            if (request.Method == HttpMethod.Get && releases.Values.SelectMany(value =>
                    value.Assets).SingleOrDefault(asset =>
                    path == Repo + "/releases/assets/" + asset.Id) is Asset served)
                return new(HttpStatusCode.OK) { Content = new ByteArrayContent(served.Bytes) };
            if (request.Method == HttpMethod.Post && path == Repo + "/releases")
            {
                if (++writes == RejectWrite) return new(HttpStatusCode.UnprocessableEntity)
                { Content = new StringContent("{}") };
                JsonObject body = JsonNode.Parse(await request.Content!.ReadAsStringAsync(
                    token))!.AsObject();
                string tag = (string)body["tag_name"]!;
                if (releases.ContainsKey(tag)) return new(HttpStatusCode.UnprocessableEntity)
                { Content = new StringContent("{}") };
                tags.TryAdd(tag, (string)body["target_commitish"]!);
                Release = releases[tag] = new(next++, tag, (string)body["name"]!,
                    (string)body["body"]!, (bool)body["prerelease"]!,
                    (string?)body["make_latest"], []);
                return Json(new JsonObject { ["id"] = CreatedId ?? Release.Id },
                    HttpStatusCode.Created);
            }
            if (request.Method == HttpMethod.Post && owner is not null &&
                request.RequestUri.Host == "uploads.github.com" &&
                path == Repo + "/releases/" + owner.Id + "/assets")
            {
                if (++writes == RejectWrite) return new(HttpStatusCode.InternalServerError)
                { Content = new StringContent("{}") };
                string name = Uri.UnescapeDataString(request.RequestUri.Query["?name=".Length..]);
                owner.Assets.Add(new(next++, name, "uploaded",
                    await request.Content!.ReadAsByteArrayAsync(token)));
                return Json(new JsonObject { ["id"] = next - 1 }, HttpStatusCode.Created);
            }
            return new(HttpStatusCode.NotFound);
        }

        private static HttpResponseMessage Json(JsonNode value,
            HttpStatusCode status = HttpStatusCode.OK) =>
            new(status)
            {
                Content = new StringContent(value.ToJsonString(), Encoding.UTF8,
                "application/json")
            };
    }

    // A committed product checkout and a controlled Windows toolchain: the product scripts
    // write their documented outputs and the silent installer installs the published tree.
    private sealed class PreparationFixture(GitFixture repo, string revision) : IDisposable
    {
        internal static readonly Dictionary<string, byte[]> Published = new(StringComparer.Ordinal)
        {
            ["ImageOcclusionEditor.exe"] = Encoding.ASCII.GetBytes("MZ published application"),
            ["ImageOcclusionEditor.dll"] = [1, 2, 3, 4],
            ["svg-edit/index.html"] = Encoding.ASCII.GetBytes("<html></html>"),
        };
        internal string Scratch { get; } = Directory.CreateTempSubdirectory("github-release-")
            .FullName;
        internal ReleaseSubject Subject { get; set; } = Subject(false) with
        {
            Revision = revision,
        };
        internal bool Windows { get; set; } = true;
        internal bool PublicRelease { get; set; } = true;
        internal string? MissingBuildFile { get; set; }
        internal string? MissingInstalledFile { get; set; }
        internal int InstallerExit { get; set; }

        internal static async Task<PreparationFixture> CreateAsync(CancellationToken token)
        {
            GitFixture repo = await GitFixture.CreateAsync(token);
            try
            {
                GithubReleaseUnit unit = ReleaseUnitCatalog.GithubRelease("image-occlusion-editor");
                await repo.SetAsync("global.json",
                    "{\"sdk\":{\"version\":\"" + PreviewSdk + "\",\"rollForward\":\"disable\"}}");
                foreach (string input in GithubReleasePreparation.InputsFor(unit).Where(
                             input => input != "global.json"))
                    await repo.SetAsync(input, input.EndsWith("/CHANGELOG.md",
                        StringComparison.Ordinal)
                        ? "# Changelog\n\n## [Unreleased]\n\n- Controlled changes.\n" : "input");
                await repo.SetAsync(unit.Declaration, File.ReadAllText(
                    Path.Combine(RepositoryToolSelection.SourceRoot,
                        unit.Declaration)));
                string revision = await repo.CommitAsync();
                await repo.GitAsync("reset", "--hard", revision);
                return new(repo, revision);
            }
            catch { repo.Dispose(); throw; }
        }

        internal Task<ReleasePreparationResult> RunAsync(CancellationToken token) =>
            GithubReleasePreparation.PrepareAsync(new(Subject, repo.Directory, Scratch),
                ExecuteAsync, Windows, token);

        private Task<NativeCommandResult> ExecuteAsync(NativeCommand command,
            CancellationToken token)
        {
            string stdout = "";
            string[] args = command.Arguments;
            string Value(string name) => args[Array.IndexOf(args, name) + 1];
            if (command.Executable == "git") stdout = "false\n";
            else if (command.Executable == "dotnet" && args is ["--version"])
                stdout = PreviewSdk + "\n";
            else if (command.Executable == "dotnet" && args.Contains("get-version"))
                stdout = new JsonObject
                {
                    ["SemVer2"] = Version + ".g0123456",
                    ["GitCommitId"] = Subject.Revision,
                    [nameof(PublicRelease)] = PublicRelease,
                }.ToJsonString();
            else if (args.Any(arg => arg.EndsWith("Publish-ImageOcclusionEditor.ps1",
                         StringComparison.Ordinal)))
            {
                string publish = Path.Combine(Value("-OutputRoot"),
                    "ImageOcclusionEditor/Release/net10.0-windows10.0.22000.0/win-x64");
                Write(publish, MissingBuildFile);
            }
            else if (args.Any(arg => arg.EndsWith("Build-InnoInstaller.ps1",
                         StringComparison.Ordinal)))
            {
                string output = Directory.CreateDirectory(Value("-InstallerOutputPath"))
                    .FullName;
                File.WriteAllBytes(Path.Combine(output, "ImageOcclusionEditorWinUI3_Setup.exe"),
                    Setup);
            }
            else if (command.Executable.EndsWith("-setup.exe", StringComparison.Ordinal))
            {
                if (InstallerExit != 0)
                    return Task.FromResult(new NativeCommandResult(NativeTermination.Exited,
                        InstallerExit,
                        "", "", 1, null));
                string target = args.Single(arg => arg.StartsWith("/DIR=",
                    StringComparison.Ordinal))["/DIR=".Length..];
                Write(target, MissingInstalledFile);
            }
            return Task.FromResult(new NativeCommandResult(NativeTermination.Exited, 0, stdout,
                "", 0.1, null));
        }

        private static void Write(string directory, string? omitted)
        {
            foreach ((string name, byte[] bytes) in Published)
            {
                if (name == omitted) continue;
                string path = Path.Combine(directory, name);
                Directory.CreateDirectory(Path.GetDirectoryName(path)!);
                File.WriteAllBytes(path, bytes);
            }
        }

        public void Dispose()
        {
            PreparationCheckout.Delete(Scratch);
            repo.Dispose();
        }
    }
}
