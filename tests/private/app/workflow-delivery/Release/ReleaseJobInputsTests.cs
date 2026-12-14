using System.Text.Json;
using Microsoft.VisualStudio.TestTools.UnitTesting;
using WorkflowDelivery.Release;
using WorkflowDelivery.Destinations;
using WorkflowDelivery.Ecosystems;
using WorkflowDelivery.Platform;

namespace WorkflowDelivery.Tests.Release;

[TestClass]
public sealed class ReleaseJobInputsTests
{
    private const string FullPortableRoster = "linux-x64,linux-arm64,win-x64,osx-x64,osx-arm64";

    [TestMethod]
    [DataRow("ruby", "github-packages", "buddy", "github-packages-ruby")]
    [DataRow("ruby", "rubygems", "official", "rubygems")]
    [DataRow("python", "testpypi", "buddy", "testpypi")]
    [DataRow("python", "pypi", "official", "pypi")]
    [DataRow("npm", "github-packages", "buddy", "github-packages-npm")]
    [DataRow("npm", "npmjs", "official", "npmjs")]
    [DataRow("nuget", "github-packages", "buddy", "github-packages-nuget")]
    [DataRow("github-release", "github-release-prerelease", "buddy",
        "github-release-prerelease")]
    [DataRow("github-release", "github-release", "official", "github-release")]
    public void RequestRetainsNativeSubjectAndTypedTools(string ecosystem, string destination,
        string channel, string expectedDestination)
    {
        using var fixture = new Caller(ecosystem, destination);
        fixture.Run("request");
        ReleaseSubject subject = fixture.Subject();
        Assert.AreEqual(fixture.Env["GITHUB_SHA"], subject.Revision);
        Assert.AreEqual("refs/heads/feature", subject.SelectedRef);
        Assert.AreEqual(channel, subject.Channel);
        Assert.AreEqual(expectedDestination, subject.Destination);
        Assert.IsTrue(subject.DryRun);
        Assert.IsFalse(File.Exists(fixture.At("control/producer.json")));
        Assert.IsFalse(File.Exists(fixture.At("prepared/producer.json")));
        using JsonDocument request = JsonDocument.Parse(File.ReadAllText(fixture.At(
            "prepared/request.json")));
        Assert.AreEqual(fixture.Env["GITHUB_WORKSPACE"], request.RootElement.GetProperty(
            "checkout").GetString());
        Assert.AreEqual(fixture.At("preparation-scratch"), request.RootElement.GetProperty(
            "scratch").GetString());
        if (ecosystem == "ruby")
        {
            Assert.AreEqual("selected-ruby", request.RootElement.GetProperty(
                "tools").GetProperty("ruby").GetString());
            Assert.AreEqual("selected-mise", request.RootElement.GetProperty(
                "tools").GetProperty("mise").GetString());
        }
        if (ecosystem is "ruby" or "python")
            Assert.AreEqual(fixture.Env["MISE_DATA_DIR"], request.RootElement.GetProperty(
                "miseDataDirectory").GetString());
    }

    [TestMethod]
    [DataRow("hcoona-release-smoke-ruby", "github-packages",
        "tests/private/app/workflow-delivery/fixtures/products/hcoona-release-smoke-ruby/")]
    [DataRow("hcoona-release-smoke-ruby", "rubygems",
        "tests/private/app/workflow-delivery/fixtures/products/hcoona-release-smoke-ruby/")]
    [DataRow("asciidoctor-latexmath", "github-packages",
        "src/public/lib/asciidoctor-latexmath/")]
    [DataRow("asciidoctor-latexmath", "rubygems", "src/public/lib/asciidoctor-latexmath/")]
    public void RubyRequestSelectsTheDispatchedUnit(string unit, string destination,
        string directory)
    {
        using var fixture = new Caller("ruby", destination);
        fixture.Env["UNIT"] = unit;
        fixture.Run("request");
        ReleaseSubject subject = fixture.Subject();
        Assert.AreEqual(unit, subject.Unit);
        Assert.AreEqual(directory + "workflow-delivery.release-unit.yml", subject.Declaration);
        Assert.IsTrue(File.Exists(Path.Combine(RepositoryToolSelection.SourceRoot,
            subject.Declaration)), subject.Declaration);
    }

