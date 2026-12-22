using System.Globalization;
using System.Net;

namespace AptRepositoryPublisher.Tests;

[TestClass]
[OSCondition(OperatingSystems.Linux)]
public sealed class PublicationTests
{
    public TestContext TestContext { get; set; } = null!;

    [TestMethod]
    public async Task StagesAllObjectsBeforeBootstrapAndPreservesThePinnedReleaseAcrossReplacement()
    {
        await using var repo = await NativeRepository.CreateAsync(TestContext.CancellationToken);
        var portable = await repo.MakeDebAsync("portable-fixture", "1:1.0+test-1", "all", "first",
            extraFields: "Filename: inaccurate.deb\nSize: 1\n"
                + "SHA256: incorrect\nMD5sum: incorrect\n");
        var native = await repo.MakeDebAsync("native-fixture", "2.0-1", "amd64", "second");
        Assert.AreEqual(0, await repo.PublishAsync(portable));
        var first = repo.Head();
        var firstTag = repo.Bucket.Objects[ConditionalBucket.StableHead].ETag;
        var firstPut = repo.Bucket.Exchanges
            .Single(x => x.Verb == "PUT" && x.Key == ConditionalBucket.StableHead);
        Assert.AreEqual("*", firstPut.IfNoneMatch);
        Assert.IsNull(firstPut.IfMatch);
        var staged = repo.Bucket.Exchanges.TakeWhile(x => x != firstPut)
            .Where(x => x.Verb == "PUT" && x.Status == HttpStatusCode.OK)
            .Select(x => x.Key).ToHashSet(StringComparer.Ordinal);
        CollectionAssert.AreEquivalent(repo.Bucket.Objects.Keys
            .Where(key => key != ConditionalBucket.StableHead).ToArray(),
            staged.ToArray());

        Assert.AreEqual(0, await repo.PublishAsync(native, component: "contrib"));
        var lastPut = repo.Bucket.Exchanges
            .Last(x => x.Verb == "PUT" && x.Key == ConditionalBucket.StableHead);
        Assert.AreEqual(firstTag, lastPut.IfMatch);
        Assert.IsNull(lastPut.IfNoneMatch);
        Assert.IsTrue(repo.Bucket.Exchanges
            .Where(x => x.Verb == "PUT" && x.Key != ConditionalBucket.StableHead)
            .All(x => x.IfNoneMatch == "*" && x.IfMatch is null));
        Assert.IsTrue(repo.Bucket.Objects.Keys.All(key => key == ConditionalBucket.StableHead
            || key.StartsWith("pool/", StringComparison.Ordinal)
            || key.Contains("/by-hash/SHA256/", StringComparison.Ordinal)));
        var old = await repo.VerifyViewAsync(first);
        var current = await repo.VerifyViewAsync(repo.Head());
        var portableBytes = await File.ReadAllBytesAsync(portable, TestContext.CancellationToken);
        foreach (var arch in new[] { "amd64", "arm64" })
        {
            var path = $"main/binary-{arch}/Packages";
            var entry = old[path].Single();
            Assert.AreEqual("portable-fixture", entry["Package"]);
            Assert.AreEqual("1:1.0+test-1", entry["Version"]);
            Assert.AreEqual("all", entry["Architecture"]);
            Assert.DoesNotContain("MD5sum", entry.Keys);
            Assert.AreEqual(NativeRepository.Hash(portableBytes), entry["SHA256"]);
            Assert.AreEqual(entry["Filename"], current[path].Single()["Filename"]);
        }

        Assert.IsEmpty(old["contrib/binary-amd64/Packages"]);
        Assert.AreEqual("native-fixture",
            current["contrib/binary-amd64/Packages"].Single()["Package"]);
        Assert.IsEmpty(current["contrib/binary-arm64/Packages"]);
    }

