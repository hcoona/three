using System.IO.Compression;
using System.Text.Json;
using System.Xml.Linq;
using WorkflowDelivery.CI.Callers;
using WorkflowDelivery.Ecosystems;
using WorkflowDelivery.Platform;
using WorkflowDelivery.Destinations;
using WorkflowDelivery.Release;

namespace WorkflowDelivery.Tests.Release;

// The shared library recipe against each registered product at the committed revision:
// the outer multi-target pack, its per-framework contents and a clean gallery consumer.
[TestClass]
public sealed class NuGetLibraryPreparationNativeTests(TestContext context)
{
    // Each row carries its unit category, so CI can select only the changed units' rows.
    public static IEnumerable<TestDataRow<string>> Libraries => ReleaseUnitCatalog.NuGetUnits
        .Where(unit => unit.Library).Select(unit => new TestDataRow<string>(unit.Id)
        {
            TestCategories = [DotNetCiCaller.NuGetUnitCategory + unit.Id],
        });

    [TestMethod]
    [TestCategory(DotNetCiCaller.NuGetPreparationCategory)]
    [Timeout(900000, CooperativeCancellation = true)]
    [DynamicData(nameof(Libraries))]
    public async Task NativeLibraryPreparationPacksEveryFrameworkForACleanConsumer(string id)
    {
        CancellationToken token = context.CancellationToken;
        NuGetReleaseUnit unit = ReleaseUnitCatalog.NuGet(id);
        string source = RepositoryToolSelection.SourceRoot;
        string root = Directory.CreateTempSubdirectory("nuget-library-").FullName;
        try
        {
            string checkout = Path.Combine(root, "checkout");
            string scratch = Directory.CreateDirectory(Path.Combine(root, "scratch")).FullName;
            string revision = (await RunAsync(new("git", source, ["rev-parse", "HEAD"], 30)))
                .Stdout.Trim();
            await RunAsync(new("git", source,
                ["clone", "-c", "core.longpaths=true", "--shared", "--no-checkout", "--",
                    source, checkout], 120));
            await RunAsync(new("git", checkout, ["checkout", "--detach", revision], 120,
                new Dictionary<string, string?> { ["GIT_LFS_SKIP_SMUDGE"] = "1" }));
            var subject = new ReleaseSubject(revision, "refs/heads/main", id, unit.Declaration,
                "official", "nugetorg", false);

            ReleasePreparationResult result = await NuGetPreparation.PrepareAsync(new(subject,
                checkout, scratch), token);

            Assert.IsEmpty(result.Errors, JsonSerializer.Serialize(new
            {
                result.Errors,
                Failed = result.Commands.Where(command => !command.Result.Succeeded).Select(
                    command => new
                    {
                        command.Check,
                        command.Command.Arguments,
                        command.Result.Stdout,
                        command.Result.Stderr
                    }),
            }));
            ReleaseAdapters.NuGet.ValidatePreparation(result);
            ReleaseFile file = Assert.ContainsSingle(result.Prepared.Files);
            Assert.AreEqual(unit.PackageId, file.Name);
            Assert.IsNotNull(result.Prepared.Anchor);
            ReleaseFile asset = Assert.ContainsSingle(result.Prepared.Anchor.Assets);
            Assert.AreEqual(file with { Name = Path.GetFileName(file.Path) }, asset);
            string changelog = ReleaseUnitCatalog.ParentDirectory(unit.Declaration) +
                "/CHANGELOG.md";
            Assert.Contains($"https://github.com/hcoona/three/blob/{revision}/{changelog}",
                result.Prepared.Anchor.ReleaseNotes);
            Assert.EndsWith($"https://www.nuget.org/packages/{unit.PackageId}/{file.Version}",
                result.Prepared.Anchor.ReleaseNotes);
            Assert.IsFalse(file.Version.Contains(".g", StringComparison.Ordinal), file.Version);
            string archive = Path.Combine(scratch, file.Path);
            Assert.AreEqual(file.Sha256, DotNetPackageArchive.Digest(archive));
            using ZipArchive zip = ZipFile.OpenRead(archive);
            string[] entries = zip.Entries.Select(entry => entry.FullName).ToArray();
            string project = Path.Combine(checkout, Path.GetDirectoryName(unit.Declaration)!,
                unit.EntryPoint);
            string frameworks = XDocument.Load(project).Descendants("TargetFrameworks")
                .Single().Value;
            foreach (string framework in frameworks.Split(';'))
                Assert.Contains("lib/" + framework + "/" + unit.AssemblyName + ".dll", entries);
            CollectionAssert.AreEquivalent(unit.Analyzers, entries.Where(entry =>
                entry.StartsWith("analyzers/", StringComparison.OrdinalIgnoreCase)).ToArray());
            AssertPackageMetadata(zip, entries, checkout, unit, file.Version);
            Assert.AreEqual(unit.AssemblyName, result.Commands[^1].Result.Stdout.Trim());
            Assert.IsTrue(result.Commands.All(command => command.Command.Environment is not null
                && !command.Command.Environment.ContainsKey("GITHUB_TOKEN")));
        }
        finally
        {
            Directory.Delete(root, true);
        }

        async Task<NativeCommandResult> RunAsync(NativeCommand command)
        {
            NativeCommandResult result = await NativeProcess.ExecuteAsync(command, token);
            Assert.IsTrue(result.Succeeded, result.Stderr);
            return result;
        }
    }

