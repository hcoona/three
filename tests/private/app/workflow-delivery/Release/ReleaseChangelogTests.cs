using System.Text.Json;
using Microsoft.VisualStudio.TestTools.UnitTesting;
using WorkflowDelivery.Release;

namespace WorkflowDelivery.Tests.Release;

[TestClass]
public sealed class ReleaseChangelogTests
{
    private const string Commit = "0123456789abcdef0123456789abcdef01234567";

    [TestMethod]
    public void StableVersionExtractsTargetAndPreviousSectionWhileIgnoringCodeFences()
    {
        const string markdown = """
            # Changelog

            ## [Unreleased]

            - Upcoming work.

            ## [2.1.0] - 2026-04-20

            ### Added

            - Stable release notes.

            ```markdown
            ## [Fake] - ignored inside code fence
            ```

            ## [1.0.0] - 2026-01-01

            - Initial release.

            ## [0.9.0] - 2025-12-01

            - Older history excluded beyond two sections.
            """;

        string pkgUrl = $"https://github.com/hcoona/three/blob/{Commit}/pkg/CHANGELOG.md";
        string expectedTwoSections = $"""
            ## [2.1.0] - 2026-04-20

            ### Added

            - Stable release notes.

            ```markdown
            ## [Fake] - ignored inside code fence
            ```

            ## [1.0.0] - 2026-01-01

            - Initial release.

            Full changelog: {pkgUrl}
            """.Replace("\r\n", "\n", StringComparison.Ordinal);

        Assert.AreEqual(expectedTwoSections, ReleaseChangelog.Extract(markdown, "2.1.0", Commit,
            "pkg/CHANGELOG.md"));

        string expectedSingleTail = $"""
            ## [0.9.0] - 2025-12-01

            - Older history excluded beyond two sections.

            Full changelog: {pkgUrl}
            """.Replace("\r\n", "\n", StringComparison.Ordinal);

        Assert.AreEqual(expectedSingleTail, ReleaseChangelog.Extract(markdown, "0.9.0", Commit,
            "pkg/CHANGELOG.md"));
    }

    [TestMethod]
    [DataRow("2.1.0-beta.1")]
    [DataRow("2.1.0a1")]
    [DataRow("1.0.0+g1234567")]
    public void PrereleaseVersionFallsBackToUnreleasedAndIncludesPreviousRelease(string version)
    {
        const string markdown = """
            # Changelog

            ## [Unreleased]

            ### Changed

            - Preview change.

            ## [2.0.0] - 2026-03-01

            - Older release.
            """;

        string rootUrl = $"https://github.com/hcoona/three/blob/{Commit}/CHANGELOG.md";
        string expected = $"""
            ## [Unreleased]

            ### Changed

            - Preview change.

            ## [2.0.0] - 2026-03-01

            - Older release.

            Full changelog: {rootUrl}
            """.Replace("\r\n", "\n", StringComparison.Ordinal);

        Assert.AreEqual(expected, ReleaseChangelog.Extract(markdown, version, Commit,
            "CHANGELOG.md"));
    }

    [TestMethod]
    [DataRow("2.1.0-g0123456")]
    [DataRow("2.1.0-g0123456789")]
    public void CommitStampedDryRunUsesItsStableReleaseSection(string version)
    {
        const string markdown = """
            ## [Unreleased]

            - Later work.

            ## [2.1.0]

            - Release candidate.

            ## [2.0.0]

            - Previous release.
            """;
        string expected =
            "## [2.1.0]\n\n- Release candidate.\n\n## [2.0.0]\n\n- Previous release.\n\n" +
            $"Full changelog: https://github.com/hcoona/three/blob/{Commit}/CHANGELOG.md";

        Assert.AreEqual(expected, ReleaseChangelog.Extract(markdown, version, Commit,
            "CHANGELOG.md", matchStableForCommitStampedVersion: true));
    }

    [TestMethod]
    public void PathFilteredNbgvDryRunUsesStableNotesAndSelectedRevisionProvenance()
    {
        const string revision = "421787c742615b835b0faaf14d1ae17d9a9e72dd";
        const string markdown = "## [1.1.1]\n\n- Prepared for APT.";
        string expected = "## [1.1.1]\n\n- Prepared for APT.\n\n" +
            $"Full changelog: https://github.com/hcoona/three/blob/{revision}/CHANGELOG.md";

        using JsonDocument native = NbgvProjection("1.1.1-g5e0a923", revision, "+5e0a923",
            prerelease: "", publicRelease: false);
        Assert.AreEqual(expected, ReleaseChangelog.ExtractNbgv(markdown, "1.1.1-g5e0a923",
            revision, "CHANGELOG.md", dryRun: true, native.RootElement));
    }