    [TestMethod]
    [DataRow(false)]
    [DataRow(true)]
    [Timeout(30_000, CooperativeCancellation = true)]
    public async Task StalePublisherRereadsAndRetainsTheWinningPackage(bool existingRelease)
    {
        await using var repo = await NativeRepository.CreateAsync(TestContext.CancellationToken);
        if (existingRelease)
        {
            Assert.AreEqual(0, await repo.PublishAsync(
                await repo.MakeDebAsync("seed-fixture", "1.0", "all", "seed")));
        }

        var left = await repo.MakeDebAsync("left-fixture", "1.0", "all", "left");
        var right = await repo.MakeDebAsync("right-fixture", "1.0", "amd64", "right");
        repo.Bucket.InterleaveAtNextCommit(async () =>
            Assert.AreEqual(0, await repo.PublishAsync(right)));
        Assert.AreEqual(0, await repo.PublishAsync(left));
        var view = await repo.VerifyViewAsync(repo.Head());
        var expected = existingRelease
            ? new[] { "seed-fixture", "left-fixture", "right-fixture" }
            : new[] { "left-fixture", "right-fixture" };
        CollectionAssert.AreEquivalent(expected,
            view["main/binary-amd64/Packages"].Select(x => x["Package"]).ToArray());

        var losingArchive = view["main/binary-amd64/Packages"]
            .Single(entry => entry["Package"] == "left-fixture")["Filename"];
        AssertSingleArchiveUpload(repo.Bucket, losingArchive);
        var commits = repo.Bucket.Exchanges
            .Where(x => x.Key == ConditionalBucket.StableHead).ToArray();
        var stale = Array.FindIndex(commits, x => x.Status == HttpStatusCode.PreconditionFailed);
        Assert.IsGreaterThanOrEqualTo(0, stale);
        Assert.IsTrue(commits.Skip(stale + 1)
            .Any(x => x.Verb == "GET" && x.Status == HttpStatusCode.OK));
        Assert.AreEqual(HttpStatusCode.OK, commits.Last(x => x.Verb == "PUT").Status);
    }

    [TestMethod]
    [DataRow(false)]
    [DataRow(true)]
    [Timeout(30_000, CooperativeCancellation = true)]
    public async Task LostWriteResultRequiresRereadBeforeSuccess(bool committed)
    {
        await using var repo = await NativeRepository.CreateAsync(TestContext.CancellationToken);
        var package = await repo.MakeDebAsync("ambiguous-fixture", "1.0", "all", "payload");
        repo.Bucket.FaultNextCommit(
            committed
                ? ConditionalBucket.WriteFault.LoseReplyAfterWrite
                : ConditionalBucket.WriteFault.DropBeforeWrite);
        Assert.AreEqual(0, await repo.PublishAsync(package));
        var head = repo.Bucket.Exchanges
            .Where(x => x.Key == ConditionalBucket.StableHead).ToArray();
        var failure = Array.FindIndex(head, x => x.Status is null);
        Assert.IsGreaterThanOrEqualTo(0, failure);
        Assert.AreEqual("GET", head[failure + 1].Verb);
        Assert.AreEqual(committed ? HttpStatusCode.OK : HttpStatusCode.NotFound,
            head[failure + 1].Status);
        Assert.AreEqual(!committed,
            head.Skip(failure + 1).Any(x => x.Verb == "PUT" && x.Status == HttpStatusCode.OK));
        var view = await repo.VerifyViewAsync(repo.Head());
        var entry = view["main/binary-amd64/Packages"].Single();
        Assert.AreEqual("ambiguous-fixture", entry["Package"]);
        AssertSingleArchiveUpload(repo.Bucket, entry["Filename"]);
    }