    [TestMethod]
    [DataRow("another-gem", "github-packages")]
    [DataRow("", "github-packages")]
    public void UnsupportedRubyUnitStopsBeforePreparation(string unit, string destination)
    {
        using var fixture = new Caller("ruby", destination);
        fixture.Env["UNIT"] = unit;
        foreach (string[] entry in new[] { new[] { "request" }, ["receive", "publication"],
            ["state"] })
            Assert.ThrowsExactly<InvalidDataException>(() => fixture.Run(entry));
        Assert.IsFalse(Directory.Exists(fixture.At("prepared")));
        Assert.IsFalse(Directory.Exists(fixture.At("preparation-scratch")));
    }

    [TestMethod]
    [DataRow("hcoona-release-smoke-python", "testpypi",
        "tests/private/app/workflow-delivery/fixtures/products/hcoona-release-smoke-python/")]
    [DataRow("hcoona-release-smoke-python", "pypi",
        "tests/private/app/workflow-delivery/fixtures/products/hcoona-release-smoke-python/")]
    [DataRow("nbgv-python", "testpypi", "src/public/lib/nbgv-python/")]
    [DataRow("nbgv-python", "pypi", "src/public/lib/nbgv-python/")]
    public void PythonRequestSelectsTheDispatchedUnit(string unit, string destination,
        string directory)
    {
        using var fixture = new Caller("python", destination);
        fixture.Env["UNIT"] = unit;
        fixture.Run("request");
        ReleaseSubject subject = fixture.Subject();
        Assert.AreEqual(unit, subject.Unit);
        Assert.AreEqual(directory + "workflow-delivery.release-unit.yml", subject.Declaration);
        Assert.IsTrue(File.Exists(Path.Combine(RepositoryToolSelection.SourceRoot,
            subject.Declaration)), subject.Declaration);
    }

    [TestMethod]
    [DataRow("hcoona-release-smoke-github-packages", "github-packages",
        "tests/private/app/workflow-delivery/fixtures/products/" +
        "hcoona-release-smoke-github-packages/")]
    [DataRow("circular-list", "github-packages", "src/public/lib/CircularList/")]
    [DataRow("circular-list", "nugetorg", "src/public/lib/CircularList/")]
    [DataRow("hjg-pngcs", "nugetorg", "src/public/lib/Hjg.Pngcs/")]
    [DataRow("memoization", "nugetorg", "src/public/lib/Memoization/")]
    [DataRow("microsoft-extensions-logging-mstest", "nugetorg",
        "src/public/lib/MicrosoftExtensions.Logging.MSTest/")]
    [DataRow("microsoft-extensions-logging-xunit", "nugetorg",
        "src/public/lib/MicrosoftExtensions.Logging.Xunit/")]
    [DataRow("microsoft-extensions-logging-xunit-v3", "nugetorg",
        "src/public/lib/MicrosoftExtensions.Logging.Xunit.V3/")]
    [DataRow("microsoft-extensions-options-dedup-change-extensions", "nugetorg",
        "src/public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/")]
    [DataRow("phi-failure-detector", "nugetorg", "src/public/lib/PhiFailureDetector/")]
    [DataRow("webhdfs-extensions-file-providers", "nugetorg",
        "src/public/lib/WebHdfs.Extensions.FileProviders/")]
    public void NuGetRequestSelectsTheDispatchedUnit(string unit, string destination,
        string directory)
    {
        using var fixture = new Caller("nuget", destination);
        fixture.Env["UNIT"] = unit;
        fixture.Run("request");
        ReleaseSubject subject = fixture.Subject();
        Assert.AreEqual(unit, subject.Unit);
        Assert.AreEqual(destination == "nugetorg" ? "official" : "buddy", subject.Channel);
        Assert.AreEqual(destination == "nugetorg" ? "nugetorg" : "github-packages-nuget",
            subject.Destination);
        Assert.AreEqual(directory + "workflow-delivery.release-unit.yml", subject.Declaration);
        Assert.IsTrue(File.Exists(Path.Combine(RepositoryToolSelection.SourceRoot,
            subject.Declaration)), subject.Declaration);
    }

