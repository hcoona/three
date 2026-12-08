using System.Diagnostics;
using System.IO.Compression;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Time.Testing;
using Microsoft.VisualStudio.TestTools.UnitTesting;
using WorkflowDelivery.Core;
using WorkflowDelivery.Destinations;
using WorkflowDelivery.Platform;
using WorkflowDelivery.Release;

namespace WorkflowDelivery.Tests.Release;

[TestClass]
public sealed class R2AptTests(TestContext context)
{
    private static readonly byte[] Original = [1, 2, 3];
    private static readonly string[] PortableRids =
        ["linux-x64", "linux-arm64", "win-x64", "osx-x64", "osx-arm64"];
    private static readonly string[] PreviewVersions =
        ["1.2.0~beta.3-1+trixie", "1.2.0~beta.3-1+noble", "1.2.0~beta.3-1+resolute"];
    private static readonly string[] PublisherEnvironmentNames =
        ["PATH", "HOME", "GNUPGHOME", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY",
            "AWS_SESSION_TOKEN", "APT_SIGNING_PASSPHRASE", "DOTNET_ROOT", "TMPDIR", "PWD"];
    private static readonly ReleaseSubject Subject = new(new string('a', 40), "refs/heads/main",
        "cf-ddns-updater", "src/public/app/cf-ddns-updater/workflow-delivery.release-unit.yml",
        "official", "r2-apt", false);
    private static readonly ReleaseFile Debian = R2AptRepository.Suites[0].Package("1.1.0") with
    { Size = Original.Length, Sha256 = Convert.ToHexStringLower(SHA256.HashData(Original)) };

    [TestMethod]
    public void NativePublishMapsTheCheckoutRootInTheProductionCommand()
    {
        string root = Path.Combine(Path.GetTempPath(), "checkout with space");
        string product = Path.Combine(root, "src", "product");
        string publish = Path.Combine(Path.GetTempPath(), "publisher-output");
        var environment = new Dictionary<string, string?> { ["GITHUB_ACTIONS"] = "true" };

        NativeCommand command = R2AptPreparation.PublishCommand(root + Path.DirectorySeparatorChar,
            product, "CfDdnsUpdater.csproj", publish, environment);

        Assert.AreEqual("dotnet", command.Executable);
        Assert.AreEqual(product, command.Directory);
        Assert.AreEqual($"-p:PathMap={root}=/_", Assert.ContainsSingle(
            command.Arguments.Where(argument => argument.StartsWith("-p:PathMap=",
                StringComparison.Ordinal))));
        Assert.Contains("-p:PublishAot=true", command.Arguments);
        Assert.Contains("-p:RestoreLockedMode=true", command.Arguments);
        Assert.AreSame(environment, command.Environment);
    }

    [TestMethod]
    [DataRow(",")]
    [DataRow(";")]
    [DataRow("=")]
    [DataRow("%")]
    public void NativePublishRejectsCheckoutPathsContainingPathMapDelimiters(string delimiter)
    {
        string root = Path.Combine(Path.GetTempPath(), "checkout" + delimiter + "suffix");
        var environment = new Dictionary<string, string?>();
        Assert.ThrowsExactly<InvalidDataException>(() => R2AptPreparation.PublishCommand(root,
            Path.Combine(root, "product"), "CfDdnsUpdater.csproj", Path.Combine(root, "output"),
            environment));
    }

    [TestMethod]
    public void RecipeAdmitsThePortableUnitAndAllSuiteSpecificDebianVersions()
    {
        var unit = R2AptPreparation.Admit(Subject);
        CollectionAssert.AreEqual(PortableRids, unit.DeclaredPortableRids);
        CollectionAssert.AreEqual(PreviewVersions,
            R2AptRepository.Suites.Select(suite => suite.Package("1.2.0-beta.3").Version)
                .ToArray());
        Assert.AreEqual("1.2.0-beta.3", R2AptPreparation.RequireVersion(
            Subject with { DryRun = true }, "1.2.0-beta.3"));
        Assert.ThrowsExactly<InvalidDataException>(() => R2AptPreparation.RequireVersion(
            Subject, "1.2.0-beta.3"));
        Assert.ThrowsExactly<InvalidDataException>(() => R2AptPreparation.Admit(
            Subject with { SelectedRef = "refs/heads/topic" }));
        Assert.ThrowsExactly<InvalidDataException>(() => R2AptPreparation.Admit(
            Subject with { Channel = "buddy", DryRun = true }));
    }

    [TestMethod]
    [DataRow("1.0.9", false)]
    [DataRow("1.1.0", false)]
    [DataRow("1.1.1", true)]
    [DataRow("1.2.0", true)]
    public void LiveVersionMustBeNewerThanThePreviouslyPublishedVersion(string version,
        bool accepted)
    {
        if (accepted)
            Assert.AreEqual(version, R2AptPreparation.RequireVersion(Subject, version));
        else
            Assert.ThrowsExactly<InvalidDataException>(() =>
                R2AptPreparation.RequireVersion(Subject, version));
        Assert.AreEqual(version, R2AptPreparation.RequireVersion(
            Subject with { DryRun = true }, version));
    }