    [TestMethod]
    public async Task ReplayReusesBytesAndConflictingIdentityCannotPublishInAnotherSuite()
    {
        await using var repo = await NativeRepository.CreateAsync(TestContext.CancellationToken);
        var original = await repo.MakeDebAsync("identity-fixture", "1.0", "all", "bytes one");
        var different = await repo.MakeDebAsync("identity-fixture", "1.0", "all", "bytes two");
        Assert.AreEqual(0, await repo.PublishAsync(original));
        var head = repo.Head();
        var originalView = await repo.VerifyViewAsync(head);
        var filename = originalView["main/binary-amd64/Packages"].Single()["Filename"];
        Assert.AreEqual(0, await repo.PublishAsync(original));
        Assert.AreEqual(1, repo.Bucket.Exchanges
            .Count(x => x.Key == ConditionalBucket.StableHead && x.Verb == "PUT"));
        await Assert.ThrowsAsync<InvalidDataException>(
            () => repo.PublishAsync(different, suite: "testing"));
        Assert.DoesNotContain("dists/testing/InRelease", repo.Bucket.Objects.Keys);
        var originalBytes = await File.ReadAllBytesAsync(original, TestContext.CancellationToken);
        CollectionAssert.AreEqual(originalBytes, repo.Bucket.Objects[filename].Bytes);
        CollectionAssert.AreEqual(head, repo.Head());
        Assert.AreEqual(0, await repo.PublishAsync(original, suite: "testing"));
        var secondSuite = await repo.VerifyViewAsync(repo.Head("testing"), "testing");
        Assert.AreEqual(filename, secondSuite["main/binary-arm64/Packages"].Single()["Filename"]);

        repo.Bucket.ReplaceBytes(filename, "damaged archive"u8.ToArray());
        await Assert.ThrowsAsync<InvalidDataException>(() => repo.PublishAsync(original));
        CollectionAssert.AreEqual(head, repo.Head());
    }

    [TestMethod]
    [DataRow(false)]
    [DataRow(true)]
    public async Task CorruptedSignedBaseOrReferencedIndexPreventsACommit(bool corruptIndex)
    {
        await using var repo = await NativeRepository.CreateAsync(TestContext.CancellationToken);
        var original = await repo.MakeDebAsync("trusted-fixture", "1.0", "all", "trusted");
        var next = await repo.MakeDebAsync("new-fixture", "1.0", "all", "next");
        Assert.AreEqual(0, await repo.PublishAsync(original));
        var key = corruptIndex
            ? repo.Bucket.Objects.Keys.First(k =>
                k.Contains("/main/binary-amd64/by-hash/", StringComparison.Ordinal)
                && repo.Bucket.Objects[k].Bytes.AsSpan().IndexOf("Package: trusted-fixture"u8) >= 0)
            : ConditionalBucket.StableHead;
        var bytes = repo.Bucket.Objects[key].Bytes.ToArray();
        if (corruptIndex)
        {
            var description = bytes.AsSpan().IndexOf("Description: "u8) + "Description: "u8.Length;
            bytes[description] ^= 1;
        }
        else
        {
            var signature = bytes.AsSpan().IndexOf("-----BEGIN PGP SIGNATURE-----"u8);
            var packet = signature + bytes.AsSpan(signature).IndexOf("\n\n"u8) + 2;
            bytes[packet + 12] = bytes[packet + 12] == (byte)'A' ? (byte)'B' : (byte)'A';
        }

        repo.Bucket.ReplaceBytes(key, bytes);

        await Assert.ThrowsAsync<InvalidDataException>(() => repo.PublishAsync(next));
        Assert.AreEqual(1, repo.Bucket.Exchanges
            .Count(x => x.Key == ConditionalBucket.StableHead && x.Verb == "PUT"));
    }

    [TestMethod]
    [Timeout(30_000, CooperativeCancellation = true)]
    public async Task DelayedConditionalWriteCannotReplaceANewerReleaseAfterRetry()
    {
        await using var repo = await NativeRepository.CreateAsync(TestContext.CancellationToken);
        var baseDeb = await repo.MakeDebAsync("base-fixture", "1.0", "all", "base");
        var left = await repo.MakeDebAsync("late-fixture", "1.0", "all", "late");
        var right = await repo.MakeDebAsync("newer-fixture", "1.0", "all", "newer");
        Assert.AreEqual(0, await repo.PublishAsync(baseDeb));
        repo.Bucket.FaultNextCommit(ConditionalBucket.WriteFault.DelayWrite);
        Assert.AreEqual(0, await repo.PublishAsync(left));
        Assert.AreEqual(0, await repo.PublishAsync(right));
        var before = repo.Head();

        Assert.AreEqual(HttpStatusCode.PreconditionFailed, repo.Bucket.CompleteDelayedWrite());
        CollectionAssert.AreEqual(before, repo.Head());
        var view = await repo.VerifyViewAsync(repo.Head());
        string[] expected = ["base-fixture", "late-fixture", "newer-fixture"];
        CollectionAssert.AreEquivalent(expected,
            view["main/binary-amd64/Packages"].Select(p => p["Package"]).ToArray());
    }