    [TestMethod]
    [DataRow("hcoona-release-smoke-github-packages", "nugetorg")]
    [DataRow("microsoft-extensions-logging-xunit-v3", "github-packages")]
    [DataRow("another-package", "github-packages")]
    [DataRow("circular-list", "github-packages-nuget")]
    [DataRow("", "github-packages")]
    public void UnsupportedNuGetUnitStopsBeforePreparation(string unit, string destination)
    {
        using var fixture = new Caller("nuget", destination);
        fixture.Env["UNIT"] = unit;
        foreach (string[] entry in new[] { new[] { "request" }, ["receive", "publication"],
            ["state"] })
            Assert.ThrowsExactly<InvalidDataException>(() => fixture.Run(entry));
        Assert.IsFalse(Directory.Exists(fixture.At("prepared")));
        Assert.IsFalse(Directory.Exists(fixture.At("preparation-scratch")));
    }

    [TestMethod]
    [DataRow("another-distribution", "testpypi")]
    [DataRow("", "testpypi")]
    public void UnsupportedPythonUnitStopsBeforePreparation(string unit, string destination)
    {
        using var fixture = new Caller("python", destination);
        fixture.Env["UNIT"] = unit;
        foreach (string[] entry in new[] { new[] { "request" }, ["receive", "publication"],
            ["state"] })
            Assert.ThrowsExactly<InvalidDataException>(() => fixture.Run(entry));
        Assert.IsFalse(Directory.Exists(fixture.At("prepared")));
        Assert.IsFalse(Directory.Exists(fixture.At("preparation-scratch")));
    }

    [TestMethod]
    [DataRow("hcoona-release-smoke-npm", "github-packages", "true",
        "tests/private/app/workflow-delivery/fixtures/products/hcoona-release-smoke-npm/")]
    [DataRow("hcoona-release-smoke-npm", "npmjs", "true",
        "tests/private/app/workflow-delivery/fixtures/products/hcoona-release-smoke-npm/")]
    [DataRow("hexo-renderer-asciidoc", "github-packages", "false",
        "src/public/lib/hexo-renderer-asciidoc/")]
    [DataRow("hexo-renderer-asciidoc", "npmjs", "true", "src/public/lib/hexo-renderer-asciidoc/")]
    public void NpmRequestSelectsTheDispatchedUnit(string unit, string destination, string dry,
        string directory)
    {
        using var fixture = new Caller("npm", destination);
        fixture.Env["UNIT"] = unit;
        fixture.Env["DRY_RUN"] = dry;
        fixture.Env["GITHUB_RUN_ATTEMPT"] = "1";
        fixture.Run("request");
        ReleaseSubject subject = fixture.Subject();
        Assert.AreEqual(unit, subject.Unit);
        Assert.AreEqual(directory + "workflow-delivery.release-unit.yml", subject.Declaration);
        Assert.IsTrue(File.Exists(Path.Combine(RepositoryToolSelection.SourceRoot,
            subject.Declaration)), subject.Declaration);
    }

    [TestMethod]
    [DataRow("hexo-renderer-asciidoc", "npmjs", "refs/heads/main", true)]
    [DataRow("hexo-renderer-asciidoc", "npmjs", "refs/heads/feature", false)]
    [DataRow("hcoona-release-smoke-npm", "npmjs", "refs/heads/main", false)]
    [DataRow("another-package", "github-packages", "refs/heads/feature", false)]
    [DataRow("", "github-packages", "refs/heads/feature", false)]
    public void OfficialLiveNpmRequestAcceptsOnlyLiveUnitsFromMain(string unit,
        string destination, string selectedRef, bool accepted)
    {
        using var fixture = new Caller("npm", destination);
        fixture.Env["UNIT"] = unit;
        fixture.Env["DRY_RUN"] = "false";
        fixture.Env["GITHUB_RUN_ATTEMPT"] = "1";
        fixture.Env["GITHUB_REF"] = selectedRef;
        if (accepted)
        {
            fixture.Run("request");
            Assert.AreEqual("official", fixture.Subject().Channel);
            Assert.IsFalse(fixture.Subject().DryRun);
            return;
        }
        Assert.ThrowsExactly<InvalidDataException>(() => fixture.Run("request"));
        Assert.IsFalse(Directory.Exists(fixture.At("prepared")));
        Assert.IsFalse(Directory.Exists(fixture.At("preparation-scratch")));
    }