    [TestMethod]
    public void LiveReviewSummarizesOnlyMissingSuiteCoordinatesAsUploads()
    {
        ReleaseFile[] files = [.. R2AptRepository.Suites.Select(suite =>
            suite.Package("1.1.1") with { Size = Debian.Size, Sha256 = Debian.Sha256 })];
        string[] needed = R2AptPreparation.Required;
        var preparation = new ReleasePreparationResult(new(Subject, files, needed,
            [.. needed.Select(check => new ReleaseCheck(check, ReleaseCheckStatus.Passed))]),
            new() { ["SemVer2"] = "1.1.1" }, [], []);
        string check = R2AptRepository.IndexCheck;
        var observation = new ReleaseObservationResult(new(Subject,
            [new(files[0].Output, files[0].Name, files[0].Version, ReleaseFileState.Exact,
                files[0].Size, files[0].Sha256), .. files.Skip(1).Select(file =>
                new ReleaseFileObservation(file.Output, file.Name, file.Version,
                    ReleaseFileState.Absent, null, null))],
            [check], [new(check, ReleaseCheckStatus.Passed)]), []);
        DirectoryInfo scratch = Directory.CreateTempSubdirectory("r2-apt-review-");
        try
        {
            Directory.CreateDirectory(Path.Combine(scratch.FullName, "prepared"));
            Directory.CreateDirectory(Path.Combine(scratch.FullName, "observation"));
            File.WriteAllText(Path.Combine(scratch.FullName, "prepared", "preparation.json"),
                JsonSerializer.Serialize(preparation,
                    TransferJson.Default.ReleasePreparationResult));
            File.WriteAllText(Path.Combine(scratch.FullName, "observation", "observation.json"),
                JsonSerializer.Serialize(observation,
                    TransferJson.Default.ReleaseObservationResult));
            var env = new Dictionary<string, string>(StringComparer.Ordinal)
            {
                ["RUNNER_TEMP"] = scratch.FullName,
                ["GITHUB_SHA"] = Subject.Revision,
                ["GITHUB_REF"] = Subject.SelectedRef,
                ["GITHUB_RUN_ATTEMPT"] = "1",
                ["UNIT"] = Subject.Unit,
                ["DESTINATION"] = Subject.Destination,
                ["DRY_RUN"] = "false",
                ["GITHUB_OUTPUT"] = Path.Combine(scratch.FullName, "output"),
                ["GITHUB_STEP_SUMMARY"] = Path.Combine(scratch.FullName, "summary"),
            };

            Assert.AreEqual(0, ReleaseJobInputs.Run(["release", "job-inputs", "r2-apt", "state"],
                env.GetValueOrDefault));

            Assert.AreEqual("write-needed=true\n", File.ReadAllText(env["GITHUB_OUTPUT"]));
            string[] expected = ["## APT preflight", $"Revision `{Subject.Revision}`",
                "Repository `https://apt.shuaizhang.cc/`, component `main`, architecture `amd64`",
                .. files.Select((file, index) =>
                    $"- `{R2AptRepository.Suites[index].Coordinate}` `{file.Name}` — " +
                    $"`{file.Sha256}` " +
                    (index == 0 ? "(Exact)" : "(upload planned)"))];
            CollectionAssert.AreEqual(expected, File.ReadAllLines(env["GITHUB_STEP_SUMMARY"]));
        }
        finally
        {
            scratch.Delete(recursive: true);
        }
    }

    [TestMethod]
    [OSCondition(OperatingSystems.Linux)]
    [DataRow("GITHUB_REPOSITORY", "other/repository")]
    [DataRow("GITHUB_REF", "refs/heads/topic")]
    [DataRow("GITHUB_WORKFLOW_REF", "other/workflow")]
    [DataRow("GITHUB_EVENT_NAME", "push")]
    [DataRow("GITHUB_RUN_ATTEMPT", "2")]
    public void PublishCallerRejectsUnapprovedContextsBeforeAnyExternalEffect(
        string setting, string value)
    {
        using var fixture = new PublisherFixture(0);
        (string preparation, string observation) = CreatePublicationRequest(fixture);
        fixture.Environment[setting] = value;
        using var handler = new ScriptedHttpHandler((_, _) => new(HttpStatusCode.NotFound));
        var options = new ReleaseCliOverrides(HttpClientFactory: () => new(handler, false),
            Environment: fixture.Environment.GetValueOrDefault);

        Assert.ThrowsExactly<InvalidDataException>(() => ReleaseCli.Run(
            ["release", "publish-r2-apt", preparation, fixture.Root, observation, fixture.Keyring,
                fixture.PublisherPath, fixture.DotnetPath], TextWriter.Null, options));
        Assert.IsEmpty(handler.Requests);
        Assert.IsFalse(File.Exists(fixture.ArgsPath));
    }

    [TestMethod]
    [OSCondition(OperatingSystems.Linux)]
    public void PublishCallerAllowsInitialMainDispatchAndSendsOnlyReviewedOriginals()
    {
        using var fixture = new PublisherFixture(0);
        (string preparation, string observation) = CreatePublicationRequest(fixture);
        using var handler = new ScriptedHttpHandler((_, _) => new(HttpStatusCode.NotFound));
        var options = new ReleaseCliOverrides(HttpClientFactory: () => new(handler, false),
            Environment: fixture.Environment.GetValueOrDefault);
        using var output = new StringWriter();

        int? status = ReleaseCli.Run(
            ["release", "publish-r2-apt", preparation, fixture.Root, observation, fixture.Keyring,
                fixture.PublisherPath, fixture.DotnetPath], output, options);

        Assert.AreEqual(0, status);
        Assert.HasCount(3, handler.Requests);
        Assert.IsTrue(File.Exists(fixture.ArgsPath));
        using JsonDocument result = JsonDocument.Parse(output.ToString());
        Assert.AreEqual(3, result.RootElement.GetProperty("steps").GetArrayLength());
    }