    [TestMethod]
    [Timeout(30_000, CooperativeCancellation = true)]
    public async Task OrphanedArchiveAfterCancellationRejectsDifferentBytesAcrossSuites()
    {
        await using var repo = await NativeRepository.CreateAsync(TestContext.CancellationToken);
        var original = await repo.MakeDebAsync("orphan-fixture", "1.0", "all", "orphan bytes");
        var conflict = await repo.MakeDebAsync("orphan-fixture", "1.0", "all", "conflicting bytes");
        using var crash = CancellationTokenSource.CreateLinkedTokenSource(
            TestContext.CancellationToken);
        repo.Bucket.InterleaveAtNextCommit(() =>
        {
            crash.Cancel();
            return Task.FromCanceled(crash.Token);
        });
        await Assert.ThrowsAsync<OperationCanceledException>(
            () => repo.PublishAsync(original, token: crash.Token));
        var orphan = repo.Bucket.Objects
            .Single(x => x.Key.StartsWith("pool/", StringComparison.Ordinal));
        var digest = NativeRepository.Hash(
            await File.ReadAllBytesAsync(original, TestContext.CancellationToken));
        Assert.AreEqual(digest, NativeRepository.Hash(orphan.Value.Bytes));
        await Assert.ThrowsAsync<InvalidDataException>(
            () => repo.PublishAsync(conflict, suite: "testing"));
        Assert.IsFalse(repo.Bucket.Objects.Keys
            .Any(k => k.EndsWith("/InRelease", StringComparison.Ordinal)));
        Assert.AreEqual(0, await repo.PublishAsync(original));
        var view = await repo.VerifyViewAsync(repo.Head());
        Assert.AreEqual(digest, view["main/binary-amd64/Packages"].Single()["SHA256"]);
    }

    [TestMethod]
    public async Task BatchCommitsEachInputAndReplayResumesAfterAnAbsentFile()
    {
        await using var repo = await NativeRepository.CreateAsync(TestContext.CancellationToken);
        var first = await repo.MakeDebAsync("batch-fixture", "1.0", "all", "one");
        var next = await repo.MakeDebAsync("batch-fixture", "2.0", "all", "two");
        var missing = Path.Combine(repo.Root, "next.deb");
        await Assert.ThrowsAsync<FileNotFoundException>(() => repo.PublishAsync([first, missing]));
        var pinned = repo.Head();
        Assert.AreEqual(1, repo.Bucket.Exchanges
            .Count(x => x.Key == ConditionalBucket.StableHead && x.Verb == "PUT"));
        File.Copy(next, missing);
        Assert.AreEqual(0, await repo.PublishAsync([first, missing]));
        Assert.AreEqual(2, repo.Bucket.Exchanges
            .Count(x => x.Key == ConditionalBucket.StableHead && x.Verb == "PUT"));
        var previous = await repo.VerifyViewAsync(pinned);
        Assert.AreEqual("1.0", previous["main/binary-amd64/Packages"].Single()["Version"]);
        var current = await repo.VerifyViewAsync(repo.Head());
        string[] versions = ["1.0", "2.0"];
        CollectionAssert.AreEquivalent(versions,
            current["main/binary-amd64/Packages"].Select(p => p["Version"]).ToArray());
    }