    [TestMethod]
    public void ReceivedPreparationBindsRequestSubjectOnce()
    {
        using var fixture = new Caller("npm");
        fixture.Run("request");
        ReleaseSubject subject = fixture.Subject();
        fixture.Preparation(subject with { Revision = new string('b', 40) });
        Assert.ThrowsExactly<InvalidDataException>(() => fixture.Run("receive", "observation"));
        Assert.IsFalse(Directory.Exists(fixture.At("observation")));

        fixture.Preparation(subject);
        fixture.Run("receive", "observation");
        Assert.IsTrue(Directory.Exists(fixture.At("observation")));
        Assert.ThrowsExactly<InvalidDataException>(() => fixture.Run("receive", "observation"));
    }

    [TestMethod]
    public void ReceivedUnqualifiedPreparationStopsBeforePhaseOutput()
    {
        using var fixture = new Caller("npm");
        fixture.Run("request");
        fixture.Preparation(fixture.Subject(), status: ReleaseCheckStatus.Failed);
        Assert.ThrowsExactly<InvalidDataException>(() => fixture.Run("receive", "publication"));
        Assert.IsFalse(Directory.Exists(fixture.At("publication")));
    }

    [TestMethod]
    public void OriginalTransferRetainsBytesAndRejectsEscapingInputs()
    {
        using var fixture = new Caller("python");
        fixture.Run("request");
        ReleaseSubject subject = fixture.Subject();
        fixture.Preparation(subject);
        Directory.CreateDirectory(fixture.At("preparation-scratch/build"));
        byte[] original = [0, 1, 255, 13, 10];
        File.WriteAllBytes(fixture.At("preparation-scratch/build/original"), original);
        fixture.Run("originals");
        CollectionAssert.AreEqual(original, File.ReadAllBytes(fixture.At(
            "prepared/build/original")));
        Assert.ThrowsExactly<IOException>(() => fixture.Run("originals"));
        foreach (string path in new[] { "build/../../escape", "C:/absolute" })
        {
            fixture.Preparation(subject, path);
            Assert.ThrowsExactly<InvalidDataException>(() => fixture.Run("originals"));
        }
    }

    [TestMethod]
    public void InvalidOperationsAndLiveRerunsCreateNoState()
    {
        using var fixture = new Caller("ruby");
        Assert.ThrowsExactly<InvalidDataException>(() => fixture.Run("receive", "../escape"));
        Assert.ThrowsExactly<InvalidDataException>(() => fixture.Run("unsupported"));
        // A live rerun stops at every job entry, including jobs a partial rerun repeats.
        fixture.Env["DRY_RUN"] = "false";
        foreach (string[] entry in new[] { new[] { "request" }, ["receive", "publication"],
            ["state"] })
            Assert.Contains("reruns", Assert.ThrowsExactly<InvalidDataException>(() =>
                fixture.Run(entry)).Message);
        Assert.IsFalse(Directory.Exists(fixture.At("prepared")));
        Assert.IsFalse(Directory.Exists(fixture.At("publication")));
        fixture.Env["DRY_RUN"] = "true";
        fixture.Env["GITHUB_REPOSITORY"] = "other/repo";
        Assert.ThrowsExactly<InvalidDataException>(() => fixture.Run("request"));
        Assert.IsFalse(Directory.Exists(fixture.At("preparation-scratch")));
    }