    [TestMethod]
    [OSCondition(OperatingSystems.Linux)]
    [DataRow("unknown", "Unknown")]
    [DataRow("conflict", "Conflict")]
    public async Task PublishCallerStopsWhenFreshSignedIndexCannotAuthorizeWrites(
        string scenario, string expectedState)
    {
        using var fixture = new PublisherFixture(0);
        (string preparation, string observation) = CreatePublicationRequest(fixture);
        await using var signer = await SignedFixture.CreateAsync(false, context.CancellationToken);
        File.Copy(signer.Keyring, fixture.Keyring, overwrite: true);
        string version = R2AptRepository.Suites[0].Package("1.1.1").Version;
        string packageHash = scenario == "conflict" ? new string('f', 64) : Debian.Sha256;
        byte[] index = Encoding.UTF8.GetBytes(
            $"Package: cf-ddns-updater\nVersion: {version}\nArchitecture: amd64\n" +
            $"Size: {Original.Length}\nSHA256: {packageHash}\n" +
            "Filename: pool/main/c/cf-ddns-updater/package.deb\n\n");
        byte[] compressed = Compress(index);
        string indexHash = Convert.ToHexStringLower(SHA256.HashData(index));
        string gzipHash = Convert.ToHexStringLower(SHA256.HashData(compressed));
        string manifest = "Suite: trixie\nCodename: trixie\nAcquire-By-Hash: yes\nSHA256:\n" +
            $" {indexHash} {index.Length} main/binary-amd64/Packages\n" +
            $" {gzipHash} {compressed.Length} main/binary-amd64/Packages.gz\n";
        byte[] signed = await signer.SignAsync(manifest, context.CancellationToken);
        byte[] altered = [.. compressed];
        altered[^1] ^= 1;
        using var handler = new ScriptedHttpHandler((request, _) =>
            request.RequestUri!.AbsolutePath switch
            {
                "/dists/trixie/InRelease" => Reply(signed),
                var path when path.EndsWith(indexHash, StringComparison.Ordinal) => Reply(index),
                var path when path.EndsWith(gzipHash, StringComparison.Ordinal) =>
                    Reply(scenario == "unknown" ? altered : compressed),
                _ => new(HttpStatusCode.NotFound),
            });
        var options = new ReleaseCliOverrides(HttpClientFactory: () => new(handler, false),
            Environment: fixture.Environment.GetValueOrDefault);
        using var output = new StringWriter();

        int? status = ReleaseCli.Run(
            ["release", "publish-r2-apt", preparation, fixture.Root, observation, fixture.Keyring,
                fixture.PublisherPath, fixture.DotnetPath], output, options);

        Assert.AreEqual(1, status);
        Assert.IsFalse(File.Exists(fixture.ArgsPath));
        ReleasePublicationResult result = JsonSerializer.Deserialize(output.ToString(),
            TransferJson.Default.ReleasePublicationResult)!;
        Assert.AreEqual(Enum.Parse<ReleaseFileState>(expectedState),
            result.Before.Observation.Files[0].State);
        Assert.IsEmpty(result.Steps);
        Assert.IsNotEmpty(result.Errors);
    }

    private static (string Preparation, string Observation) CreatePublicationRequest(
        PublisherFixture fixture)
    {
        fixture.Environment["GITHUB_REPOSITORY"] = "hcoona/three";
        fixture.Environment["GITHUB_REF"] = "refs/heads/main";
        fixture.Environment["GITHUB_WORKFLOW_REF"] = "hcoona/three/.github/workflows/" +
            "workflow-delivery-v3-r2-apt-release.yml@refs/heads/main";
        fixture.Environment["GITHUB_EVENT_NAME"] = "workflow_dispatch";
        fixture.Environment["GITHUB_RUN_ATTEMPT"] = "1";
        Directory.CreateDirectory(Path.Combine(fixture.Root, "packages"));
        File.WriteAllText(fixture.Keyring, "fixture");
        ReleaseFile[] files = [.. R2AptRepository.Suites.Select(suite =>
            suite.Package("1.1.1") with { Size = Debian.Size, Sha256 = Debian.Sha256 })];
        foreach (ReleaseFile file in files)
            File.WriteAllBytes(Path.Combine(fixture.Root, file.Path), Original);
        string[] required = R2AptPreparation.Required;
        var preparation = new ReleasePreparationResult(new(Subject, files, required,
            [.. required.Select(check => new ReleaseCheck(check, ReleaseCheckStatus.Passed))]),
            new() { ["SemVer2"] = "1.1.1" }, [], []);
        var observation = new ReleaseObservationResult(new(Subject,
            [.. files.Select(file => new ReleaseFileObservation(file.Output, file.Name,
                file.Version, ReleaseFileState.Absent, null, null))],
            [R2AptRepository.IndexCheck],
            [new(R2AptRepository.IndexCheck, ReleaseCheckStatus.Passed)]), []);
        string preparationPath = Path.Combine(fixture.Root, "preparation.json");
        string observationPath = Path.Combine(fixture.Root, "observation.json");
        File.WriteAllText(preparationPath, JsonSerializer.Serialize(preparation,
            TransferJson.Default.ReleasePreparationResult));
        File.WriteAllText(observationPath, JsonSerializer.Serialize(observation,
            TransferJson.Default.ReleaseObservationResult));
        return (preparationPath, observationPath);
    }

