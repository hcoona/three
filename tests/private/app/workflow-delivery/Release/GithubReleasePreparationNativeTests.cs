using System.Formats.Tar;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text.Json;
using WorkflowDelivery.Destinations;
using WorkflowDelivery.Ecosystems;
using WorkflowDelivery.Platform;
using WorkflowDelivery.Release;
using WorkflowDelivery.Repository;

namespace WorkflowDelivery.Tests.Release;

[TestClass]
// Separate scratch directories still share the runner's NuGet package cache.
[DoNotParallelize]
public sealed class GithubReleasePreparationNativeTests(TestContext context)
{
    private static readonly string[] EntraAuthPayload =
    [
        "entra-auth-unofficial.exe", "msalruntime.dll",
        "profiles/visual-studio-legacy-wam.json", "COPYING", "COPYING.LESSER",
        "LGPL-3.0-linking-exception.txt", "THIRD-PARTY-NOTICES.txt", "README.md",
    ];

    private static readonly string[] EntraAuthConsumerArguments = ["--version", "--help"];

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
    public async Task NativeEntraAuthOfficialPreparationRetainsQualifiedOriginal()
    {
        CancellationToken token = context.CancellationToken;
        GithubReleaseUnit unit = ReleaseUnitCatalog.GithubRelease("entra-auth-unofficial");
        string source = AppContext.BaseDirectory;
        while (!File.Exists(Path.Combine(source, "global.json")) ||
            !Directory.Exists(Path.Combine(source, unit.ProductDirectory)))
            source = Path.GetDirectoryName(source) ??
                throw new InvalidDataException("Missing source root.");
        string root = Directory.CreateTempSubdirectory("entra-auth-release-native-").FullName;
        string evidence = EvidenceDirectory("entra-auth-release-native");
        try
        {
            string checkout = Path.Combine(root, "c");
            string scratch = Directory.CreateDirectory(Path.Combine(root, "s")).FullName;
            string revision = (await Git(source, "rev-parse", "HEAD")).Trim();
            await Git(source, "clone", "-c", "core.longpaths=true", "--shared", "--no-checkout",
                "--", source, checkout);
            await Git(checkout, "checkout", "--detach", revision);
            string redirected = Directory.CreateDirectory(Path.Combine(root, "redirected"))
                .FullName;
            string marker = Path.Combine(redirected, "existing-output.txt");
            await File.WriteAllTextAsync(marker, "pre-existing output", token);
            string packager = Path.Combine(checkout, unit.ProductDirectory,
                "packaging", "windows", "package.ps1");
            string publishHook = Path.Combine(root, "publish-layout.targets");
            await File.WriteAllTextAsync(publishHook, """
                <Project>
                  <PropertyGroup Condition="'$(IlcUseEnvironmentalTools)' == 'true'">
                    <NativeOutputPath>$(MSBuildThisFileDirectory)redirected\</NativeOutputPath>
                  </PropertyGroup>
                </Project>
                """, token);
            await RefuseOverride("ArtifactsPath", redirected);
            await RefuseOverride("CustomAfterDirectoryBuildTargets", publishHook);
            Assert.AreEqual("pre-existing output", await File.ReadAllTextAsync(marker, token));
            CollectionAssert.AreEqual(new[] { marker }, Directory.GetFiles(redirected));
            Assert.IsEmpty(Directory.GetDirectories(redirected));
            Assert.IsFalse(Directory.Exists(Path.Combine(checkout, unit.ProductDirectory,
                "Cli", "obj")));

            async Task RefuseOverride(string name, string value)
            {
                NativeCommandResult refused = await NativeProcess.ExecuteAsync(new("pwsh",
                    checkout, ["-NoLogo", "-NoProfile", "-NonInteractive", "-File", packager,
                        "-AllowNonPublicRelease"], 60,
                    new Dictionary<string, string?> { [name] = value }), token);
                Assert.IsFalse(refused.Succeeded);
                Assert.Contains("ambient output override: " + name, refused.Stderr);
            }

            // Exercise live-mode preparation without invoking a publisher.
            var subject = new ReleaseSubject(revision, "refs/heads/main", unit.Id,
                unit.Declaration, "official", GithubReleaseUnit.OfficialDestination, false);
            ReleasePreparationResult result = await GithubReleasePreparation.PrepareAsync(
                new(subject, checkout, scratch), token);
            await File.WriteAllTextAsync(Path.Combine(evidence, "preparation.json"),
                JsonSerializer.Serialize(result, TransferJson.Default.ReleasePreparationResult),
                token);
            foreach (ReleaseFile file in result.Prepared.Files)
                File.Copy(Path.Combine(scratch, file.Path), Path.Combine(evidence, file.Name));

            Assert.IsEmpty(result.Errors, JsonSerializer.Serialize(result.Errors));
            var nativeBuild = Assert.ContainsSingle(result.Commands.Where(command =>
                command.Check == "build"));
            Assert.Contains("Native toolchain: MSVC 14.52.37025; Windows SDK 10.0.26100.0;",
                nativeBuild.Result.Stdout);
            Assert.Contains(@"\VC\Tools\MSVC\14.52.37025\bin\Hostx64\x64\link.exe"" @""",
                nativeBuild.Result.Stdout);
            var consumers = result.Commands.Where(command => command.Check == "portable-consumer")
                .Select(command => command.Command).ToArray();
            CollectionAssert.AreEquivalent(EntraAuthConsumerArguments,
                consumers.Select(command => command.Arguments.Single()).ToArray());
            foreach (NativeCommand consumer in consumers)
            {
                Assert.AreEqual(Environment.SystemDirectory, consumer.Environment!["PATH"]);
                Assert.IsNull(consumer.Environment["GITHUB_TOKEN"]);
            }
            ReleaseAdapters.GithubRelease.ValidatePreparation(result);
            ReleaseEngine.VerifyOriginals(result.Prepared, scratch);
            ReleaseFile original = Assert.ContainsSingle(result.Prepared.Files.Where(file =>
                file.Name == "entra-auth-unofficial-" + result.Native["version"] + "-win-x64.zip"));
            Assert.AreEqual("entra-auth-unofficial-" + result.Native["version"] + "-win-x64.zip",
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
                CollectionAssert.AreEquivalent(EntraAuthPayload, archive.Entries
                    .Where(entry => entry.Name.Length != 0)
                    .Select(entry => entry.FullName).ToArray());

            Assert.AreEqual("true", result.Native["public-release"]);
            Assert.AreEqual("1.0.0", result.Native["version"]);
            Assert.AreEqual("release/entra-auth-unofficial/v1.0.0", result.Native["tag"]);

            PreparedRelease qualified = result.Prepared;
            Assert.AreEqual(subject, qualified.Subject);
            Assert.IsFalse(qualified.Subject.DryRun);
            var wrongRef = subject with { SelectedRef = "refs/heads/development" };
            Assert.ThrowsExactly<InvalidDataException>(() =>
                ReleaseAdapters.GithubRelease.ValidatePreparation(result with
                {
                    Prepared = qualified with { Subject = wrongRef },
                }));
            Assert.Contains("Windows 11 x64 portable Native AOT package",
                qualified.ReleaseNotes!);

            // A path-filtered commit can change HEAD without changing the package suffix.
            string nonPublicCheckout = Path.Combine(root, "n");
            await Git(source, "clone", "-c", "core.longpaths=true", "--shared", "--no-checkout",
                "--", source, nonPublicCheckout);
            await Git(nonPublicCheckout, "checkout", "--detach", revision);
            string documentation = Path.Combine(unit.ProductDirectory, "docs", "project.md");
            await File.AppendAllTextAsync(Path.Combine(nonPublicCheckout, documentation),
                "\n<!-- Synthetic version-projection fixture. -->\n", token);
            await Git(nonPublicCheckout, "add", "--", documentation);
            await Git(nonPublicCheckout, "-c", "user.name=Validation",
                "-c", "user.email=validation@example.invalid", "-c", "commit.gpgSign=false",
                "commit", "-m", "Change a file outside Entra version filters");
            string nonPublicRevision = (await Git(nonPublicCheckout, "rev-parse", "HEAD")).Trim();
            string nonPublicScratch = Directory.CreateDirectory(Path.Combine(root, "ns"))
                .FullName;
            var nonPublicSubject = subject with
            {
                Revision = nonPublicRevision,
                SelectedRef = "refs/heads/development",
                DryRun = true,
            };
            ReleasePreparationResult nonPublic = await GithubReleasePreparation.PrepareAsync(
                new(nonPublicSubject, nonPublicCheckout, nonPublicScratch), token);
            await File.WriteAllTextAsync(Path.Combine(evidence, "nonpublic-preparation.json"),
                JsonSerializer.Serialize(nonPublic, TransferJson.Default.ReleasePreparationResult),
                token);
            Assert.IsEmpty(nonPublic.Errors, JsonSerializer.Serialize(nonPublic.Errors));
            ReleaseAdapters.GithubRelease.ValidatePreparation(nonPublic);
            ReleaseEngine.VerifyOriginals(nonPublic.Prepared, nonPublicScratch);
            Assert.AreEqual("false", nonPublic.Native["public-release"]);
            Assert.AreEqual(nonPublicRevision, nonPublic.Native["commit"]);
            Assert.Contains("Windows 11 x64 portable Native AOT package",
                nonPublic.Prepared.ReleaseNotes!);
            string packageVersion = nonPublic.Native["version"];
            Assert.StartsWith("1.0.0-g", packageVersion);
            Assert.AreNotEqual("1.0.0-g" + nonPublicRevision[..10], packageVersion);
            var versionCheck = Assert.ContainsSingle(nonPublic.Commands.Where(command =>
                command.Check == "portable-consumer" &&
                command.Command.Arguments is ["--version"]));
            Assert.AreEqual($"entra-auth-unofficial {packageVersion}+{nonPublicRevision[..10]}",
                versionCheck.Result.Stdout.TrimEnd('\r', '\n'));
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
    public Task NativeBridgePreparationQualifiesAndRetainsTheOriginalBundle() =>
        VerifyBridgePartAsync("win-x64", "bridge-release-native");

    [TestMethod]
    [TestCategory("BridgeWslNativePreparation")]
    [Timeout(4200000, CooperativeCancellation = true)]
    public Task NativeBridgeWslPreparationQualifiesAndRetainsTheOriginalBundle() =>
        VerifyBridgePartAsync("linux-x64", "bridge-wsl-release-native");

    private async Task VerifyBridgePartAsync(string rid, string recipe)
    {
        CancellationToken token = context.CancellationToken;
        GithubReleaseUnit unit = ReleaseUnitCatalog.GithubRelease("dev-credential-bridge");
        string source = AppContext.BaseDirectory;
        while (!File.Exists(Path.Combine(source, "global.json")) ||
            !Directory.Exists(Path.Combine(source, unit.ProductDirectory)))
            source = Path.GetDirectoryName(source) ??
                throw new InvalidDataException("Missing source root.");
        DirectoryInfo root = Directory.CreateTempSubdirectory("dcb-");
        string evidence = EvidenceDirectory(recipe);
        try
        {
            string checkout = Path.Combine(root.FullName, "c");
            string revision = (await Git(source, "rev-parse", "HEAD")).Trim();
            await Git(source, "clone", "-c", "core.longpaths=true", "--shared", "--no-checkout",
                "--", source, checkout);
            await Git(checkout, "checkout", "--detach", revision);
            if (rid == "linux-x64")
            {
                GitMaterialization materialized = await GitMaterialization.BindAsync(checkout,
                    revision, token);
                string graph = root.CreateSubdirectory("graph").FullName;
                var graphFiles = new DotNetReadFiles(DotNetTaskHost.AssemblyPath,
                    Path.Combine(graph, "read.proj"), Path.Combine(graph, "request.json"),
                    Path.Combine(graph, "response.json"), 300);
                string entry = unit.ProductDirectory + "/" + unit.EntryPoint;
                DotNetEndpointFacts evaluated = await new DotNetRepositoryReader(materialized,
                    graphFiles, entryProject: entry,
                    release: GithubReleasePreparationScope.Variant(unit, rid))
                    .ReadEndpointAsync(token);
                Assert.IsTrue(evaluated.Nodes.Any(node => node.Project == entry &&
                    node.Native.Dimension.RuntimeIdentifier == rid));
            }
            var subject = new ReleaseSubject(revision, "refs/heads/development", unit.Id,
                unit.Declaration, "buddy", GithubReleaseUnit.BuddyDestination, true);
            PortableReleasePlan plan = await PortableArchivePreparation.PlanAsync(
                PortableReleaseSubject.From(subject, "1", "1"), unit, checkout,
                root.CreateSubdirectory("plan").FullName, token);
            string originals = root.CreateSubdirectory("originals").FullName;
            PortableReleasePart part = await PortableArchivePreparation.PrepareAsync(plan,
                unit, rid, checkout, root.CreateSubdirectory("build").FullName, originals,
                token, failure => context.WriteLine(
                    $"{failure.Check} ({failure.Result.ExitCode}): {failure.Result.Stderr}"));
            await File.WriteAllTextAsync(Path.Combine(evidence, "part.json"),
                JsonSerializer.Serialize(part, TransferJson.Default.PortableReleasePart), token);
            var delivery = new PortableReleaseDelivery(rid, "1", originals, part);
            string joined = root.CreateSubdirectory("joined").FullName;
            await Assert.ThrowsExactlyAsync<InvalidDataException>(() =>
                PortableArchivePreparation.JoinAsync(subject, plan, unit, [delivery], joined,
                    token));
            var expected = new Dictionary<string, ReleaseFile>(StringComparer.Ordinal)
            {
                [rid] = unit.PortableOutput(rid, plan.Version),
            };
            ReleaseFile original = Assert.ContainsSingle(await PortableReleaseJoin.JoinAsync(
                plan.Subject, expected, [delivery], joined, token));
            string extension = rid == "win-x64" ? "zip" : "tar.gz";
            Assert.AreEqual($"dev-credential-bridge-{plan.Version}-{rid}.{extension}",
                original.Name);
            Assert.AreEqual(revision, part.Subject.Revision);
            string retained = Path.Combine(evidence, original.Name);
            string path = Path.Combine(joined, original.Path);
            File.Copy(path, retained);
            await OwnedFile.VerifyAsync(retained, original.Size, original.Sha256,
                "Retained original changed.", token);

            string extracted = Path.Combine(root.FullName, "clean install");
            if (OperatingSystem.IsLinux())
            {
                Directory.CreateDirectory(extracted);
                using FileStream tar = File.OpenRead(retained);
                using var gzip = new GZipStream(tar, CompressionMode.Decompress);
                TarFile.ExtractToDirectory(gzip, extracted, overwriteFiles: false);
                WslPortableBundle.RequireInstalledLayout(extracted);
                string plugin = Path.Combine(extracted,
                    "libexec/nuget/nuget-plugin-dev-credential-bridge");
                Assert.IsTrue(File.Exists(plugin));
                File.SetUnixFileMode(plugin,
                    UnixFileMode.UserRead);
                Assert.ThrowsExactly<InvalidDataException>(() =>
                    WslPortableBundle.RequireInstalledLayout(extracted));
                return;
            }

            ZipFile.ExtractToDirectory(retained, extracted);
            PortableBundle.RequireLayout(extracted);
            Assert.IsFalse(File.Exists(Path.Combine(extracted, "bin", "keyring.exe")));
            foreach (string required in new[]
            {
                "bin/dev-credential-bridge.exe", "bin/git-credential-devcred-bridge.exe",
                "libexec/nuget/nuget-plugin-dev-credential-bridge.exe",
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
            await Assert.ThrowsExactlyAsync<InvalidDataException>(() => OwnedFile.VerifyAsync(
                path, original.Size, original.Sha256, "Joined original changed.", token));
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