    [TestMethod]
    [DataRow("source-config", "source-tools.json")]
    [DataRow("publisher-config", "publisher-tools.json")]
    public void ConcreteConfigsUseSelectedToolsAndFreshScratch(string operation, string file)
    {
        using var fixture = new Caller("ruby");
        fixture.Run(operation, "selected-scratch");
        using JsonDocument config = JsonDocument.Parse(File.ReadAllText(fixture.At(file)));
        Assert.AreEqual("selected-ruby", config.RootElement.GetProperty("ruby").GetString());
        Assert.ThrowsExactly<InvalidDataException>(() =>
            fixture.Run(operation, "selected-scratch"));
    }

    [TestMethod]
    [DataRow("cf-ddns-updater", FullPortableRoster)]
    [DataRow("coding-agent-notifier", FullPortableRoster)]
    public void OfficialPortableRequestUsesItsDeclaredRunnerRoster(string unit, string rids)
    {
        using var fixture = new Caller("github-release", GithubReleaseUnit.OfficialDestination);
        fixture.Env["DRY_RUN"] = "false";
        fixture.Env["GITHUB_RUN_ATTEMPT"] = "1";
        fixture.Env["GITHUB_REF"] = "refs/heads/main";
        fixture.Env["UNIT"] = unit;

        fixture.Run("request");

        ReleaseSubject subject = fixture.Subject();
        Assert.AreEqual($"src/public/app/{unit}/workflow-delivery.release-unit.yml",
            subject.Declaration);
        Assert.AreEqual("official", subject.Channel);
        GithubReleaseUnit admitted = ReleaseUnitCatalog.AdmitGithubRelease(subject).Unit;
        Assert.IsNotNull(admitted.Portable);
        CollectionAssert.AreEqual(rids.Split(','), admitted.DeclaredPortableRids);
    }

    [TestMethod]
    [DataRow("", false)]
    [DataRow("13", true)]
    public void PortableProducerInputsRespectDeclaredSubset(string extraArtifactId, bool reject)
    {
        string[] declared = ["linux-x64", "win-x64"];
        var environment = new Dictionary<string, string>(StringComparer.Ordinal)
        {
            ["PART_LINUX_X64"] = "11",
            ["PART_WIN_X64"] = "12",
            ["PART_LINUX_ARM64"] = extraArtifactId,
        };

        if (reject)
        {
            var failure = Assert.ThrowsExactly<InvalidDataException>(() =>
                ReleaseJobInputs.PortableProducerInputs(declared,
                    name => environment.GetValueOrDefault(name)).ToArray());
            Assert.AreEqual("Undeclared portable producer artifact.", failure.Message);
            return;
        }

        (string, string)[] expected =
            [("linux-x64", "PART_LINUX_X64"), ("win-x64", "PART_WIN_X64")];
        CollectionAssert.AreEqual(expected, ReleaseJobInputs.PortableProducerInputs(declared,
            name => environment.GetValueOrDefault(name)).ToArray());
    }

