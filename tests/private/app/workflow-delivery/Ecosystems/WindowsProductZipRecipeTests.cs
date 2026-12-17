using System.IO.Compression;
using WorkflowDelivery.Core;
using WorkflowDelivery.Platform;
using WorkflowDelivery.Tests;

namespace WorkflowDelivery.Ecosystems.Tests;

[TestClass]
public sealed class WindowsProductZipRecipeTests
{
    private const string Version = "0.1.0-alpha.42";
    private const string Revision = "a0123456789abcdef0123456789abcdef01234567";
    private const string Command = "entra-auth-unofficial";
    private const string Script = "packaging/windows/package.ps1";
    private const string Executable = Command + ".exe";
    private const string Profile = "profiles/visual-studio-legacy-wam.json";
    private static readonly string[] Payload =
    [
        Executable, "msalruntime.dll", Profile, "README.md", "THIRD-PARTY-NOTICES.txt",
        "COPYING", "COPYING.LESSER", "LGPL-3.0-linking-exception.txt",
    ];
    private static readonly string[] SymbolNotices =
    [
        "COPYING", "COPYING.LESSER", "LGPL-3.0-linking-exception.txt",
        "THIRD-PARTY-NOTICES.txt",
    ];
    private static readonly UnitOutput[] Outputs =
    [
        new("win-x64", "release", "portable-zip"),
        new("symbols", "release", "symbols-zip"),
        new("package-checksum", "release", "package-sha256"),
        new("symbols-checksum", "release", "symbols-sha256"),
    ];
    private static readonly string[] RequiredChecks =
        ["build", "contents", "portable-consumer", "original-bytes"];

    [TestMethod]
    public void PackagingUsesOneReleaseConfigurationForRestoreVersionAndPublish()
    {
        GithubReleaseUnit unit = ReleaseUnitCatalog.GithubRelease(Command);
        string script = File.ReadAllText(Path.Combine(RepositoryToolSelection.SourceRoot,
            unit.ProductDirectory, Script));
        Assert.Contains("$configuration = 'Release'", script);
        Assert.Contains(
            "$configurationProperty = \"-property:Configuration=$configuration\"", script);
        Assert.Contains("$buildProperties = @($configurationProperty,", script);
        Assert.Contains("'restore', $Project, '--locked-mode', '--configfile', " +
            "(Join-Path $Repository 'nuget.config')", script);
        Assert.Contains("dotnet @restore @buildProperties", script);
        Assert.Contains("dotnet msbuild $Project @buildProperties -nologo -target:GetBuildVersion",
            script);
        Assert.Contains("$publishProperties = $buildProperties + @(", script);
        Assert.Contains("dotnet msbuild $Project @publishProperties -nologo -nodeReuse:false " +
            "-target:Publish", script);
    }

    [TestMethod]
    [DataRow(false)]
    [DataRow(true)]
    public async Task QualifiesAllFourOriginalsThroughCleanVersionAndHelp(bool nonPublic)
    {
        using var fixture = new Fixture("complete", nonPublic);
        QualifiedUnitOriginals? result = await fixture.QualifyAsync();
        Assert.IsNotNull(result);
        Assert.AreEqual(fixture.Subject, result.Subject);
        CollectionAssert.AreEqual(RequiredChecks, fixture.Checks);
        Assert.AreEqual(2, fixture.ConsumerCalls);
        CollectionAssert.AreEquivalent(Outputs, result.Files.Select(file => file.Output).ToArray());
        Assert.HasCount(4, result.Files);
        foreach (UnitOriginal original in result.Files)
        {
            Assert.AreEqual(fixture.PathFor(original.Output.Kind), original.Path);
            Assert.AreEqual(Path.GetFileName(original.Path), original.Name);
            Assert.AreEqual(Version, original.Version);
            Assert.AreEqual(fixture.Originals[original.Path], (original.Size, original.Sha256));
            Assert.AreEqual(fixture.Originals[original.Path], OwnedFile.Measure(original.Path));
        }
        string prefix = Command + "-" + Version + "-win-x64";
        string[] names =
        [
            prefix + ".zip", prefix + "-symbols.zip", prefix + ".zip.sha256",
            prefix + "-symbols.zip.sha256",
        ];
        CollectionAssert.AreEquivalent(names, result.Files.Select(file => file.Name).ToArray());
    }