    [TestMethod]
    public async Task TruncatedDebWithReadableControlCannotStageAnyObjects()
    {
        var ct = TestContext.CancellationToken;
        await using var repo = await NativeRepository.CreateAsync(ct);
        var path = await repo.MakeDebAsync(
            "truncated-fixture", "1.0", "all", "payload to truncate");
        var archive = await File.ReadAllBytesAsync(path, ct);
        var dataMember = archive.AsSpan().IndexOf("data.tar."u8);
        Assert.IsGreaterThan(0, dataMember);
        using (var file = File.OpenWrite(path))
        {
            // An ar member header is 60 bytes. The control member remains fully readable.
            file.SetLength(dataMember + 62);
        }

        Assert.AreEqual("truncated-fixture",
            (await NativeRepository.RunAsync("dpkg-deb", ["--field", path, "Package"], ct)).Trim());
        await Assert.ThrowsAsync<InvalidDataException>(() => repo.PublishAsync(path));
        Assert.IsEmpty(repo.Bucket.Exchanges);
    }

    [TestMethod]
    [DataRow(true)]
    [DataRow(false)]
    public async Task UnadvertisedArchitectureOrChangedSuiteLayoutCannotChangeThePublishedHead(
        bool changeLayout)
    {
        await using var repo = await NativeRepository.CreateAsync(TestContext.CancellationToken);
        var seed = await repo.MakeDebAsync("seed-fixture", "1.0", "all", "seed");
        Assert.AreEqual(0, await repo.PublishAsync(seed));
        var committed = repo.Head();
        var previousRequests = repo.Bucket.Exchanges.Count;
        var architecture = changeLayout ? "amd64" : "riscv64";
        var package = await repo.MakeDebAsync("layout-fixture", "1.0", architecture, "new package");

        await Assert.ThrowsAsync<InvalidDataException>(() => repo.PublishAsync(package,
            architectures: changeLayout ? "amd64" : "amd64,arm64"));
        CollectionAssert.AreEqual(committed, repo.Head());
        Assert.IsFalse(repo.Bucket.Exchanges.Skip(previousRequests)
            .Any(request => request.Verb == "PUT"));
    }

    [TestMethod]
    [DataRow("pool/", false)]
    [DataRow("pool/", true)]
    [DataRow("dists/stable/main/binary-amd64/by-hash/SHA256/", false)]
    [DataRow("dists/stable/main/binary-amd64/by-hash/SHA256/", true)]
    [Timeout(30_000, CooperativeCancellation = true)]
    public async Task AmbiguousImmutableUploadIsReconciledBeforeTheNewReleaseIsVisible(
        string prefix, bool applied)
    {
        await using var repo = await NativeRepository.CreateAsync(TestContext.CancellationToken);
        var original = await repo.MakeDebAsync("stage-fixture", "1.0", "amd64", "original");
        var next = await repo.MakeDebAsync("stage-fixture", "2.0", "amd64", "next");
        Assert.AreEqual(0, await repo.PublishAsync(original));
        var pinned = repo.Head();
        var validator = repo.Bucket.Objects[ConditionalBucket.StableHead].ETag;
        var start = repo.Bucket.Exchanges.Count;
        repo.Bucket.FaultNextWrite(key => key.StartsWith(prefix, StringComparison.Ordinal),
            applied
                ? ConditionalBucket.WriteFault.LoseReplyAfterWrite
                : ConditionalBucket.WriteFault.DropBeforeWrite);

        repo.Bucket.InterleaveAtNextCommit(async () =>
        {
            CollectionAssert.AreEqual(pinned, repo.Head());
            var prior = await repo.VerifyViewAsync(pinned);
            Assert.AreEqual("1.0", prior["main/binary-amd64/Packages"].Single()["Version"]);
        });
        Assert.AreEqual(0, await repo.PublishAsync(next));

        var trace = repo.Bucket.Exchanges.Skip(start).ToArray();
        var failure = Array.FindIndex(trace, item => item.Status is null);
        Assert.IsGreaterThanOrEqualTo(0, failure);
        var upload = trace[failure];
        Assert.StartsWith(prefix, upload.Key);
        Assert.AreEqual("PUT", upload.Verb);
        Assert.AreEqual("*", upload.IfNoneMatch);
        var commit = Array.FindIndex(trace,
            item => item.Key == ConditionalBucket.StableHead && item.Verb == "PUT");
        Assert.IsGreaterThan(failure, commit);
        Assert.AreEqual(validator, trace[commit].IfMatch);
        var reconciliation = trace[(failure + 1)..commit]
            .Where(item => item.Key == upload.Key).ToArray();
        Assert.AreEqual("GET", reconciliation[0].Verb);
        Assert.AreEqual(applied ? HttpStatusCode.OK : HttpStatusCode.NotFound,
            reconciliation[0].Status);
        var retried = reconciliation.Where(item => item.Verb == "PUT").ToArray();
        Assert.HasCount(applied ? 0 : 1, retried);
        if (!applied)
        {
            Assert.AreEqual("*", retried[0].IfNoneMatch);
            Assert.AreEqual(HttpStatusCode.OK, retried[0].Status);
        }

        var current = await repo.VerifyViewAsync(repo.Head());
        string[] versions = ["1.0", "2.0"];
        CollectionAssert.AreEquivalent(versions,
            current["main/binary-amd64/Packages"].Select(p => p["Version"]).ToArray());
    }

