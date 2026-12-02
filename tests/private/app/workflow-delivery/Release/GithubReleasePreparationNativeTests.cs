using System.IO.Compression;
using System.Security.Cryptography;
using System.Text.Json;
using WorkflowDelivery.Destinations;
using WorkflowDelivery.Ecosystems;
using WorkflowDelivery.Platform;
using WorkflowDelivery.Release;

namespace WorkflowDelivery.Tests.Release;

[TestClass]
public sealed class GithubReleasePreparationNativeTests(TestContext context)
{
    private static readonly string[] AzureAuthPayload =
    [
        "azureauth-unofficial.exe", "msalruntime.dll",
        "profiles/visual-studio-legacy-wam.json", "COPYING", "COPYING.LESSER",
        "LGPL-3.0-linking-exception.txt", "THIRD-PARTY-NOTICES.txt", "README.md",
    ];

    private static readonly string[] AzureAuthConsumerArguments = ["--version", "--help"];

    // The real ImageOcclusionEditor recipe on Windows: the product's scripts, ISCC, the
    // silent install and the portable extraction. CI retains the originals as evidence.
    [TestMethod]
    [TestCategory("GithubReleaseNativePreparation")]
    [Timeout(4200000, CooperativeCancellation = true)]
    public async Task NativePreparationBuildsAndConsumesBothAssets()
    {
        CancellationToken token = context.CancellationToken;
        GithubReleaseUnit unit = ReleaseUnitCatalog.GithubRelease("image-occlusion-editor");
        string source = AppContext.BaseDirectory;
        while (!File.Exists(Path.Combine(source, "global.json")) ||
            !Directory.Exists(Path.Combine(source, unit.ProductDirectory)))
            source = Path.GetDirectoryName(source) ??
                throw new InvalidDataException("Missing source root.");
        string root = Directory.CreateTempSubdirectory("github-release-native-").FullName;
        string evidence = EvidenceDirectory("github-release-native");
        try
        {
            string checkout = Path.Combine(root, "c");
            string scratch = Directory.CreateDirectory(Path.Combine(root, "s")).FullName;
            string revision = (await Git(source, "rev-parse", "HEAD")).Trim();
            await Git(source, "clone", "-c", "core.longpaths=true", "--shared", "--no-checkout",
                "--", source, checkout);
            await Git(checkout, "checkout", "--detach", revision);
            var subject = new ReleaseSubject(revision, "refs/heads/development",
                unit.Id, unit.Declaration, "buddy",
                GithubReleaseUnit.BuddyDestination, false);
            ReleasePreparationResult result = await GithubReleasePreparation.PrepareAsync(
                new(subject, checkout, scratch), token);
            await File.WriteAllTextAsync(Path.Combine(evidence, "preparation.json"),
                JsonSerializer.Serialize(result,
                    TransferJson.Default.ReleasePreparationResult), token);
            foreach (ReleaseFile file in result.Prepared.Files)
                File.Copy(Path.Combine(scratch, file.Path), Path.Combine(evidence, file.Name));

            Assert.IsEmpty(result.Errors, JsonSerializer.Serialize(result.Commands
                .Where(command => !command.Result.Succeeded).Select(command => new
                {
                    command.Check,
                    command.Command.Executable,
                    command.Command.Arguments,
                    command.Result.Termination,
                    command.Result.ExitCode,
                    command.Result.Error,
                    command.Result.Stdout,
                    command.Result.Stderr,
                })));
            ReleaseAdapters.GithubRelease.ValidatePreparation(result);
            ReleaseEngine.VerifyOriginals(result.Prepared, scratch);
            string version = result.Native["version"];
            Assert.AreEqual("buddy/image-occlusion-editor/v" + version, result.Native["tag"]);
            CollectionAssert.AreEquivalent(new[]
            {
                unit.Asset("inno-installer", version),
                unit.Asset("portable-zip", version),
            }, result.Prepared.Files.Select(file => file.Name).ToArray());
            using ZipArchive portable = ZipFile.OpenRead(Path.Combine(evidence,
                unit.Asset("portable-zip", version)));
            Assert.IsNotNull(portable.GetEntry(unit.Executable));
            Assert.IsNotNull(portable.GetEntry(unit.Editor));
            Assert.IsTrue(result.Commands.Any(command => command.Check == "installer-consumer"));

            string product = Path.Combine(checkout, unit.ProductDirectory);
            foreach (string consumer in new[] { "installed", "portable" })
            {
                string directory = Path.Combine(scratch, "consumers", consumer);
                foreach (string document in new[]
                {
                    "README.md", "CHANGELOG.md", "LICENSE", "LICENSE.GPL3.txt",
                    "LICENSE.MIT.txt", "THIRD-PARTY-NOTICES.TXT",
                })
                    CollectionAssert.AreEqual(File.ReadAllBytes(Path.Combine(product, document)),
                        File.ReadAllBytes(Path.Combine(directory, document)),
                        $"{consumer}: {document}");

                foreach (string input in new[]
                {
                    "ImageOcclusionEditor.exe.config", "Update-LocalSvgEditor.ps1",
                    "packages.lock.json",
                })
                    Assert.IsFalse(File.Exists(Path.Combine(directory, input)),
                        $"{consumer} contains build input {input}.");
            }
        }
        finally
        {
            try { Directory.Delete(root, recursive: true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }

        async Task<string> Git(string directory, params string[] arguments)
        {
            // Match the release caller's checkout, which does not fetch LFS content.
            NativeCommandResult outcome = await NativeProcess.ExecuteAsync(new("git", directory,
                arguments, 300,
                new Dictionary<string, string?> { ["GIT_LFS_SKIP_SMUDGE"] = "1" }), token);
            Assert.IsTrue(outcome.Succeeded, outcome.Stderr);
            return outcome.Stdout;
        }
    }
    [TestMethod]
    [TestCategory("GithubReleaseNativePreparation")]
    [Timeout(4200000, CooperativeCancellation = true)]
    public async Task NativeAzureAuthBuddyPreparationRetainsQualifiedOriginal()
    {
        CancellationToken token = context.CancellationToken;
        GithubReleaseUnit unit = ReleaseUnitCatalog.GithubRelease("azureauth-unofficial");
        string source = AppContext.BaseDirectory;
        while (!File.Exists(Path.Combine(source, "global.json")) ||
            !Directory.Exists(Path.Combine(source, unit.ProductDirectory)))
            source = Path.GetDirectoryName(source) ??
                throw new InvalidDataException("Missing source root.");
        string root = Directory.CreateTempSubdirectory("azureauth-release-native-").FullName;
        string evidence = EvidenceDirectory("azureauth-release-native");
        try
        {
            string checkout = Path.Combine(root, "c");
            string scratch = Directory.CreateDirectory(Path.Combine(root, "s")).FullName;
            string revision = (await Git(source, "rev-parse", "HEAD")).Trim();
            await Git(source, "clone", "-c", "core.longpaths=true", "--shared", "--no-checkout",
                "--", source, checkout);
            await Git(checkout, "checkout", "--detach", revision);
            var subject = new ReleaseSubject(revision, "refs/heads/development", unit.Id,
                unit.Declaration, "buddy", GithubReleaseUnit.BuddyDestination, true);
            ReleasePreparationResult result = await GithubReleasePreparation.PrepareAsync(
                new(subject, checkout, scratch), token);
            await File.WriteAllTextAsync(Path.Combine(evidence, "preparation.json"),
                JsonSerializer.Serialize(result, TransferJson.Default.ReleasePreparationResult),
                token);
            foreach (ReleaseFile file in result.Prepared.Files)
                File.Copy(Path.Combine(scratch, file.Path), Path.Combine(evidence, file.Name));

            Assert.IsEmpty(result.Errors, JsonSerializer.Serialize(result.Errors));
            var consumers = result.Commands.Where(command => command.Check == "portable-consumer")
                .Select(command => command.Command).ToArray();
            CollectionAssert.AreEquivalent(AzureAuthConsumerArguments,
                consumers.Select(command => command.Arguments.Single()).ToArray());
            foreach (NativeCommand consumer in consumers)
            {
                Assert.AreEqual(Environment.SystemDirectory, consumer.Environment!["PATH"]);
                Assert.IsNull(consumer.Environment["GITHUB_TOKEN"]);
            }
            ReleaseAdapters.GithubRelease.ValidatePreparation(result);
            ReleaseEngine.VerifyOriginals(result.Prepared, scratch);
            ReleaseFile original = Assert.ContainsSingle(result.Prepared.Files.Where(file =>
                file.Name == "azureauth-unofficial-" + result.Native["version"] + "-win-x64.zip"));
            Assert.AreEqual("azureauth-unofficial-" + result.Native["version"] + "-win-x64.zip",
                original.Name);
            string stem = Path.GetFileNameWithoutExtension(original.Name);
            CollectionAssert.AreEquivalent(new[] { original.Name, original.Name + ".sha256",
                stem + "-symbols.zip", stem + "-symbols.zip.sha256" },
                result.Prepared.Files.Select(file => file.Name).ToArray());
            string retained = Path.Combine(evidence, original.Name);
            Assert.AreEqual(original.Size, new FileInfo(retained).Length);
            using (FileStream stream = File.OpenRead(retained))
                Assert.AreEqual(original.Sha256, Convert.ToHexStringLower(SHA256.HashData(stream)));
            using (ZipArchive archive = ZipFile.OpenRead(retained))
                CollectionAssert.AreEquivalent(AzureAuthPayload, archive.Entries
                    .Where(entry => entry.Name.Length != 0)
                    .Select(entry => entry.FullName).ToArray());

            string officialScratch = Directory.CreateDirectory(
                Path.Combine(root, "official")).FullName;
            var official = subject with
            {
                Channel = "official",
                Destination =
                GithubReleaseUnit.OfficialDestination
            };
            ReleasePreparationResult rejected = await GithubReleasePreparation.PrepareAsync(
                new(official, checkout, officialScratch), token);
            Assert.IsNotEmpty(rejected.Errors);
            Assert.IsEmpty(rejected.Prepared.Files);
        }
        finally
        {
            try { Directory.Delete(root, recursive: true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }

        async Task<string> Git(string directory, params string[] arguments)
        {
            NativeCommandResult outcome = await NativeProcess.ExecuteAsync(new("git", directory,
                arguments, 300,
                new Dictionary<string, string?> { ["GIT_LFS_SKIP_SMUDGE"] = "1" }), token);
            Assert.IsTrue(outcome.Succeeded, outcome.Stderr);
            return outcome.Stdout;
        }
    }
    private string EvidenceDirectory(string recipe)
    {
        string root = Environment.GetEnvironmentVariable("WDV3_GITHUB_RELEASE_PREPARATION_EVIDENCE")
            ?? context.TestResultsDirectory!;
        return Directory.CreateDirectory(Path.Combine(root, recipe)).FullName;
    }

}