    [TestMethod]
    [DataRow("missing-archive")]
    [DataRow("missing-payload")]
    [DataRow("additional-member")]
    [DataRow("duplicate-member")]
    [DataRow("case-alias")]
    [DataRow("traversal")]
    [DataRow("symlink")]
    [DataRow("bad-executable")]
    [DataRow("missing-symbols-zip")]
    [DataRow("missing-native-symbols")]
    [DataRow("extra-symbol-member")]
    [DataRow("missing-symbol-notice")]
    [DataRow("wrong-symbol-notice")]
    [DataRow("wrong-package-digest")]
    [DataRow("wrong-symbol-name")]
    [DataRow("wrong-checksum-newline")]
    [DataRow("extra-original")]
    public async Task RejectsUnexpectedOrUnsafeArchiveWithoutExecutingIt(string observation)
    {
        using var fixture = new Fixture(observation);
        await Assert.ThrowsExactlyAsync<InvalidDataException>(fixture.QualifyAsync);
        Assert.AreEqual("contents", fixture.Checks[^1]);
        Assert.AreEqual(0, fixture.ConsumerCalls);
    }

    [TestMethod]
    [DataRow("version-mismatch", "portable-consumer", 1)]
    [DataRow("help-mismatch", "portable-consumer", 2)]
    [DataRow("help-failed", "portable-consumer", 2)]
    [DataRow("changed-original", "original-bytes", 2)]
    [DataRow("changed-checksum", "original-bytes", 2)]
    public async Task RejectsConsumerDisagreementAndChangedOriginal(
        string observation, string failedCheck, int commands)
    {
        using var fixture = new Fixture(observation);
        await Assert.ThrowsExactlyAsync<InvalidDataException>(fixture.QualifyAsync);
        Assert.AreEqual(failedCheck, fixture.Checks[^1]);
        Assert.AreEqual(commands, fixture.ConsumerCalls);
    }

    private sealed class Fixture(string observation, bool nonPublic = false) : IDisposable
    {
        private readonly string root = Directory.CreateTempSubdirectory("product-zip-").FullName;
        private readonly WindowsProductZipRecipe recipe =
            new(Command, Executable, Script, Payload, SymbolNotices);
        internal UnitBuildSubject Subject { get; } = new(Revision, Command, "release-unit.yml",
            "windows", Script, Outputs);
        internal List<string> Checks { get; } = [];
        internal int ConsumerCalls { get; private set; }
        private string OutputDirectory => Path.Combine(root, "scratch", "originals");
        internal string Archive => PathFor("portable-zip");
        internal Dictionary<string, (long Size, string Sha256)> Originals { get; } =
            new(StringComparer.Ordinal);

        internal string PathFor(string kind) =>
            Path.Combine(OutputDirectory, recipe.Asset(kind, Version));

        internal Task<QualifiedUnitOriginals?> QualifyAsync() =>
            recipe.QualifyAsync(Subject, root, Path.Combine(root, "scratch"), Version,
                nonPublic,
                async (name, execute) =>
                {
                    Checks.Add(name);
                    await execute();
                }, RunAsync);