    [TestMethod]
    public async Task SigningFailureKeepsTheExistingReleaseReadableAndRetryReusesStagedObjects()
    {
        await using var repo = await NativeRepository.CreateAsync(TestContext.CancellationToken);
        var original = await repo.MakeDebAsync(
            "sign-fixture", "1.0", "amd64", "signed before failure");
        var next = await repo.MakeDebAsync("sign-fixture", "2.0", "amd64", "staged during failure");
        Assert.AreEqual(0, await repo.PublishAsync(original));
        var pinned = repo.Head();
        var validator = repo.Bucket.Objects[ConditionalBucket.StableHead].ETag;
        var start = repo.Bucket.Exchanges.Count;
        var error = await Assert.ThrowsAsync<InvalidDataException>(() =>
            repo.PublishAsync([next], signingKey: new string('0', 40)));
        StringAssert.Contains(error.Message, "gpg exited");

        var writes = repo.Bucket.Exchanges.Skip(start).Where(item => item.Verb == "PUT").ToArray();
        Assert.IsFalse(writes.Any(item => item.Key == ConditionalBucket.StableHead));
        var staged = writes.Where(item => item.Status == HttpStatusCode.OK)
            .ToDictionary(item => item.Key, item => repo.Bucket.Objects[item.Key].ETag,
                StringComparer.Ordinal);
        Assert.IsTrue(staged.Keys.Any(key => key.StartsWith("pool/", StringComparison.Ordinal)));
        Assert.IsTrue(staged.Keys
            .Any(key => key.Contains("/by-hash/SHA256/", StringComparison.Ordinal)));
        Assert.AreEqual(validator, repo.Bucket.Objects[ConditionalBucket.StableHead].ETag);
        CollectionAssert.AreEqual(pinned, repo.Head());
        var prior = await repo.VerifyViewAsync(repo.Head());
        Assert.AreEqual("1.0", prior["main/binary-amd64/Packages"].Single()["Version"]);

        Assert.AreEqual(0, await repo.PublishAsync(next));
        foreach (var (key, etag) in staged)
        {
            Assert.AreEqual(etag, repo.Bucket.Objects[key].ETag, key);
        }

        var committed = repo.Bucket.Exchanges
            .Last(item => item.Key == ConditionalBucket.StableHead && item.Verb == "PUT");
        Assert.AreEqual(validator, committed.IfMatch);
        var current = await repo.VerifyViewAsync(repo.Head());
        string[] versions = ["1.0", "2.0"];
        CollectionAssert.AreEquivalent(versions,
            current["main/binary-amd64/Packages"].Select(p => p["Version"]).ToArray());
    }