    [TestMethod]
    [OSCondition(OperatingSystems.Linux)]
    [DataRow("exact", "Exact", 4)]
    [DataRow("index-digest", "Unknown", 2)]
    [DataRow("gzip-missing-reference", "Unknown", 1)]
    [DataRow("gzip-missing-object", "Unknown", 3)]
    [DataRow("gzip-digest", "Unknown", 3)]
    [DataRow("gzip-size", "Unknown", 3)]
    [DataRow("gzip-invalid", "Unknown", 3)]
    [DataRow("gzip-truncated", "Unknown", 3)]
    [DataRow("gzip-crc", "Unknown", 3)]
    [DataRow("gzip-different", "Unknown", 3)]
    [DataRow("gzip-too-long", "Unknown", 3)]
    [DataRow("index-absent", "Absent", 3)]
    [DataRow("index-duplicate", "Conflict", 3)]
    [DataRow("index-architecture", "Conflict", 3)]
    [DataRow("index-package-size", "Conflict", 3)]
    [DataRow("index-package-digest", "Conflict", 3)]
    [DataRow("index-missing-digest", "Unknown", 3)]
    [DataRow("index-foreign-path", "Unknown", 3)]
    [DataRow("signature", "Unknown", 1)]
    [DataRow("untrusted", "Unknown", 1)]
    [DataRow("package-bytes", "Conflict", 4)]
    [DataRow("suite-missing", "Absent", 1)]
    public async Task PublicObservationChecksTheSignedReleaseIndexAndPackage(
        string scenario, string expectedState, int requestCount)
    {
        await using var fixture = await SignedFixture.CreateAsync(scenario == "untrusted",
            context.CancellationToken);
        string index = $"Package: cf-ddns-updater\nVersion: {Debian.Version}\n" +
            $"Architecture: amd64\nSize: {Debian.Size}\nSHA256: {Debian.Sha256}\n" +
            "Filename: pool/main/c/cf-ddns-updater/package.deb\nDescription: trusted\n\n";
        index = scenario switch
        {
            "index-absent" => index.Replace(Debian.Version, "9.9.9-1+trixie",
                StringComparison.Ordinal),
            "index-duplicate" => index + index,
            "index-architecture" => index.Replace("Architecture: amd64", "Architecture: arm64",
                StringComparison.Ordinal),
            "index-package-size" => index.Replace($"Size: {Debian.Size}", "Size: 99",
                StringComparison.Ordinal),
            "index-package-digest" => index.Replace(Debian.Sha256, new string('f', 64),
                StringComparison.Ordinal),
            "index-missing-digest" => index.Replace($"SHA256: {Debian.Sha256}\n", "",
                StringComparison.Ordinal),
            "index-foreign-path" => index.Replace("pool/main/c/cf-ddns-updater/package.deb",
                "https://elsewhere.invalid/package.deb", StringComparison.Ordinal),
            _ => index,
        };
        byte[] indexBytes = Encoding.UTF8.GetBytes(index);
        string indexHash = Convert.ToHexStringLower(SHA256.HashData(indexBytes));
        byte[] compressed = Compress(scenario switch
        {
            "gzip-different" => Encoding.UTF8.GetBytes(index.Replace("trusted", "changed",
                StringComparison.Ordinal)),
            "gzip-too-long" => [.. indexBytes, (byte)'x'],
            _ => indexBytes,
        });
        if (scenario == "gzip-invalid") compressed = [1, 2, 3];
        if (scenario == "gzip-truncated") compressed = compressed[..^1];
        if (scenario == "gzip-crc") compressed[^8] ^= 1;
        string gzipHash = Convert.ToHexStringLower(SHA256.HashData(compressed));
        int gzipSize = compressed.Length + (scenario == "gzip-size" ? 1 : 0);
        string manifest = "Suite: trixie\nCodename: trixie\nLabel: repository\n" +
            "Acquire-By-Hash: yes\nSHA256:\n" +
            $" {indexHash} {indexBytes.Length} main/binary-amd64/Packages\n" +
            (scenario == "gzip-missing-reference" ? "" :
                $" {gzipHash} {gzipSize} main/binary-amd64/Packages.gz\n");
        byte[] signed = await fixture.SignAsync(manifest, context.CancellationToken);
        if (scenario == "signature")
            signed = Encoding.UTF8.GetBytes(Encoding.UTF8.GetString(signed)
                .Replace("Label: repository", "Label: tampered!!", StringComparison.Ordinal));
        byte[] mismatchedIndex = [.. indexBytes];
        mismatchedIndex[^4] = (byte)'x';
        byte[] mismatchedGzip = [.. compressed];
        mismatchedGzip[^1] ^= 1;

        using var handler = new ScriptedHttpHandler((_, request) => request switch
        {
            0 when scenario == "suite-missing" => new(HttpStatusCode.NotFound),
            0 => Reply(signed),
            1 => Reply(scenario == "index-digest" ? mismatchedIndex : indexBytes),
            2 when scenario == "gzip-missing-object" => new(HttpStatusCode.NotFound),
            2 => Reply(scenario == "gzip-digest" ? mismatchedGzip : compressed),
            _ => Reply(scenario == "package-bytes" ? [3, 2, 1] : Original),
        });
        using var client = new HttpClient(handler);
        var observer = new R2AptObservation(client, new("https://apt.example.invalid/"),
            fixture.Keyring);

        ReleaseObservationResult result = await observer.ObserveAsync(Subject, [Debian],
            context.CancellationToken);

        ReleaseFileObservation file = Assert.ContainsSingle(result.Observation.Files);
        Assert.AreEqual(Enum.Parse<ReleaseFileState>(expectedState), file.State);
        Assert.AreEqual(file.State == ReleaseFileState.Exact ? Debian.Sha256 : null, file.Sha256);
        Assert.AreEqual(file.State == ReleaseFileState.Exact ? Debian.Size : null, file.Size);
        Assert.AreEqual(file.State == ReleaseFileState.Unknown ? ReleaseCheckStatus.Failed :
            ReleaseCheckStatus.Passed, Assert.ContainsSingle(result.Observation.Checks).Status);
        Assert.HasCount(requestCount, handler.Requests);
        Assert.AreEqual("/dists/trixie/InRelease", handler.Requests[0].Uri.AbsolutePath);
        if (requestCount >= 2)
            Assert.AreEqual($"/dists/trixie/main/binary-amd64/by-hash/SHA256/{indexHash}",
                handler.Requests[1].Uri.AbsolutePath);
        if (requestCount >= 3)
            Assert.AreEqual($"/dists/trixie/main/binary-amd64/by-hash/SHA256/{gzipHash}",
                handler.Requests[2].Uri.AbsolutePath);
        if (requestCount == 4)
            Assert.AreEqual("/pool/main/c/cf-ddns-updater/package.deb",
                handler.Requests[3].Uri.AbsolutePath);
    }

    private static byte[] Compress(byte[] bytes)
    {
        using var output = new MemoryStream();
        using (var gzip = new GZipStream(output, CompressionMode.Compress, leaveOpen: true))
            gzip.Write(bytes);
        return output.ToArray();
    }

