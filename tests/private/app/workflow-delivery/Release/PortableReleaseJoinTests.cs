using WorkflowDelivery.Platform;
using WorkflowDelivery.Release;

namespace WorkflowDelivery.Tests.Release;

[TestClass]
public sealed class PortableReleaseJoinTests(TestContext context)
{
    private static readonly string[] Roster = ["linux-x64", "linux-arm64", "win-x64",
        "osx-x64", "osx-arm64"];

    [TestMethod]
    [DataRow("linux-x64,linux-arm64,win-x64,osx-x64,osx-arm64")]
    [DataRow("linux-x64,win-x64")]
    public async Task CompleteRosterJoinsInPlannedOrderAndKeepsExactBytes(string declaredRids)
    {
        string[] roster = declaredRids.Split(',');
        using var fixture = new JoinFixture(roster);
        ReleaseFile[] files = await PortableReleaseJoin.JoinAsync(fixture.Subject, fixture.Expected,
            fixture.Deliveries.AsEnumerable().Reverse().ToArray(), fixture.Output,
            context.CancellationToken);

        CollectionAssert.AreEqual(roster, files.Select(file => file.Output).ToArray());
        foreach (ReleaseFile file in files)
        {
            string extracted = Path.Combine(fixture.Output, file.Name);
            Assert.AreEqual((file.Size, file.Sha256), OwnedFile.Measure(extracted));
            Assert.AreEqual(file.Output,
                await File.ReadAllTextAsync(extracted, context.CancellationToken));
        }
    }

    [TestMethod]
    [DataRow("missing producer")]
    [DataRow("duplicate producer")]
    [DataRow("unexpected producer")]
    [DataRow("producer outside declared subset")]
    [DataRow("substituted producer")]
    [DataRow("duplicate artifact id")]
    [DataRow("previous run")]
    [DataRow("previous attempt")]
    [DataRow("other revision")]
    [DataRow("other ref")]
    [DataRow("other unit")]
    [DataRow("other channel")]
    [DataRow("other mode")]
    [DataRow("other version")]
    [DataRow("unanimous other version")]
    [DataRow("failed check")]
    [DataRow("other archive")]
    [DataRow("missing original")]
    [DataRow("extra original")]
    [DataRow("wrong length")]
    [DataRow("wrong bytes")]
    public async Task InvalidDeliveryDoesNotEmitAnOriginalSet(string fault)
    {
        using var fixture = new JoinFixture();
        List<PortableReleaseDelivery> deliveries = [.. fixture.Deliveries];
        PortableReleaseDelivery last = deliveries[^1];
        PortableReleasePart part = last.Part;
        ReleaseFile file = part.File;
        string source = Path.Combine(last.Directory, file.Name);
        void ReplaceSubject(PortableReleaseSubject subject) =>
            deliveries[^1] = last with { Part = part with { Subject = subject } };
        switch (fault)
        {
            case "missing producer":
                deliveries.RemoveAt(deliveries.Count - 1);
                break;
            case "duplicate producer":
                deliveries.Add(last);
                break;
            case "unexpected producer":
                deliveries[^1] = last with { Producer = "unknown" };
                break;
            case "producer outside declared subset":
                fixture.Expected.Remove("linux-arm64");
                deliveries.RemoveAll(delivery => delivery.Producer == "win-x64");
                break;
            case "substituted producer":
                deliveries[^1] = last with { Part = deliveries[0].Part };
                break;
            case "duplicate artifact id":
                deliveries[^1] = last with { ArtifactId = deliveries[0].ArtifactId };
                break;
            case "previous run":
                ReplaceSubject(part.Subject with { RunId = "7" });
                break;
            case "previous attempt":
                ReplaceSubject(part.Subject with { Attempt = "2" });
                break;
            case "other revision":
                ReplaceSubject(part.Subject with { Revision = "other" });
                break;
            case "other ref":
                ReplaceSubject(part.Subject with { SelectedRef = "other" });
                break;
            case "other unit":
                ReplaceSubject(part.Subject with { Unit = "other" });
                break;
            case "other channel":
                ReplaceSubject(part.Subject with { Channel = "buddy" });
                break;
            case "other mode":
                ReplaceSubject(part.Subject with { DryRun = false });
                break;
            case "other version":
                deliveries[^1] = last with
                {
                    Part = part with { File = file with { Version = "2.0.0" } }
                };
                break;
            case "unanimous other version":
                deliveries = [.. deliveries.Select(delivery => delivery with
                {
                    Part = delivery.Part with
                    {
                        File = delivery.Part.File with { Version = "2.0.0" },
                    },
                })];
                break;
            case "failed check":
                deliveries[^1] = last with
                {
                    Part = part with
                    {
                        Checks =
                    [.. part.Checks[..^1], new("clean-consumer", ReleaseCheckStatus.Failed)]
                    }
                };
                break;
            case "other archive":
                deliveries[^1] = last with { Part = part with { File = deliveries[0].Part.File } };
                break;
            case "missing original":
                File.Delete(source);
                break;
            case "extra original":
                File.WriteAllText(Path.Combine(last.Directory, "extra"), "unplanned");
                break;
            case "wrong length":
                File.WriteAllText(source, "short");
                break;
            case "wrong bytes":
                File.WriteAllText(source, new string('x', checked((int)file.Size)));
                break;
            default:
                Assert.Fail("Invalid fixture fault.");
                break;
        }

        await Assert.ThrowsExactlyAsync<InvalidDataException>(() => PortableReleaseJoin.JoinAsync(
            fixture.Subject, fixture.Expected, deliveries, fixture.Output,
            context.CancellationToken));
        Assert.IsEmpty(Directory.EnumerateFileSystemEntries(fixture.Output).ToArray());
    }

    private sealed class JoinFixture : IDisposable
    {
        private readonly DirectoryInfo root =
            Directory.CreateTempSubdirectory("portable-release-join-");

        internal PortableReleaseSubject Subject { get; } =
            new("8", "1", "revision", "refs/heads/main", "portable-fixture", "decl.yml",
                "official", true);
        internal Dictionary<string, ReleaseFile> Expected { get; } = new(StringComparer.Ordinal);
        internal List<PortableReleaseDelivery> Deliveries { get; } = [];
        internal string Output { get; }

        internal JoinFixture(string[]? roster = null)
        {
            Output = root.CreateSubdirectory("originals").FullName;
            foreach (string rid in roster ?? Roster)
            {
                string kind = rid == "win-x64" ? "portable-zip" : "portable-tar-gz";
                string extension = rid == "win-x64" ? "zip" : "tar.gz";
                string name = $"portable-fixture-1.0.0-{rid}.{extension}";
                string dir = root.CreateSubdirectory(rid).FullName;
                string original = Path.Combine(dir, name);
                File.WriteAllText(original, rid);
                var expected = new ReleaseFile("portable-assets", rid, kind, name, "1.0.0",
                    name, 0, "");
                Expected.Add(rid, expected);
                (long size, string hash) = OwnedFile.Measure(original);
                var file = expected with { Size = size, Sha256 = hash };
                ReleaseCheck[] checks =
                    [new("publish", ReleaseCheckStatus.Passed),
                        new("contents", ReleaseCheckStatus.Passed),
                        new("clean-consumer", ReleaseCheckStatus.Passed)];
                Deliveries.Add(new(rid, $"1{Deliveries.Count}", dir,
                    new(Subject, rid, file, checks)));
            }
        }

        public void Dispose() => root.Delete(recursive: true);
    }
}