    private static void AssertPackageMetadata(ZipArchive zip, string[] entries, string checkout,
        NuGetReleaseUnit unit, string version)
    {
        string product = unit.Declaration[..unit.Declaration.LastIndexOf('/')];
        foreach (string required in new[]
        {
            "CHANGELOG.md", "COPYING", "COPYING.LESSER", "LICENSES/LGPL-3.0-linking-exception.txt"
        })
        {
            Assert.Contains(required, entries);
            using Stream archived = zip.GetEntry(required)!.Open();
            using var content = new MemoryStream();
            archived.CopyTo(content);
            string input = required == "CHANGELOG.md" ? product + "/" + required : required;
            CollectionAssert.AreEqual(File.ReadAllBytes(Path.Combine(checkout, input)),
                content.ToArray(), required);
        }

        if (unit.Id == "hjg-pngcs")
        {
            Assert.Contains("LICENSE.APACHE.txt", entries);
            Assert.Contains("NOTICE", entries);
            Assert.DoesNotContain("CompatibilitySuppressions.xml", entries);
        }
        else if (unit.Id == "nanopass")
        {
            Assert.Contains("THIRD-PARTY-NOTICES.txt", entries);
        }

        using Stream nuspec = zip.Entries.Single(entry =>
            entry.FullName.EndsWith(".nuspec", StringComparison.Ordinal)).Open();
        XElement package = XDocument.Load(nuspec).Root!;
        XNamespace ns = package.Name.Namespace;
        XElement metadata = package.Element(ns + "metadata")!;
        XElement? license = metadata.Element(ns + "license");
        Assert.IsNotNull(license, unit.PackageId);
        Assert.AreEqual("expression", (string?)license.Attribute("type"), unit.PackageId);
        Assert.AreEqual("LGPL-3.0-or-later WITH LGPL-3.0-linking-exception",
            license.Value, unit.PackageId);
        Assert.AreEqual("https://github.com/hcoona/three/tree/main/" + product,
            metadata.Element(ns + "projectUrl")?.Value);
        string notes = metadata.Element(ns + "releaseNotes")!.Value;
        string[] headings = File.ReadAllLines(Path.Combine(checkout, product, "CHANGELOG.md"))
            .Where(line => line.StartsWith("## [", StringComparison.Ordinal)).ToArray();
        string primary = headings.FirstOrDefault(line =>
                line.StartsWith("## [" + version + "]", StringComparison.Ordinal))
            ?? headings.FirstOrDefault(line =>
                line.StartsWith("## [Unreleased]", StringComparison.Ordinal))
            ?? headings[0];
        string[] actual = notes.Split('\n').Where(line =>
            line.StartsWith("## [", StringComparison.Ordinal)).ToArray();
        CollectionAssert.AreEqual(headings.Skip(Array.IndexOf(headings, primary)).Take(2).ToArray(),
            actual);
        string history = "https://github.com/hcoona/three/blob/main/" + product + "/CHANGELOG.md";
        Assert.IsTrue(notes.EndsWith("Full changelog: " + history, StringComparison.Ordinal));
    }
}