    [TestMethod]
    [DataRow(true)]
    [DataRow(false)]
    public void CopilotPortableJoinRequiresExactlyItsDeclaredProducerArtifacts(bool complete)
    {
        const string unitId = "coding-agent-notifier";
        const string version = "1.0.0";
        using var fixture = new Caller("github-release", GithubReleaseUnit.OfficialDestination);
        fixture.Env["DRY_RUN"] = "false";
        fixture.Env["GITHUB_RUN_ATTEMPT"] = "1";
        fixture.Env["GITHUB_REF"] = "refs/heads/main";
        fixture.Env["UNIT"] = unitId;
        GithubReleaseUnit unit = ReleaseUnitCatalog.GithubRelease(unitId);
        var request = new ReleaseSubject(fixture.Env["GITHUB_SHA"], fixture.Env["GITHUB_REF"],
            unitId, unit.Declaration, "official", GithubReleaseUnit.OfficialDestination, false);
        PortableReleaseSubject subject = PortableReleaseSubject.From(request,
            fixture.Env["GITHUB_RUN_ID"], fixture.Env["GITHUB_RUN_ATTEMPT"]);
        var plan = new PortableReleasePlan(subject, version, version, true, "fixture-sdk",
            "Release notes.");
        Directory.CreateDirectory(fixture.At("portable-plan"));
        File.WriteAllText(fixture.At("portable-plan/plan.json"),
            JsonSerializer.Serialize(plan, TransferJson.Default.PortableReleasePlan));

        WriteProducer("linux-x64", "PART_LINUX_X64", "11");
        WriteProducer("linux-arm64", "PART_LINUX_ARM64", "12");
        WriteProducer("win-x64", "PART_WIN_X64", "13");
        WriteProducer("osx-x64", "PART_OSX_X64", "14");
        if (complete)
            WriteProducer("osx-arm64", "PART_OSX_ARM64", "15");

        string resultPath = fixture.At("prepared/preparation.json");
        if (!complete)
        {
            var failure = Assert.ThrowsExactly<InvalidDataException>(
                () => fixture.Run("portable-join"));
            Assert.AreEqual("Missing caller input: PART_OSX_ARM64", failure.Message);
            Assert.IsFalse(File.Exists(resultPath));
            return;
        }

        fixture.Run("portable-join");
        ReleasePreparationResult result = JsonSerializer.Deserialize(File.ReadAllText(resultPath),
            TransferJson.Default.ReleasePreparationResult)!;
        CollectionAssert.AreEqual(FullPortableRoster.Split(','),
            result.Prepared.Files.Select(file => file.Output).ToArray());
        foreach (ReleaseFile file in result.Prepared.Files)
        {
            string path = fixture.At("prepared/" + file.Path);
            Assert.AreEqual(file.Output, File.ReadAllText(path));
            Assert.AreEqual((file.Size, file.Sha256), OwnedFile.Measure(path));
        }

        void WriteProducer(string rid, string input, string artifactId)
        {
            fixture.Env[input] = artifactId;
            string part = "portable-parts/" + rid;
            Directory.CreateDirectory(fixture.At(part + "/originals"));
            ReleaseFile output = unit.PortableOutput(rid, version);
            string path = fixture.At(part + "/originals/" + output.Name);
            File.WriteAllText(path, rid);
            (long size, string digest) = OwnedFile.Measure(path);
            ReleaseCheck[] checks = [.. PortableReleaseJoin.RequiredChecks.Select(
                check => new ReleaseCheck(check, ReleaseCheckStatus.Passed))];
            var producer = new PortableReleasePart(subject, rid,
                output with { Size = size, Sha256 = digest }, checks);
            File.WriteAllText(fixture.At(part + "/part.json"),
                JsonSerializer.Serialize(producer, TransferJson.Default.PortableReleasePart));
        }
    }