    [TestMethod]
    [DataRow(true)]
    [DataRow(false)]
    [Timeout(30_000, CooperativeCancellation = true)]
    public async Task RateLimitedPutRereadsTheOriginAndCommitsWithItsPrecondition(bool head)
    {
        await using var repo = await NativeRepository.CreateAsync(TestContext.CancellationToken);
        var seed = await repo.MakeDebAsync("limit-fixture", "1.0", "amd64", "first");
        var next = await repo.MakeDebAsync("limit-fixture", "2.0", "amd64", "next");
        Assert.AreEqual(0, await repo.PublishAsync(seed));
        var validator = repo.Bucket.Objects[ConditionalBucket.StableHead].ETag;
        var key = head
            ? ConditionalBucket.StableHead : "pool/limit-fixture/limit-fixture_2.0_amd64.deb";
        var start = repo.Bucket.Exchanges.Count;
        repo.Bucket.FaultNextWrite(candidate => candidate == key,
            ConditionalBucket.WriteFault.Throttle);

        Assert.AreEqual(0, await repo.PublishAsync(next));

        var requests = repo.Bucket.Exchanges.Skip(start).Where(item => item.Key == key).ToArray();
        var throttle = Array.FindIndex(requests,
            item => item.Status == HttpStatusCode.TooManyRequests);
        Assert.IsGreaterThanOrEqualTo(0, throttle);
        Assert.AreEqual("PUT", requests[throttle].Verb);
        Assert.AreEqual("GET", requests[throttle + 1].Verb);
        Assert.AreEqual(head ? HttpStatusCode.OK : HttpStatusCode.NotFound,
            requests[throttle + 1].Status);
        var retry = requests.Skip(throttle + 1).Single(item => item.Verb == "PUT");
        Assert.AreEqual(HttpStatusCode.OK, retry.Status);
        Assert.AreEqual(head ? validator : null, retry.IfMatch);
        Assert.AreEqual(head ? null : "*", retry.IfNoneMatch);
        var view = await repo.VerifyViewAsync(repo.Head());
        string[] versions = ["1.0", "2.0"];
        CollectionAssert.AreEquivalent(versions,
            view["main/binary-amd64/Packages"].Select(p => p["Version"]).ToArray());
    }

    [TestMethod]
    [Timeout(30_000, CooperativeCancellation = true)]
    public async Task BatchDeadlineStopsPersistentWritesAndReplayCompletesTheRemainingInputs()
    {
        var ct = TestContext.CancellationToken;
        await using var repo = await NativeRepository.CreateAsync(ct);
        var seed = await repo.MakeDebAsync("deadline-fixture", "1.0", "amd64", "seed");
        var blocked = await repo.MakeDebAsync("deadline-fixture", "2.0", "amd64", "blocked");
        var queued = await repo.MakeDebAsync("deadline-fixture", "3.0", "amd64", "queued");
        Assert.AreEqual(0, await repo.PublishAsync(seed));
        var pinned = repo.Head();
        var validator = repo.Bucket.Objects[ConditionalBucket.StableHead].ETag;
        const string seedKey = "pool/deadline-fixture/deadline-fixture_1.0_amd64.deb";
        const string blockedKey = "pool/deadline-fixture/deadline-fixture_2.0_amd64.deb";
        const string queuedKey = "pool/deadline-fixture/deadline-fixture_3.0_amd64.deb";
        var start = repo.Bucket.Exchanges.Count;
        repo.Bucket.PersistentWriteFault = key => key == blockedKey
            ? ConditionalBucket.WriteFault.DropBeforeWrite : ConditionalBucket.WriteFault.None;
        string[] batch = [seed, blocked, queued];
        using var diagnostic = new StringWriter(CultureInfo.InvariantCulture);
        var originalError = Console.Error;
        try
        {
            Console.SetError(diagnostic);
            Assert.AreEqual(1, await repo.PublishAsync(batch, timeoutSeconds: "1"));
        }
        finally
        {
            Console.SetError(originalError);
        }

        StringAssert.Contains(diagnostic.ToString(), "timed out");
        StringAssert.Contains(diagnostic.ToString(), "Rerun the same input");
        Assert.IsFalse(ct.IsCancellationRequested);
        var trace = repo.Bucket.Exchanges.Skip(start).ToArray();
        Assert.IsTrue(trace.Any(item => item.Key == seedKey && item.Verb == "GET"
            && item.Status == HttpStatusCode.OK));
        Assert.IsGreaterThanOrEqualTo(2, trace.Count(item => item.Key == blockedKey
            && item.Verb == "PUT" && item.Status is null));
        Assert.IsFalse(trace.Any(item => item.Key == queuedKey));
        Assert.IsFalse(trace.Any(item =>
            item.Verb == "PUT" && item.Key == ConditionalBucket.StableHead));
        Assert.AreEqual(validator, repo.Bucket.Objects[ConditionalBucket.StableHead].ETag);
        CollectionAssert.AreEqual(pinned, repo.Head());
        var prior = await repo.VerifyViewAsync(pinned);
        Assert.AreEqual("1.0", prior["main/binary-amd64/Packages"].Single()["Version"]);

        repo.Bucket.PersistentWriteFault = null;
        var restart = repo.Bucket.Exchanges.Count;
        var commits = new List<(string Key, byte[] Release, int Exchanges)>();
        repo.Bucket.ObserveCommit = (key, release) =>
            commits.Add((key, release.ToArray(), repo.Bucket.Exchanges.Count));
        Assert.AreEqual(0, await repo.PublishAsync(batch));

        // A correct final set alone cannot establish per-file publication order.
        Assert.HasCount(2, commits);
        Assert.IsTrue(commits.All(item => item.Key == ConditionalBucket.StableHead));
        var beforeFirst = repo.Bucket.Exchanges.Skip(restart).Take(commits[0].Exchanges - restart);
        Assert.IsTrue(beforeFirst.Any(item => item.Key == seedKey && item.Verb == "GET"
            && item.Status == HttpStatusCode.OK));
        var intermediate = await repo.VerifyViewAsync(commits[0].Release);
        var prefix = intermediate["main/binary-amd64/Packages"]
            .Select(entry => entry["Version"]).ToArray();
        TestContext.WriteLine($"First rerun commit: {string.Join(", ", prefix)}");
        string[] firstVersions = ["1.0", "2.0"];
        CollectionAssert.AreEquivalent(firstVersions, prefix);
        CollectionAssert.AreEqual(commits[1].Release, repo.Head());
        var current = await repo.VerifyViewAsync(repo.Head());
        string[] versions = ["1.0", "2.0", "3.0"];
        CollectionAssert.AreEquivalent(versions,
            current["main/binary-amd64/Packages"].Select(p => p["Version"]).ToArray());
    }