    [TestMethod]
    [DataRow("first-read")]
    [DataRow("first-swallowed")]
    [DataRow("later-read")]
    [DataRow("later-swallowed")]
    [DataRow("delay")]
    public async Task SettleDeadlineRetainsOnlyCompletedObservationEvidence(string boundary)
    {
        var clock = new FakeTimeProvider();
        TimeSpan deadline = TimeSpan.FromMinutes(15);
        (ReleasePreparationResult preparation, ReleaseObservationResult initial,
            ReleaseObservationResult partial) = SettleFixture();
        ReleaseObservationResult interrupted = partial with
        {
            Observation = partial.Observation with
            {
                Files = [.. partial.Observation.Files.Select(file => file with
                { State = ReleaseFileState.Unknown, Size = null, Sha256 = null })],
            },
            Reads = [new("interrupted", null, "Incomplete observation.")],
        };
        int calls = 0;
        Task<ReleaseObservationResult> settling = ReleaseEngine.SettleAsync(preparation.Prepared,
            (_, token) =>
            {
                calls++;
                if (boundary.StartsWith("first-", StringComparison.Ordinal) ||
                    boundary.StartsWith("later-", StringComparison.Ordinal) && calls == 2)
                {
                    clock.Advance(deadline);
                    if (boundary.EndsWith("-swallowed", StringComparison.Ordinal))
                        return Task.FromResult(interrupted);
                    token.ThrowIfCancellationRequested();
                }
                return Task.FromResult(partial);
            }, partial, deadline, boundary == "delay" ? TimeSpan.FromMinutes(30) : TimeSpan.Zero,
            context.CancellationToken, clock);
        if (boundary == "delay") clock.Advance(deadline);

        ReleaseObservationResult final = await settling;
        bool first = boundary.StartsWith("first-", StringComparison.Ordinal);
        ReleaseFileState[] expected = first
            ? [ReleaseFileState.Unknown, ReleaseFileState.Unknown, ReleaseFileState.Unknown]
            : [ReleaseFileState.Exact, ReleaseFileState.Unknown, ReleaseFileState.Unknown];
        CollectionAssert.AreEqual(expected, final.Observation.Files.Select(file => file.State)
            .ToArray());
        Assert.AreEqual(first ? ReleaseCheckStatus.TimedOut :
            ReleaseCheckStatus.Passed, Assert.ContainsSingle(final.Observation.Checks).Status);
        Assert.AreEqual("settle", final.Reads[^1].Stage);
        if (first) Assert.HasCount(1, final.Reads);
        else Assert.AreEqual("fixture", final.Reads[0].Stage);

        ReleaseFile[] files = preparation.Prepared.Files;
        var success = new NativeCommandResult(NativeTermination.Exited, 0, "", "", 1, null);
        var timeout = new NativeCommandResult(NativeTermination.TimedOut, null, "", "", 1, null);
        var publication = new ReleasePublicationResult(Subject, initial,
            [ReleaseWriteStep.FromR2Apt(new(files[0].Output, success)),
                ReleaseWriteStep.FromR2Apt(new(files[1].Output, timeout))], null, []);
        ReleaseCompletionResult completion = ReleaseEngine.Complete(ReleaseAdapters.R2Apt,
            preparation, initial, final, publication);
        Assert.AreEqual(ReleaseBusinessState.Unknown, completion.Outcome.State);
        Assert.AreEqual(true, completion.MutationAttempted);
    }

    [TestMethod]
    [DataRow("read")]
    [DataRow("swallowed-read")]
    [DataRow("delay")]
    public async Task SettlePropagatesCallerCancellation(string boundary)
    {
        var clock = new FakeTimeProvider();
        using var caller =
            CancellationTokenSource.CreateLinkedTokenSource(context.CancellationToken);
        (ReleasePreparationResult preparation, _, ReleaseObservationResult partial) =
            SettleFixture();
        Task<ReleaseObservationResult> settling = ReleaseEngine.SettleAsync(preparation.Prepared,
            (_, token) =>
            {
                if (boundary != "delay")
                {
                    caller.Cancel();
                    if (boundary == "read") token.ThrowIfCancellationRequested();
                }
                return Task.FromResult(partial);
            }, partial, TimeSpan.FromMinutes(15), TimeSpan.FromMinutes(30), caller.Token, clock);
        if (boundary == "delay") caller.Cancel();

        await Assert.ThrowsAsync<OperationCanceledException>(() => settling);
    }

    [TestMethod]
    [OSCondition(OperatingSystems.Linux)]
    public async Task R2HttpReadInterruptedBySettleDeadlineYieldsUnknownObservation()
    {
        var clock = new FakeTimeProvider();
        TimeSpan deadline = TimeSpan.FromMinutes(15);
        (ReleasePreparationResult preparation, ReleaseObservationResult initial, _) =
            SettleFixture();
        using var fixture = new PublisherFixture(0);
        File.WriteAllText(fixture.Keyring, "fixture");
        using var handler = new ScriptedHttpHandler((_, index, token) =>
        {
            if (index == 0)
                return Task.FromResult(new HttpResponseMessage(HttpStatusCode.NotFound));
            clock.Advance(deadline);
            token.ThrowIfCancellationRequested();
            throw new AssertFailedException("HTTP read escaped the settle deadline.");
        });
        using var client = new HttpClient(handler);
        var observer = new R2AptObservation(client, new("https://apt.example.invalid/"),
            fixture.Keyring);

        ReleaseObservationResult final = await ReleaseEngine.SettleAsync(preparation.Prepared,
            (prepared, token) => observer.ObserveAsync(prepared.Subject, prepared.Files, token),
            initial, deadline, TimeSpan.Zero, context.CancellationToken, clock);

        ReleaseAdapters.R2Apt.ValidateObservation(preparation, final);
        Assert.HasCount(2, handler.Requests);
        Assert.IsTrue(final.Observation.Files.All(file => file.State == ReleaseFileState.Unknown));
        Assert.AreEqual(ReleaseCheckStatus.TimedOut,
            Assert.ContainsSingle(final.Observation.Checks).Status);
        Assert.AreEqual("settle", Assert.ContainsSingle(final.Reads).Stage);
    }