    [TestMethod]
    [DataRow("qualified", true)]
    [DataRow("qualified", false)]
    [DataRow("missing-linux", true)]
    [DataRow("missing-linux", false)]
    [DataRow("extra", true)]
    [DataRow("changed", true)]
    [DataRow("unchecked", true)]
    public void BridgeBuddyJoinsOnlyTheQualifiedPair(string delivery, bool dryRun)
    {
        using var fixture = new Caller("github-release");
        GithubReleaseUnit unit = ReleaseUnitCatalog.GithubRelease("dev-credential-bridge");
        fixture.Env["UNIT"] = unit.Id;
        fixture.Env["DRY_RUN"] = dryRun ? "true" : "false";
        if (!dryRun)
        {
            fixture.Env["GITHUB_REF"] = "refs/heads/main";
            fixture.Env["GITHUB_RUN_ATTEMPT"] = "1";
        }
        var request = new ReleaseSubject(fixture.Env["GITHUB_SHA"], fixture.Env["GITHUB_REF"],
            unit.Id, unit.Declaration, "buddy", GithubReleaseUnit.BuddyDestination, dryRun);
        PortableReleaseSubject subject = PortableReleaseSubject.From(request,
            fixture.Env["GITHUB_RUN_ID"], fixture.Env["GITHUB_RUN_ATTEMPT"]);
        const string version = "1.0.0-beta.1";
        var plan = new PortableReleasePlan(subject, version, version, false, "fixture-sdk", null);
        Directory.CreateDirectory(fixture.At("portable-plan"));
        File.WriteAllText(fixture.At("portable-plan/plan.json"),
            JsonSerializer.Serialize(plan, TransferJson.Default.PortableReleasePlan));

        ReleaseFile windows = StagePart("win-x64", "PART_WIN_X64", "11");
        ReleaseFile? linux = delivery == "missing-linux"
            ? null : StagePart("linux-x64", "PART_LINUX_X64", "12");
        string resultPath = fixture.At("prepared/preparation.json");
        if (delivery != "qualified")
        {
            if (delivery == "extra") fixture.Env["PART_LINUX_ARM64"] = "13";
            Assert.ThrowsExactly<InvalidDataException>(() => fixture.Run("portable-join"));
            Assert.IsFalse(File.Exists(resultPath));
            Assert.IsFalse(File.Exists(fixture.At("prepared/" + windows.Name)));
            return;
        }

        fixture.Run("portable-join");
        ReleasePreparationResult result = JsonSerializer.Deserialize(File.ReadAllText(resultPath),
            TransferJson.Default.ReleasePreparationResult)!;
        Assert.AreEqual(request, result.Prepared.Subject);
        CollectionAssert.AreEquivalent(new[] { windows, linux! }, result.Prepared.Files);
        foreach (ReleaseFile output in result.Prepared.Files)
            Assert.AreEqual(output.Output, File.ReadAllText(fixture.At("prepared/" + output.Name)));

        ReleaseFile StagePart(string rid, string variable, string artifact)
        {
            string part = "portable-parts/" + rid;
            fixture.Env[variable] = artifact;
            Directory.CreateDirectory(fixture.At(part + "/originals"));
            ReleaseFile output = unit.PortableOutput(rid, version);
            string path = fixture.At(part + "/originals/" + output.Name);
            File.WriteAllText(path, rid);
            (long size, string digest) = OwnedFile.Measure(path);
            ReleaseCheck[] checks = [.. PortableReleaseJoin.RequiredChecks
                .Where(check => delivery != "unchecked" || rid == "win-x64" ||
                    check != "clean-consumer").Select(check => new ReleaseCheck(check,
                        ReleaseCheckStatus.Passed))];
            var producer = new PortableReleasePart(subject, rid,
                output with { Size = size, Sha256 = digest }, checks);
            File.WriteAllText(fixture.At(part + "/part.json"),
                JsonSerializer.Serialize(producer, TransferJson.Default.PortableReleasePart));
            if (delivery == "changed" && rid == "linux-x64") File.WriteAllText(path, "modified!");
            return producer.File;
        }
    }

    [TestMethod]
    [DataRow("github-release", "refs/heads/main", "dev-credential-bridge")]
    [DataRow("github-release-prerelease", "refs/heads/feature", "dev-credential-bridge")]
    [DataRow("github-release", "refs/heads/feature", "image-occlusion-editor")]
    [DataRow("github-release", "refs/heads/feature", "cf-ddns-updater")]
    [DataRow("github-release-prerelease", "refs/heads/main", "cf-ddns-updater")]
    [DataRow("github-release", "refs/heads/feature", "coding-agent-notifier")]
    [DataRow("github-release-prerelease", "refs/heads/main", "coding-agent-notifier")]
    [DataRow("github-release-prerelease", "refs/tags/v1", "image-occlusion-editor")]
    [DataRow("github-release-prerelease", "refs/heads/feature", "another-app")]
    [DataRow("github-packages", "refs/heads/main", "image-occlusion-editor")]
    // Live Official GitHub Release is main-only; every job entry stops an ineligible
    // request, unit or destination before preparation.
    public void UnsupportedGithubReleaseRequestStopsBeforePreparation(string destination,
        string reference, string unit)
    {
        using var fixture = new Caller("github-release", destination);
        fixture.Env["DRY_RUN"] = "false";
        fixture.Env["GITHUB_RUN_ATTEMPT"] = "1";
        fixture.Env["GITHUB_REF"] = reference;
        fixture.Env["UNIT"] = unit;
        foreach (string[] entry in new[] { new[] { "request" }, ["receive", "publication"],
            ["state"] })
            Assert.ThrowsExactly<InvalidDataException>(() => fixture.Run(entry));
        Assert.IsFalse(Directory.Exists(fixture.At("prepared")));
        Assert.IsFalse(Directory.Exists(fixture.At("preparation-scratch")));
    }