    [TestMethod]
    public void NbgvDryRunUsesStableNotesWhenStampMatchesSelectedRevision()
    {
        const string markdown = "## [1.1.1]\n\n- Prepared for APT.";
        string expected = "## [1.1.1]\n\n- Prepared for APT.\n\n" +
            $"Full changelog: https://github.com/hcoona/three/blob/{Commit}/CHANGELOG.md";
        using JsonDocument native = NbgvProjection("1.1.1-g0123456", Commit, "+0123456",
            prerelease: "", publicRelease: false);

        Assert.AreEqual(expected, ReleaseChangelog.ExtractNbgv(markdown, "1.1.1-g0123456",
            Commit, "CHANGELOG.md", dryRun: true, native.RootElement));
    }

    [TestMethod]
    public void NbgvOfficialStableReleaseUsesItsExactSection()
    {
        const string markdown = "## [1.1.1]\n\n- Prepared for APT.";
        string expected = "## [1.1.1]\n\n- Prepared for APT.\n\n" +
            $"Full changelog: https://github.com/hcoona/three/blob/{Commit}/CHANGELOG.md";
        using JsonDocument native = NbgvProjection("1.1.1", Commit, "+0123456",
            prerelease: "", publicRelease: true);

        Assert.AreEqual(expected, ReleaseChangelog.ExtractNbgv(markdown, "1.1.1", Commit,
            "CHANGELOG.md", dryRun: false, native.RootElement));
    }

    [TestMethod]
    [DataRow("different-version", "1.1.2-g5e0a923", null, "+5e0a923", "", false, true)]
    [DataRow("different-revision", "1.1.1-g5e0a923", "0000000000000000000000000000000000000000",
        "+5e0a923", "", false, true)]
    [DataRow("different-fragment", "1.1.1-g5e0a923", null, "+abc1234", "", false, true)]
    [DataRow("missing-fragment", "1.1.1-g5e0a923", null, null, "", false, true)]
    [DataRow("real-prerelease", "1.1.1-g5e0a923", null, "+5e0a923", "-g5e0a923", false, true)]
    [DataRow("missing-prerelease", "1.1.1-g5e0a923", null, "+5e0a923", null, false, true)]
    [DataRow("public-release", "1.1.1-g5e0a923", null, "+5e0a923", "", true, true)]
    [DataRow("live-request", "1.1.1-g5e0a923", null, "+5e0a923", "", false, false)]
    public void NbgvStableFallbackRequiresQualifiedDryRunProjection(string caseName,
        string projectedVersion, string? projectedRevision, string? fragment, string? prerelease,
        bool publicRelease, bool dryRun)
    {
        const string revision = "421787c742615b835b0faaf14d1ae17d9a9e72dd";
        const string markdown = "## [1.1.1]\n\n- Prepared for APT.";
        using JsonDocument native = NbgvProjection(projectedVersion, projectedRevision ?? revision,
            fragment, prerelease, publicRelease);

        InvalidDataException error = Assert.ThrowsExactly<InvalidDataException>(() =>
            ReleaseChangelog.ExtractNbgv(markdown, "1.1.1-g5e0a923", revision, "CHANGELOG.md",
                dryRun, native.RootElement), caseName);
        StringAssert.Contains(error.Message, "Missing required CHANGELOG.md section");
    }

    [TestMethod]
    public void NbgvStableFallbackRequiresTheMatchingStableVersion()
    {
        const string revision = "421787c742615b835b0faaf14d1ae17d9a9e72dd";
        const string markdown = "## [1.1.1]\n\n- Prepared for APT.";
        using JsonDocument native = NbgvProjection("1.1.2-g5e0a923", revision, "+5e0a923",
            prerelease: "", publicRelease: false);

        Assert.ThrowsExactly<InvalidDataException>(() => ReleaseChangelog.ExtractNbgv(markdown,
            "1.1.2-g5e0a923", revision, "CHANGELOG.md", dryRun: true, native.RootElement));
    }

    [TestMethod]
    [DataRow("{}")]
    [DataRow("[]")]
    public void NbgvStableFallbackRejectsAbsentOrNonObjectProjection(string projection)
    {
        const string markdown = "## [1.1.1]\n\n- Prepared for APT.";
        using JsonDocument native = JsonDocument.Parse(projection);

        Assert.ThrowsExactly<InvalidDataException>(() => ReleaseChangelog.ExtractNbgv(markdown,
            "1.1.1-g0123456", Commit, "CHANGELOG.md", dryRun: true, native.RootElement));
    }