    [TestMethod]
    [OSCondition(OperatingSystems.Linux)]
    [DataRow("settle")]
    [DataRow("caller")]
    [DataRow("process-timeout")]
    public async Task SignatureProcessCancellationPreservesDeadlineAndCallerSemantics(
        string boundary)
    {
        var clock = new FakeTimeProvider();
        TimeSpan deadline = TimeSpan.FromMinutes(15);
        using var caller =
            CancellationTokenSource.CreateLinkedTokenSource(context.CancellationToken);
        (ReleasePreparationResult preparation, ReleaseObservationResult initial, _) =
            SettleFixture();
        using var fixture = new PublisherFixture(0);
        File.WriteAllText(fixture.Keyring, "fixture");
        using var handler = new ScriptedHttpHandler((_, _) =>
            Reply("-----BEGIN PGP SIGNED MESSAGE-----\n"u8.ToArray()));
        using var client = new HttpClient(handler);
        int invocations = 0;
        var observer = new R2AptObservation(client, new("https://apt.example.invalid/"),
            fixture.Keyring, (command, _) =>
            {
                Assert.AreEqual("/usr/bin/gpgv", command.Executable);
                invocations++;
                if (boundary == "settle") clock.Advance(deadline);
                if (boundary == "caller") caller.Cancel();
                NativeTermination termination = boundary == "process-timeout"
                    ? NativeTermination.TimedOut : NativeTermination.Cancelled;
                return Task.FromResult(new NativeCommandResult(termination, null, "", "", 1, null));
            });

        if (boundary == "caller")
        {
            await Assert.ThrowsAsync<OperationCanceledException>(() =>
                observer.ObserveAsync(Subject, [Debian], caller.Token));
        }
        else if (boundary == "settle")
        {
            ReleaseObservationResult final = await ReleaseEngine.SettleAsync(preparation.Prepared,
                (prepared, token) => observer.ObserveAsync(prepared.Subject, prepared.Files, token),
                initial, deadline, TimeSpan.Zero, caller.Token, clock);
            ReleaseAdapters.R2Apt.ValidateObservation(preparation, final);
            Assert.IsTrue(final.Observation.Files.All(file =>
                file.State == ReleaseFileState.Unknown));
            Assert.AreEqual(ReleaseCheckStatus.TimedOut,
                Assert.ContainsSingle(final.Observation.Checks).Status);
        }
        else
        {
            ReleaseObservationResult final = await observer.ObserveAsync(Subject, [Debian],
                caller.Token);
            Assert.AreEqual(ReleaseFileState.Unknown,
                Assert.ContainsSingle(final.Observation.Files).State);
            Assert.AreEqual(ReleaseCheckStatus.Failed,
                Assert.ContainsSingle(final.Observation.Checks).Status);
        }
        Assert.AreEqual(1, invocations);
    }

    private static (ReleasePreparationResult Preparation, ReleaseObservationResult Initial,
        ReleaseObservationResult Partial) SettleFixture()
    {
        ReleaseFile[] files = [.. R2AptRepository.Suites.Select(suite =>
            suite.Package("1.1.1") with { Size = Debian.Size, Sha256 = Debian.Sha256 })];
        string[] checks = R2AptPreparation.Required;
        var preparation = new ReleasePreparationResult(new(Subject, files, checks,
            [.. checks.Select(check => new ReleaseCheck(check, ReleaseCheckStatus.Passed))]),
            new() { ["SemVer2"] = "1.1.1" }, [], []);
        ReleaseObservationResult Snapshot(bool firstExact) => new(new(Subject,
            [.. files.Select((file, index) => new ReleaseFileObservation(file.Output, file.Name,
                file.Version, firstExact && index == 0 ? ReleaseFileState.Exact :
                    ReleaseFileState.Absent, firstExact && index == 0 ? file.Size : null,
                firstExact && index == 0 ? file.Sha256 : null))],
            [R2AptRepository.IndexCheck],
            [new(R2AptRepository.IndexCheck, ReleaseCheckStatus.Passed)]),
            [new("fixture", 200, "Completed observation.")]);
        return (preparation, Snapshot(false), Snapshot(true));
    }

    [TestMethod]
    [OSCondition(OperatingSystems.Linux)]
    public async Task MissingKeyringFailsBeforeAnyPublicRequest()
    {
        using var handler = new ScriptedHttpHandler((_, _) => new(HttpStatusCode.OK));
        using var client = new HttpClient(handler);
        string missing = Path.Combine(Path.GetTempPath(), Guid.NewGuid().ToString("N"),
            "keyring.gpg");
        var observer = new R2AptObservation(client, new("https://apt.example.invalid/"), missing);

        await Assert.ThrowsExactlyAsync<InvalidDataException>(() =>
            observer.ObserveAsync(Subject, [Debian], context.CancellationToken));
        Assert.IsEmpty(handler.Requests);
    }

    [TestMethod]
    [OSCondition(OperatingSystems.Linux)]
    [DataRow("matching", true)]
    [DataRow("wrong-keyring", false)]
    [DataRow("wrong-passphrase", false)]
    public async Task SigningPreflightRequiresTheReviewedKeyAndPassphrase(
        string scenario, bool succeeds)
    {
        const string correctPassphrase = "fixture-signing-password";
        CancellationToken token = context.CancellationToken;
        await using var fixture = await SignedFixture.CreateAsync(scenario == "wrong-keyring",
            token, correctPassphrase);
        string fingerprint = await fixture.SigningFingerprintAsync(token);
        await fixture.KillSigningAgentAsync(token);
        string root = AppContext.BaseDirectory;
        while (!File.Exists(Path.Combine(root, "global.json")))
            root = Path.GetDirectoryName(root) ??
                throw new InvalidDataException("Missing source root.");
        string script = Path.Combine(root, "src", "private", "app", "workflow-delivery", "Release",
            "r2-apt-signing-preflight.sh");
        var environment = new Dictionary<string, string?>
        {
            ["PATH"] = "/usr/bin:/bin",
            ["HOME"] = fixture.Root,
            ["GNUPGHOME"] = fixture.SigningHome,
            ["APT_SIGNING_FINGERPRINT"] = fingerprint,
            ["APT_SIGNING_PASSPHRASE"] = scenario == "wrong-passphrase"
                ? "incorrect-password" : correctPassphrase,
        };

        NativeCommandResult result = await NativeProcess.ExecuteAsync(new("/usr/bin/bash",
            fixture.Root, [script, fixture.Keyring], 30, environment, InheritEnvironment: false),
            token);

        Assert.AreEqual(NativeTermination.Exited, result.Termination);
        Assert.AreEqual(succeeds, result.ExitCode == 0);
        Assert.IsEmpty(Directory.EnumerateDirectories(fixture.SigningHome, "preflight.*"));
    }

    [TestMethod]
    [DataRow(0, true, false)]
    [DataRow(1, false, true)]
    [DataRow(42, false, true)]
    public void PublisherExitIsProjectedAsAcknowledgedOrAmbiguous(int exitCode,
        bool acknowledged, bool ambiguous)
    {
        var command = new NativeCommandResult(NativeTermination.Exited, exitCode, "", "", 1, null);
        ReleaseWriteStep step = ReleaseWriteStep.FromR2Apt(new(Debian.Output, command));
        OperationAttempt operation = PublicationBinding.Project(step);

        Assert.AreEqual(new OperationId("r2-apt", Debian.Output), operation.Operation);
        Assert.AreEqual(acknowledged, operation.Acknowledged);
        Assert.AreEqual(ambiguous, operation.Ambiguous);
        Assert.ThrowsExactly<InvalidDataException>(() => PublicationBinding.Project(
            step with { Acknowledged = !step.Acknowledged }));
    }