    [TestMethod]
    public async Task EquivalentDebianVersionsCannotClaimDifferentArchivesAcrossSuites()
    {
        var ct = TestContext.CancellationToken;
        await using var repo = await NativeRepository.CreateAsync(ct);
        var original = await repo.MakeDebAsync("alias-fixture", "1.0-0", "amd64", "published");
        var draft = await repo.MakeDebAsync("alias-fixture", "0:1.0", "amd64", "draft");
        Assert.AreEqual(0, await repo.PublishAsync(original));
        var pinned = repo.Head();
        var view = await repo.VerifyViewAsync(pinned);
        var record = view["main/binary-amd64/Packages"].Single();
        const string filename = "pool/alias-fixture/alias-fixture_1.0_amd64.deb";
        Assert.AreEqual("1.0-0", record["Version"]);
        Assert.AreEqual(filename, record["Filename"]);

        await Assert.ThrowsAsync<InvalidDataException>(() => repo.PublishAsync(draft,
            suite: "testing"));
        Assert.DoesNotContain("dists/testing/InRelease", repo.Bucket.Objects.Keys);
        CollectionAssert.AreEqual(pinned, repo.Head());
        var archives = repo.Bucket.Objects.Keys.Where(key =>
            key.StartsWith("pool/", StringComparison.Ordinal)).ToArray();
        Assert.HasCount(1, archives);
        Assert.AreEqual(filename, archives[0]);
        CollectionAssert.AreEqual(await File.ReadAllBytesAsync(original, ct),
            repo.Bucket.Objects[filename].Bytes);
    }

    private static void AssertSingleArchiveUpload(ConditionalBucket bucket, string filename)
    {
        var transfers = bucket.Exchanges.Where(item => item.Key == filename).ToArray();
        Assert.HasCount(1, transfers, filename);
        Assert.AreEqual("PUT", transfers[0].Verb);
        Assert.AreEqual(HttpStatusCode.OK, transfers[0].Status);
    }
}