        private Task<NativeCommandResult> RunAsync(NativeCommand command)
        {
            if (command.Executable == "pwsh")
            {
                Assert.AreEqual(root, command.Directory);
                CollectionAssert.Contains(command.Arguments, Path.GetFullPath(Script, root));
                Assert.AreEqual(nonPublic, command.Arguments.Contains("-AllowNonPublicRelease"));
                Assert.AreEqual(Path.GetDirectoryName(Archive), command.Arguments[
                    Array.IndexOf(command.Arguments, "-OutputDirectory") + 1]);
                Directory.CreateDirectory(Path.GetDirectoryName(Archive)!);
                if (observation != "missing-archive")
                {
                    WriteArchive();
                    WriteCompanions();
                }
                return Finished();
            }

            ConsumerCalls++;
            Assert.AreEqual(Path.Combine(root, "scratch", "consumers", "portable"),
                command.Directory);
            Assert.AreEqual(Path.Combine(command.Directory, Executable), command.Executable);
            Assert.AreEqual(Environment.SystemDirectory, command.Environment!["PATH"]);
            Assert.IsTrue(File.Exists(Path.Combine(command.Directory, Profile)));
            string option = Assert.ContainsSingle(command.Arguments);
            string full = Version + "+" + Revision[..10];
            if (option == "--version")
                return Finished(observation == "version-mismatch" ? Command + " 0.0.0" :
                    Command + " " + full + "\n");
            Assert.AreEqual("--help", option);
            if (observation == "changed-original") File.AppendAllText(Archive, "modified");
            if (observation == "changed-checksum")
                File.AppendAllText(PathFor("symbols-sha256"), "modified");
            if (observation == "help-failed") return Finished(exit: 1);
            return Finished(observation == "help-mismatch" ? "wrong program" :
                $"Version {full}\nUsage: {Command} --version\n");
        }

        private void WriteArchive()
        {
            using (ZipArchive zip = ZipFile.Open(Archive, ZipArchiveMode.Create))
            {
                foreach (string name in Payload)
                {
                    if (observation == "missing-payload" && name == Profile) continue;
                    Write(zip, name);
                }
                string? extra = observation switch
                {
                    "additional-member" => "sidecar.pdb",
                    "duplicate-member" => Executable,
                    "case-alias" => Executable.ToUpperInvariant(),
                    "traversal" => "../escape.txt",
                    _ => null,
                };
                if (extra is not null) Write(zip, extra);
            }
            Originals.Add(Archive, OwnedFile.Measure(Archive));
        }

        private void WriteCompanions()
        {
            if (observation == "missing-symbols-zip") return;
            string symbols = PathFor("symbols-zip");
            using (ZipArchive zip = ZipFile.Open(symbols, ZipArchiveMode.Create))
            {
                if (observation != "missing-native-symbols") Write(zip, Command + ".pdb");
                foreach (string name in SymbolNotices)
                {
                    if (observation == "missing-symbol-notice" && name == "COPYING") continue;
                    if (observation != "wrong-symbol-notice" || name != "COPYING")
                        Write(zip, name);
                    else
                    {
                        using Stream output = zip.CreateEntry(name).Open();
                        output.Write("different notice"u8);
                    }
                }
                if (nonPublic) Write(zip, "Other.pdb");
                if (observation == "extra-symbol-member") Write(zip, "extra.txt");
            }
            Originals.Add(symbols, OwnedFile.Measure(symbols));
            WriteChecksum("package-sha256", Archive);
            WriteChecksum("symbols-sha256", symbols);
            if (observation == "extra-original")
                File.WriteAllText(Path.Combine(OutputDirectory, "extra.txt"), "extra");
        }

        private void WriteChecksum(string kind, string archive)
        {
            string digest = observation == "wrong-package-digest" && kind == "package-sha256"
                ? new string('0', 64) : Originals[archive].Sha256;
            string name = observation == "wrong-symbol-name" && kind == "symbols-sha256"
                ? Path.GetFileName(Archive) : Path.GetFileName(archive);
            string newline = observation == "wrong-checksum-newline" ? "\r\n" : "\n";
            string path = PathFor(kind);
            File.WriteAllText(path, $"{digest}  {name}{newline}");
            Originals.Add(path, OwnedFile.Measure(path));
        }

        private void Write(ZipArchive zip, string name)
        {
            ZipArchiveEntry entry = zip.CreateEntry(name);
            if (observation == "symlink" && name == Profile)
                entry.ExternalAttributes = unchecked((int)0xA1FF0000);
            using Stream output = entry.Open();
            output.Write(name == Executable && observation != "bad-executable" ?
                "MZ Windows fixture"u8 : "companion fixture"u8);
        }

        private static Task<NativeCommandResult> Finished(string stdout = "", int exit = 0) =>
            Task.FromResult(new NativeCommandResult(NativeTermination.Exited, exit, stdout, "",
                0, null));

        public void Dispose() => Directory.Delete(root, recursive: true);
    }
}