    [TestMethod]
    [OSCondition(OperatingSystems.Linux)]
    [DoNotParallelize]
    [DataRow("trixie", 0)]
    [DataRow("noble", 1)]
    [DataRow("resolute", 0)]
    public async Task PublisherPassesOnlyTheSelectedSuiteOriginalAndCredentials(
        string suite, int exitCode)
    {
        using var fixture = new PublisherFixture(exitCode);
        ReleaseFile file = R2AptRepository.Suites.Single(s => s.Codename == suite)
            .Package("1.1.0") with
        { Size = Debian.Size, Sha256 = Debian.Sha256 };
        string? previous = Environment.GetEnvironmentVariable("R2_APT_UNRELATED_FIXTURE");
        Environment.SetEnvironmentVariable("R2_APT_UNRELATED_FIXTURE", "unrelated-sensitive-value");
        try
        {
            ReleaseWriteStep step = await fixture.Publisher.PublishAsync(file, fixture.Root,
                context.CancellationToken);

            string[] expected = [fixture.PublisherPath, "publish", "--endpoint",
                "https://aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.r2.cloudflarestorage.com", "--bucket",
                "fixture-bucket", "--suite", suite, "--components", "main", "--component", "main",
                "--architectures", "amd64", "--signing-key", new string('B', 40), "--keyring",
                fixture.Keyring, "--timeout-seconds", "900", "--",
                Path.Combine(fixture.Root, file.Path)];
            CollectionAssert.AreEqual(expected, File.ReadAllLines(fixture.ArgsPath));
            Dictionary<string, string> actualEnvironment = File
                .ReadAllLines(fixture.EnvironmentPath)
                .Select(line => line.Split('=', 2))
                .ToDictionary(parts => parts[0], parts => parts[1], StringComparer.Ordinal);
            CollectionAssert.AreEquivalent(PublisherEnvironmentNames,
                actualEnvironment.Keys.ToArray());
            Assert.AreEqual("fixture-access", actualEnvironment["AWS_ACCESS_KEY_ID"]);
            Assert.AreEqual("fixture-secret", actualEnvironment["AWS_SECRET_ACCESS_KEY"]);
            Assert.AreEqual("fixture-session", actualEnvironment["AWS_SESSION_TOKEN"]);
            Assert.AreEqual("fixture-passphrase", actualEnvironment["APT_SIGNING_PASSPHRASE"]);
            Assert.AreEqual(fixture.Root, actualEnvironment["TMPDIR"]);
            Assert.AreEqual(fixture.Root, actualEnvironment["PWD"]);
            Assert.AreEqual(fixture.Root, actualEnvironment["HOME"]);
            Assert.AreEqual(Path.Combine(fixture.Root, "gnupg"), actualEnvironment["GNUPGHOME"]);
            Assert.AreEqual("/usr/bin:/bin", actualEnvironment["PATH"]);
            Assert.AreEqual("/fixture/dotnet", actualEnvironment["DOTNET_ROOT"]);
            Assert.IsFalse(actualEnvironment.ContainsKey("R2_APT_UNRELATED_FIXTURE"));

            Assert.AreEqual(exitCode == 0, step.Acknowledged);
            Assert.AreEqual(exitCode != 0, step.Ambiguous);
            Assert.AreEqual(exitCode, step.Command?.ExitCode);
            Assert.AreEqual("", step.Command?.Stdout);
            Assert.AreEqual("", step.Command?.Stderr);
            var before = new ReleaseObservationResult(new(Subject, [], [], []), []);
            var receipt = new ReleasePublicationResult(Subject, before, [step], null, []);
            string retained = JsonSerializer.Serialize(receipt,
                TransferJson.Default.ReleasePublicationResult);
            Assert.DoesNotContain("fixture-access", retained);
            Assert.DoesNotContain("fixture-secret", retained);
            Assert.DoesNotContain("fixture-passphrase", retained);
            Assert.DoesNotContain("fixture-session", retained);
            Assert.DoesNotContain("unrelated-sensitive-value", retained);
            Assert.DoesNotContain("native-output-marker", retained);
        }
        finally
        {
            Environment.SetEnvironmentVariable("R2_APT_UNRELATED_FIXTURE", previous);
        }
    }

    [TestMethod]
    [OSCondition(OperatingSystems.Linux)]
    [DataRow("missing-secret")]
    [DataRow("missing-session")]
    [DataRow("bad-account")]
    [DataRow("bad-fingerprint")]
    public async Task PublisherRejectsInvalidConfigurationBeforeLaunching(string scenario)
    {
        using var fixture = new PublisherFixture(0);
        switch (scenario)
        {
            case "missing-secret": fixture.Environment.Remove("AWS_SECRET_ACCESS_KEY"); break;
            case "missing-session": fixture.Environment.Remove("AWS_SESSION_TOKEN"); break;
            case "bad-account": fixture.Environment["R2_ACCOUNT_ID"] = new string('g', 32); break;
            case "bad-fingerprint":
                fixture.Environment["APT_SIGNING_FINGERPRINT"] = new string('Z', 40);
                break;
        }

        await Assert.ThrowsExactlyAsync<InvalidDataException>(() =>
            fixture.Publisher.PublishAsync(Debian, fixture.Root, context.CancellationToken));
        Assert.IsFalse(File.Exists(fixture.ArgsPath));
        Assert.IsFalse(File.Exists(fixture.EnvironmentPath));
    }

    private static HttpResponseMessage Reply(byte[] bytes) => new(HttpStatusCode.OK)
    { Content = new ByteArrayContent(bytes) };

    private sealed class PublisherFixture : IDisposable
    {
        private readonly DirectoryInfo directory =
            Directory.CreateTempSubdirectory("r2-apt-publish-");
        private readonly string executable;

