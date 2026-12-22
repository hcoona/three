using System.Net;
using System.Text.Json;

namespace AptRepositoryPublisher.Tests;

[TestClass]
[OSCondition(OperatingSystems.Linux)]
public sealed class HistoryTests
{
    public TestContext TestContext { get; set; } = null!;

    private sealed record Cut(string Kind, int Actor, string Suite, byte[]? Release = null,
        Dictionary<string, ConditionalBucket.Stored>? Snapshot = null);

    [TestMethod]
    [Timeout(30_000, CooperativeCancellation = true)]
    public async Task EveryConfirmationHasTheRequestedSlots()
    {
        var ct = TestContext.CancellationToken;
        await using var repo = await NativeRepository.CreateAsync(ct);
        var a = await repo.MakeDebAsync("portable-fixture", "1.0", "all", "portable");
        var b = await repo.MakeDebAsync("native-fixture", "1.0", "amd64", "native");
        var hashA = NativeRepository.Hash(await File.ReadAllBytesAsync(a, ct));
        var hashB = NativeRepository.Hash(await File.ReadAllBytesAsync(b, ct));
        var cuts = new List<Cut>();
        var bucket = repo.Bucket;
        int active = 0;

        void Capture(string kind, int actor, string suite, byte[] release)
        {
            var snapshot = bucket.Objects.ToDictionary(item => item.Key,
                item => item.Value with { Bytes = item.Value.Bytes.ToArray() }, StringComparer.Ordinal);
            cuts.Add(new Cut(kind, actor, suite, release.ToArray(), snapshot));
        }

        // Only the controlled transport observes commits. The nested call returns
        // before the outer request is resolved, including on a stale validator.
        bucket.ObserveCommit = (key, release) => Capture("commit", active, key switch
        {
            ConditionalBucket.StableHead => "stable",
            "dists/testing/InRelease" => "testing",
            _ => throw new AssertFailedException($"Unexpected release: {key}"),
        }, release);

        async Task Call(int actor, string deb, string suite, string component)
        {
            var previous = active;
            active = actor;
            Assert.AreEqual(0, await repo.PublishAsync(deb, suite, component));
            cuts.Add(new Cut("confirm", actor, suite));
            active = previous;
        }

        await Call(1, a, "stable", "main");
        Capture("pin", 1, "stable", repo.Head());
        bucket.InterleaveAtNextCommit(() => Call(3, a, "stable", "contrib"));
        await Call(2, b, "stable", "contrib");
        bucket.FaultNextCommit(ConditionalBucket.WriteFault.LoseReplyAfterWrite);
        await Call(4, a, "testing", "main");
        var recovery = bucket.Exchanges.Where(x => x.Key == "dists/testing/InRelease").ToArray();
        Capture("pin", 4, "testing", repo.Head("testing"));
        await Call(5, b, "testing", "contrib");
        await Call(6, a, "stable", "contrib");

        // Bind letters to actual package bytes, not just names or locations.
        string Identify(Dictionary<string, string> entry)
        {
            Assert.AreEqual("1.0", entry["Version"]);
            return (entry["Package"], entry["Architecture"], entry["SHA256"]) switch
            {
                ("portable-fixture", "all", var hash) when hash == hashA => "A",
                ("native-fixture", "amd64", var hash) when hash == hashB => "B",
                _ => throw new AssertFailedException("Unexpected archive in signed view."),
            };
        }

        var observed = new List<object>();
        foreach (var cut in cuts)
        {
            string[] slots = [];
            if (cut.Release is not null)
            {
                // Validate every view both at its observation and after all replacements.
                var view = await repo.VerifyViewAsync(cut.Release, cut.Suite, cut.Snapshot);
                await repo.VerifyViewAsync(cut.Release, cut.Suite);
                string Slot(string path) =>
                    string.Concat(view[path].Select(Identify).Order(StringComparer.Ordinal));
                slots = [Slot("main/binary-amd64/Packages"), Slot("main/binary-arm64/Packages"),
                    Slot("contrib/binary-amd64/Packages"), Slot("contrib/binary-arm64/Packages")];
            }

            observed.Add(new { @event = cut.Kind, actor = cut.Actor, suite = cut.Suite, slots });
        }

        var actual = JsonSerializer.SerializeToElement(observed);
        TestContext.WriteLine($"Observed APT history: {actual}");
        var expected = JsonElement.Parse(await File.ReadAllBytesAsync(
            Path.Combine(AppContext.BaseDirectory, "history.json"), ct));
        Assert.IsTrue(JsonElement.DeepEquals(expected, actual), $"Unexpected APT history: {actual}");

        var writes = bucket.Exchanges.Where(x => x.Verb == "PUT" &&
            x.Key.EndsWith("/InRelease", StringComparison.Ordinal)).ToArray();
        HttpStatusCode?[] replies = [HttpStatusCode.OK, HttpStatusCode.OK,
            HttpStatusCode.PreconditionFailed, HttpStatusCode.OK, null, HttpStatusCode.OK];
        CollectionAssert.AreEqual(replies, writes.Select(x => x.Status).ToArray());
        var commits = cuts.Where(c => c.Kind == "commit").ToArray();
        string Validator(int i) => commits[i].Snapshot![ConditionalBucket.StableHead].ETag;
        Assert.AreEqual(Validator(0), writes[1].IfMatch);
        Assert.AreEqual(Validator(0), writes[2].IfMatch);
        Assert.AreEqual(Validator(1), writes[3].IfMatch);
        Assert.HasCount(3, recovery);
        Assert.AreEqual(writes[4], recovery[1]);
        Assert.AreEqual("GET", recovery[2].Verb);
        Assert.AreEqual(HttpStatusCode.OK, recovery[2].Status);
    }
}