    private sealed class Caller : IDisposable
    {
        private readonly string root = Path.Combine(Path.GetTempPath(), "release-caller-" +
            Guid.NewGuid().ToString("N"));
        private readonly string ecosystem;
        internal Dictionary<string, string> Env { get; }
        internal Caller(string ecosystem, string? destination = null)
        {
            this.ecosystem = ecosystem;
            Directory.CreateDirectory(At("control"));
            Env = new()
            {
                ["RUNNER_TEMP"] = root,
                ["DESTINATION"] = destination ?? (
                    ecosystem switch
                    {
                        "ruby" => "github-packages",
                        "python" => "testpypi",
                        "npm" => "github-packages",
                        "nuget" => "github-packages",
                        "github-release" => GithubReleaseUnit.BuddyDestination,
                        _ => throw new InvalidOperationException()
                    }),
                ["GITHUB_SHA"] = new string('a', 40),
                ["GITHUB_REF"] = "refs/heads/feature",
                ["GITHUB_RUN_ID"] = "123",
                ["GITHUB_RUN_ATTEMPT"] = "2",
                ["DRY_RUN"] = "true",
                ["GITHUB_REPOSITORY"] = "hcoona/three",
                ["GITHUB_WORKSPACE"] = root,
                ["RUBY_EXECUTABLE"] = "selected-ruby",
                ["GEM_EXECUTABLE"] = "selected-gem",
                ["DOTNET_EXECUTABLE"] = "selected-dotnet",
                ["UV_EXECUTABLE"] = "selected-uv",
                ["MISE_EXECUTABLE"] = "selected-mise",
                ["PYTHON_EXECUTABLE"] = "selected-python",
                ["MISE_DATA_DIR"] = At("mise"),
                ["GITHUB_OUTPUT"] = At("output"),
                ["UNIT"] = ecosystem switch
                {
                    "python" => "hcoona-release-smoke-python",
                    "npm" => "hcoona-release-smoke-npm",
                    "github-release" => "image-occlusion-editor",
                    "nuget" => "hcoona-release-smoke-github-packages",
                    _ => "hcoona-release-smoke-ruby",
                },
            };
        }
        internal string At(string path) => Path.Combine(root, path);
        internal void Run(params string[] args) => Assert.AreEqual(0, ReleaseJobInputs.Run(
            ["release", "job-inputs", ecosystem, .. args], name => Env.GetValueOrDefault(name)));
        internal ReleaseSubject Subject()
        {
            using JsonDocument request = JsonDocument.Parse(File.ReadAllText(At(
                "prepared/request.json")));
            return request.RootElement.GetProperty("subject").Deserialize(
                TransferJson.Default.ReleaseSubject)!;
        }
        internal void Preparation(ReleaseSubject subject, string path = "build/original",
            ReleaseCheckStatus status = ReleaseCheckStatus.Passed)
        {
            var prepared = new PreparedRelease(subject, [new("build", "output",
                ecosystem == "npm" ? "npm-tarball" : "package",
                ecosystem == "npm" ? ReleaseUnitCatalog.Npm(subject.Unit).PackageName(subject)
                    : "fixture", "1.0",
                path, 5, new string('a', 64))], ["check"], [new("check", status)]);
            string json = JsonSerializer.Serialize(new ReleasePreparationResult(prepared,
                new(StringComparer.Ordinal), [], []),
                    TransferJson.Default.ReleasePreparationResult);
            File.WriteAllText(At("prepared/preparation.json"), json);
        }
        public void Dispose() => Directory.Delete(root, true);
    }
}