        internal PublisherFixture(int exitCode)
        {
            executable = Path.Combine(Root, "fake-dotnet");
            File.WriteAllText(executable, "#!/bin/sh\n" +
                "printf '%s\\n' \"$@\" > \"$HOME/args\"\n" +
                "/usr/bin/env > \"$HOME/environment\"\n" +
                "printf '%s\\n' \"native-output-marker $AWS_SECRET_ACCESS_KEY\"\n" +
                "printf '%s\\n' \"native-output-marker $APT_SIGNING_PASSPHRASE\" >&2\n" +
                $"exit {exitCode}\n");
            if (!OperatingSystem.IsWindows())
                File.SetUnixFileMode(executable, UnixFileMode.UserRead | UnixFileMode.UserWrite |
                    UnixFileMode.UserExecute);
            Environment = new(StringComparer.Ordinal)
            {
                ["R2_ACCOUNT_ID"] = new string('a', 32),
                ["R2_APT_BUCKET"] = "fixture-bucket",
                ["APT_SIGNING_FINGERPRINT"] = new string('B', 40),
                ["PATH"] = "/usr/bin:/bin",
                ["HOME"] = Root,
                ["GNUPGHOME"] = Path.Combine(Root, "gnupg"),
                ["AWS_ACCESS_KEY_ID"] = "fixture-access",
                ["AWS_SECRET_ACCESS_KEY"] = "fixture-secret",
                ["AWS_SESSION_TOKEN"] = "fixture-session",
                ["APT_SIGNING_PASSPHRASE"] = "fixture-passphrase",
                ["DOTNET_ROOT"] = "/fixture/dotnet",
                ["RUNNER_TEMP"] = Root,
            };
        }

        internal string Root => directory.FullName;
        internal string DotnetPath => executable;
        internal string PublisherPath => Path.Combine(Root, "publisher.dll");
        internal string Keyring => Path.Combine(Root, "trusted.gpg");
        internal string ArgsPath => Path.Combine(Root, "args");
        internal string EnvironmentPath => Path.Combine(Root, "environment");
        internal Dictionary<string, string> Environment { get; }
        internal R2AptPublication Publisher => new(executable, PublisherPath, Keyring,
            Environment.GetValueOrDefault);
        public void Dispose() => directory.Delete(recursive: true);
    }

    private sealed class SignedFixture(DirectoryInfo root, string trustedHome, string signingHome)
        : IAsyncDisposable
    {
        internal string Root => root.FullName;
        internal string SigningHome => signingHome;
        internal string Keyring => Path.Combine(root.FullName, "trusted.gpg");

        internal static async Task<SignedFixture> CreateAsync(bool untrusted,
            CancellationToken token, string passphrase = "")
        {
            DirectoryInfo root = Directory.CreateTempSubdirectory("r2-apt-test-");
            string trusted = Path.Combine(root.FullName, "trusted");
            string signer = untrusted ? Path.Combine(root.FullName, "other") : trusted;
            var fixture = new SignedFixture(root, trusted, signer);
            try
            {
                await GenerateAsync(trusted, passphrase, token);
                await RunAsync("/usr/bin/gpg", ["--homedir", trusted, "--batch", "--output",
                    fixture.Keyring, "--export"], token);
                if (untrusted) await GenerateAsync(signer, passphrase, token);
                return fixture;
            }
            catch
            {
                await fixture.DisposeAsync();
                throw;
            }
        }

        internal async Task<byte[]> SignAsync(string manifest, CancellationToken token)
        {
            string source = Path.Combine(root.FullName, "release");
            string signed = Path.Combine(root.FullName, "InRelease");
            await File.WriteAllTextAsync(source, manifest, new UTF8Encoding(false), token);
            await RunAsync("/usr/bin/gpg", ["--homedir", signingHome, "--batch", "--yes",
                "--pinentry-mode", "loopback", "--passphrase", "", "--clearsign", "--output",
                signed, source], token);
            return await File.ReadAllBytesAsync(signed, token);
        }

        internal async Task<string> SigningFingerprintAsync(CancellationToken token)
        {
            string listing = await RunAsync("/usr/bin/gpg", ["--homedir", signingHome,
                "--batch", "--with-colons", "--list-secret-keys"], token);
            return listing.Split('\n')
                .First(line => line.StartsWith("fpr:", StringComparison.Ordinal)).Split(':')[9];
        }

        internal Task<string> KillSigningAgentAsync(CancellationToken token) =>
            RunAsync("/usr/bin/gpgconf", ["--homedir", signingHome, "--kill", "all"], token);

        private static async Task GenerateAsync(string home, string passphrase,
            CancellationToken token)
        {
            Directory.CreateDirectory(home);
            if (!OperatingSystem.IsWindows())
                File.SetUnixFileMode(home, UnixFileMode.UserRead | UnixFileMode.UserWrite |
                    UnixFileMode.UserExecute);
            await RunAsync("/usr/bin/gpg", ["--homedir", home, "--batch", "--pinentry-mode",
                "loopback", "--passphrase", passphrase, "--quick-generate-key",
                "APT Fixture <fixture@example.invalid>", "ed25519", "sign", "0"], token);
        }

        public async ValueTask DisposeAsync()
        {
            foreach (string home in new[] { trustedHome, signingHome }.Distinct())
                if (Directory.Exists(home))
                    await RunAsync("/usr/bin/gpgconf", ["--homedir", home, "--kill", "all"],
                        CancellationToken.None);
            root.Delete(recursive: true);
        }

        private static async Task<string> RunAsync(string program, string[] arguments,
            CancellationToken token)
        {
            var start = new ProcessStartInfo(program)
            { RedirectStandardError = true, RedirectStandardOutput = true };
            foreach (string argument in arguments) start.ArgumentList.Add(argument);
            using Process process = Process.Start(start) ??
                throw new InvalidOperationException(program);
            Task<string> stderr = process.StandardError.ReadToEndAsync(token);
            Task<string> stdout = process.StandardOutput.ReadToEndAsync(token);
            await process.WaitForExitAsync(token);
            if (process.ExitCode != 0)
                throw new InvalidOperationException($"{program} failed: {await stderr}");
            return await stdout;
        }
    }
}
