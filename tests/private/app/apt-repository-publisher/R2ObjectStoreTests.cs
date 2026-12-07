using System.Net;
using System.Net.Http.Headers;
using System.Text;
using Amazon.S3;

namespace AptRepositoryPublisher.Tests;

[TestClass]
public sealed class R2ObjectStoreTests
{
    public TestContext TestContext { get; set; } = null!;

    [TestMethod]
    public async Task ArtifactAndHeadWritesHaveDistinctCachePoliciesAndExactPreconditions()
    {
        using var bucket = new ConditionalBucket();
        using var client = bucket.CreateClient();
        var store = new R2ObjectStore(client, ConditionalBucket.Bucket);
        var ct = TestContext.CancellationToken;
        const string archive = "pool/fixture+name/1.0/fixture.deb";
        const string head = ConditionalBucket.StableHead;

        Assert.IsNull(await store.GetAsync(head, ct));
        using var deb = new MemoryStream("archive"u8.ToArray());
        Assert.IsTrue(await store.TryPutAsync(archive, deb, null, immutable: true, ct));
        var upload = bucket.Exchanges[^1];
        Assert.AreEqual(archive, upload.Key);
        Assert.AreEqual("*", upload.IfNoneMatch);
        var artifactPolicy = CacheControlHeaderValue.Parse(upload.CacheControl!);
        Assert.IsTrue(artifactPolicy.Public);
        Assert.IsGreaterThan(TimeSpan.Zero, artifactPolicy.MaxAge!.Value);
        Assert.Contains("immutable", artifactPolicy.Extensions.Select(directive => directive.Name));
        Assert.AreEqual("application/vnd.debian.binary-package", upload.ContentType);

        using var initial = new MemoryStream("first release"u8.ToArray());
        Assert.IsTrue(await store.TryPutAsync(head, initial, null, immutable: false, ct));
        var creation = bucket.Exchanges[^1];
        Assert.AreEqual("*", creation.IfNoneMatch);
        Assert.IsNull(creation.IfMatch);
        Assert.AreEqual("no-store", creation.CacheControl);
        Assert.AreEqual("text/plain", creation.ContentType);
        using var baseRelease = await store.GetAsync(head, ct);
        Assert.IsNotNull(baseRelease);
        string exact = bucket.Objects[head].ETag;
        Assert.AreEqual(exact, baseRelease.ETag);
        using var oldContent = new StreamReader(baseRelease.Body);
        Assert.AreEqual("first release", await oldContent.ReadToEndAsync(ct));

        using var update = new MemoryStream("second release"u8.ToArray());
        Assert.IsTrue(await store.TryPutAsync(head, update, exact, immutable: false, ct));
        var replacement = bucket.Exchanges[^1];
        Assert.AreEqual(exact, replacement.IfMatch);
        Assert.IsNull(replacement.IfNoneMatch);
        Assert.AreEqual("no-store", replacement.CacheControl);
        using var stale = new MemoryStream("stale release"u8.ToArray());
        Assert.IsFalse(await store.TryPutAsync(head, stale, exact, immutable: false, ct));
        Assert.AreEqual("second release", Encoding.UTF8.GetString(bucket.Objects[head].Bytes));
    }

    [TestMethod]
    public async Task HttpsR2PutUsesAutoRegionSigV4WithAnUnchunkedConditionalPayload()
    {
        var endpoint = new Uri(
            "https://0123456789abcdef0123456789abcdef.r2.cloudflarestorage.com/");
        using var bucket = new ConditionalBucket();
        var captured = false;
        bucket.ObserveRequest = request =>
        {
            captured = true;
            Assert.AreEqual(new Uri(endpoint, "fixture/dists/stable/InRelease").AbsoluteUri,
                request.RequestUri!.GetLeftPart(UriPartial.Path));
            Assert.AreEqual(HttpMethod.Put, request.Method);
            Assert.AreEqual("*", request.Headers.IfNoneMatch.Single().ToString());
            var authorization = request.Headers.NonValidated["Authorization"].Single();
            var credential = authorization.Split(',', 2)[0].Split('/');
            Assert.HasCount(5, credential);
            Assert.AreEqual("AWS4-HMAC-SHA256 Credential=fixture-access", credential[0]);
            Assert.AreEqual(8, credential[1].Length);
            Assert.IsTrue(credential[1].All(char.IsAsciiDigit));
            Assert.AreEqual("auto", credential[2]);
            Assert.AreEqual("s3", credential[3]);
            Assert.AreEqual("aws4_request", credential[4]);
            Assert.AreEqual("UNSIGNED-PAYLOAD",
                request.Headers.NonValidated["x-amz-content-sha256"].Single());
            Assert.AreNotEqual(true, request.Headers.TransferEncodingChunked);
            Assert.IsFalse(request.Headers.Contains("x-amz-trailer"));
            Assert.IsFalse(request.Headers.Contains("Trailer"));
            Assert.DoesNotContain("aws-chunked", request.Content!.Headers.ContentEncoding);
            Assert.AreEqual(13, request.Content.Headers.ContentLength);
        };
        using var client = bucket.CreateClient(endpoint);
        var store = new R2ObjectStore(client, ConditionalBucket.Bucket);
        using var data = new MemoryStream("first release"u8.ToArray());

        Assert.IsTrue(await store.TryPutAsync(
            ConditionalBucket.StableHead, data, null, immutable: false,
            TestContext.CancellationToken));
        Assert.IsTrue(captured);
        Assert.AreEqual("first release",
            Encoding.UTF8.GetString(bucket.Objects[ConditionalBucket.StableHead].Bytes));
    }

    [TestMethod]
    [DataRow(HttpStatusCode.NotFound, "NoSuchBucket")]
    [DataRow(HttpStatusCode.Forbidden, "AccessDenied")]
    public async Task RepositoryReadDoesNotTreatMissingBucketOrDeniedAccessAsAnEmptyRepository(
        HttpStatusCode status, string code)
    {
        using var bucket = new ConditionalBucket();
        using var client = bucket.CreateClient();
        var store = new R2ObjectStore(client, ConditionalBucket.Bucket);
        bucket.FailNextRead(status, code);
        var error = await Assert.ThrowsAsync<AmazonS3Exception>(
            () => store.GetAsync(ConditionalBucket.StableHead, TestContext.CancellationToken));
        Assert.AreEqual(status, error.StatusCode);
        Assert.AreEqual(code, error.ErrorCode);
    }
}
