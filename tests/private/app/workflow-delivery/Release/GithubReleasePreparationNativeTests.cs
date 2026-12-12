using System.IO.Compression;
using System.Security.Cryptography;
using System.Text.Json;
using WorkflowDelivery.Destinations;
using WorkflowDelivery.Ecosystems;
using WorkflowDelivery.Platform;
using WorkflowDelivery.Release;

namespace WorkflowDelivery.Tests.Release;

[TestClass]
// Separate scratch directories still share the runner's NuGet package cache.
[DoNotParallelize]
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

    [TestMethod]
    [TestCategory("GithubReleaseNativePreparation")]
    [Timeout(4200000, CooperativeCancellation = true)]
    public async Task NativeBridgePreparationQualifiesAndRetainsTheOriginalBundle()
    {
        CancellationToken token = context.CancellationToken;
        GithubReleaseUnit unit = ReleaseUnitCatalog.GithubRelease("dev-credential-bridge");
        string source = AppContext.BaseDirectory;
        while (!File.Exists(Path.Combine(source, "global.json")) ||
            !Directory.Exists(Path.Combine(source, unit.ProductDirectory)))
            source = Path.GetDirectoryName(source) ??
                throw new InvalidDataException("Missing source root.");
        DirectoryInfo root = Directory.CreateTempSubdirectory("dcb-");
        string evidence = EvidenceDirectory("bridge-release-native");
        try
        {
            string checkout = Path.Combine(root.FullName, "c");
            string revision = (await Git(source, "rev-parse", "HEAD")).Trim();
            await Git(source, "clone", "-c", "core.longpaths=true", "--shared", "--no-checkout",
                "--", source, checkout);
            await Git(checkout, "checkout", "--detach", revision);
            var subject = new ReleaseSubject(revision, "refs/heads/development", unit.Id,
                unit.Declaration, "buddy", GithubReleaseUnit.BuddyDestination, true);
            PortableReleasePlan plan = await PortableArchivePreparation.PlanAsync(
                PortableReleaseSubject.From(subject, "1", "1"), unit, checkout,
                root.CreateSubdirectory("plan").FullName, token);
            string originals = root.CreateSubdirectory("originals").FullName;
            PortableReleasePart part = await PortableArchivePreparation.PrepareAsync(plan,
                unit, "win-x64", checkout, root.CreateSubdirectory("build").FullName, originals,
                token, failure => context.WriteLine(
                    $"{failure.Check} ({failure.Result.ExitCode}): {failure.Result.Stderr}"));
            await File.WriteAllTextAsync(Path.Combine(evidence, "part.json"),
                JsonSerializer.Serialize(part, TransferJson.Default.PortableReleasePart), token);
            string joined = root.CreateSubdirectory("joined").FullName;
            ReleasePreparationResult result = await PortableArchivePreparation.JoinAsync(
                subject, plan, unit, [new("win-x64", "1", originals, part)], joined, token);
            await File.WriteAllTextAsync(Path.Combine(evidence, "preparation.json"),
                JsonSerializer.Serialize(result, TransferJson.Default.ReleasePreparationResult),
                token);

            ReleaseAdapters.GithubRelease.ValidatePreparation(result);
            ReleaseEngine.VerifyOriginals(result.Prepared, joined);
            ReleaseFile original = Assert.ContainsSingle(result.Prepared.Files);
            Assert.AreEqual($"dev-credential-bridge-{plan.Version}-win-x64.zip", original.Name);
            Assert.AreEqual(revision, result.Native["commit"]);
            Assert.AreEqual("buddy/dev-credential-bridge/v" + plan.Version, result.Native["tag"]);
            GithubReleaseTarget target = DestinationBindings.GithubRelease(result.Prepared);
            Assert.IsTrue(target.RequireReleaseBodyMatch);
            Assert.Contains(original.Sha256, target.ReleaseNotes!);
            string retained = Path.Combine(evidence, original.Name);
            string path = Path.Combine(joined, original.Path);
            File.Copy(path, retained);
            ReleaseEngine.VerifyOriginals(result.Prepared, evidence);

            string extracted = Path.Combine(root.FullName, "clean install");
            ZipFile.ExtractToDirectory(retained, extracted);
            PortableBundle.RequireLayout(extracted);
            Assert.IsFalse(File.Exists(Path.Combine(extracted, "bin", "keyring.exe")));
            foreach (string required in new[]
            {
                "bin/dev-credential-bridge.exe", "bin/git-credential-devcred-bridge.exe",
                "libexec/nuget/CredentialProvider.DevCredentialBridge.dll",
                "libexec/keyring/keyring.exe", "share/python/dev_credential_bridge_keyring.py",
                "README.md", "share/licenses/COPYING",
            })
            {
                string entry = Path.Combine(extracted, required);
                string saved = Path.Combine(root.FullName, "saved");
                File.Move(entry, saved);
                Assert.ThrowsExactly<InvalidDataException>(() =>
                    PortableBundle.RequireLayout(extracted), required);
                File.WriteAllBytes(entry, []);
                Assert.ThrowsExactly<InvalidDataException>(() =>
                    PortableBundle.RequireLayout(extracted), required);
                File.Move(saved, entry, overwrite: true);
            }

            // A replacement of the same length must fail even after a successful join.
            using (FileStream archive = File.Open(path, FileMode.Open, FileAccess.ReadWrite))
            {
                int first = archive.ReadByte();
                archive.Position = 0;
                archive.WriteByte((byte)(first ^ 1));
            }
            Assert.ThrowsExactly<InvalidDataException>(() =>
                ReleaseEngine.VerifyOriginals(result.Prepared, joined));
        }
        finally
        {
            try { root.Delete(recursive: true); }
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