    [TestMethod]
    [DataRow("1.1.1-g012345", "+012345")]
    [DataRow("1.1.1-g012345A", "+012345A")]
    [DataRow("1.1.1-g0123456.beta", "+0123456")]
    public void NbgvStableFallbackRejectsInvalidCommitStamps(string version, string fragment)
    {
        const string markdown = "## [1.1.1]\n\n- Prepared for APT.";
        using JsonDocument native = NbgvProjection(version, Commit, fragment,
            prerelease: "", publicRelease: false);

        Assert.ThrowsExactly<InvalidDataException>(() => ReleaseChangelog.ExtractNbgv(markdown,
            version, Commit, "CHANGELOG.md", dryRun: true, native.RootElement));
    }

    [TestMethod]
    public void NbgvStableFallbackRejectsNonBooleanPublicRelease()
    {
        const string markdown = "## [1.1.1]\n\n- Prepared for APT.";
        string json = $$"""
            {
              "SemVer2": "1.1.1-g0123456",
              "GitCommitId": "{{Commit}}",
              "BuildMetadataFragment": "+0123456",
              "PrereleaseVersion": "",
              "PublicRelease": "false"
            }
            """;
        using JsonDocument native = JsonDocument.Parse(json);

        Assert.ThrowsExactly<InvalidDataException>(() => ReleaseChangelog.ExtractNbgv(markdown,
            "1.1.1-g0123456", Commit, "CHANGELOG.md", dryRun: true, native.RootElement));
    }

    [TestMethod]
    public void NbgvRealPrereleaseRetainsUnreleasedNotesWithoutStableFallback()
    {
        const string markdown = "## [Unreleased]\n\n- Preview work.\n\n" +
            "## [1.1.1]\n\n- Stable work.";
        string expected = "## [Unreleased]\n\n- Preview work.\n\n" +
            "## [1.1.1]\n\n- Stable work.\n\n" +
            $"Full changelog: https://github.com/hcoona/three/blob/{Commit}/CHANGELOG.md";
        using JsonDocument native = NbgvProjection("1.1.1-g0123456", Commit, "+0123456",
            prerelease: "-g0123456", publicRelease: false);

        Assert.AreEqual(expected, ReleaseChangelog.ExtractNbgv(markdown, "1.1.1-g0123456",
            Commit, "CHANGELOG.md", dryRun: true, native.RootElement));
    }

    private static JsonDocument NbgvProjection(string version, string revision, string? fragment,
        string? prerelease, bool publicRelease) => JsonDocument.Parse(JsonSerializer.Serialize(new
        {
            SemVer2 = version,
            GitCommitId = revision,
            BuildMetadataFragment = fragment,
            PrereleaseVersion = prerelease,
            PublicRelease = publicRelease,
        }));

    [TestMethod]
    [DataRow("2.1.0-g0123456", false)]
    [DataRow("2.1.0-g89abcde", true)]
    [DataRow("2.1.0-beta.1", true)]
    [DataRow("2.2.0-g0123456", true)]
    public void StableSectionRequiresAnOptedInMatchForTheExactRevisionAndVersion(
        string version, bool matchStable)
    {
        const string markdown = "## [2.1.0]\n\n- Release candidate.";

        Assert.ThrowsExactly<InvalidDataException>(() =>
            ReleaseChangelog.Extract(markdown, version, Commit, "CHANGELOG.md",
                matchStableForCommitStampedVersion: matchStable));
    }

    [TestMethod]
    [DataRow("# Changelog\n\n## [1.0.0]\n\n- Old.\n", "2.1.0")]
    [DataRow("# Changelog\n\n## [2.1.0]\n\n   \n## [1.0.0]\n\n- Old.\n", "2.1.0")]
    [DataRow("# Changelog\n\n## [2.1.0]\n\n<!-- empty -->\n### Added\n", "2.1.0")]
    [DataRow("# Changelog\n\n## [2.1.0]\n\n- A.\n\n## [2.1.0]\n\n- B.\n", "2.1.0")]
    [DataRow("# Changelog\n\n## [1.0.0]\n\n- Old.\n", "2.1.0-rc.1")]
    [DataRow("# Changelog\n\n## [Unreleased]\n\n## [1.0.0]\n\n- Old.\n", "2.1.0-rc.1")]
    public void MissingEmptyOrDuplicateSectionFailsClosed(string markdown, string version) =>
        Assert.ThrowsExactly<InvalidDataException>(() =>
            ReleaseChangelog.Extract(markdown, version, Commit, "CHANGELOG.md"));
}
