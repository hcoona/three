using System.Globalization;
using System.Net;
using System.Net.Http.Headers;
using System.Text;
using Amazon.Runtime;
using Amazon.S3;

namespace AptRepositoryPublisher.Tests;

// The real SDK serializes and signs every request. Only its network transport
// is replaced. Independent ETags make treating a package hash as a validator visible.
internal sealed class ConditionalBucket : HttpMessageHandler
{
    internal const string Bucket = "fixture";
    internal const string StableHead = "dists/stable/InRelease";
    internal static readonly Uri Endpoint = new("http://127.0.0.1/");
    private int revision;
    private readonly Dictionary<string, Stored> objects = new(StringComparer.Ordinal);
    private readonly List<Exchange> exchanges = [];
    private Func<Task>? beforeCommit;
    private (Predicate<string> Matches, WriteFault Fault)? nextWriteFault;
    private (HttpStatusCode Status, string Code)? nextReadError;
    private Func<HttpResponseMessage>? delayedWrite;

    internal enum WriteFault { None, DropBeforeWrite, LoseReplyAfterWrite, DelayWrite, Throttle }

    internal sealed record Stored(byte[] Bytes, string ETag);
    internal sealed record Exchange(string Verb, string Key,
        string? IfMatch, string? IfNoneMatch, HttpStatusCode? Status,
        string? CacheControl, string? ContentType);

    internal IReadOnlyDictionary<string, Stored> Objects => objects;
    internal IReadOnlyList<Exchange> Exchanges => exchanges;

    internal Action<HttpRequestMessage>? ObserveRequest { get; set; }
    internal Action<string, byte[]>? ObserveCommit { get; set; }
    internal Func<string, WriteFault>? PersistentWriteFault { get; set; }

    internal AmazonS3Client CreateClient(Uri? endpoint = null)
    {
        var config = R2ObjectStore.Configuration(endpoint ?? Endpoint);
        config.HttpClientFactory = new Factory(this);
        config.MaxErrorRetry = 0;
        return new AmazonS3Client(
            new BasicAWSCredentials("fixture-access", "fixture-secret"), config);
    }

    internal void InterleaveAtNextCommit(Func<Task> otherPublisher) =>
        beforeCommit = otherPublisher;

    internal void FaultNextCommit(WriteFault fault) =>
        FaultNextWrite(key => key.EndsWith("/InRelease", StringComparison.Ordinal), fault);

    internal void FaultNextWrite(Predicate<string> matches, WriteFault fault) =>
        nextWriteFault = (matches, fault);

    internal void FailNextRead(HttpStatusCode status, string code) =>
        nextReadError = (status, code);

    internal HttpStatusCode CompleteDelayedWrite()
    {
        using var response = delayedWrite?.Invoke()
            ?? throw new InvalidOperationException("No pending origin write.");
        delayedWrite = null;
        return response.StatusCode;
    }

    internal void ReplaceBytes(string key, byte[] replacement) =>
        objects[key] = new Stored(replacement, objects[key].ETag);

    protected override async Task<HttpResponseMessage> SendAsync(
        HttpRequestMessage request, CancellationToken cancellationToken)
    {
        var uri = request.RequestUri ?? throw new InvalidOperationException("S3 URI is missing.");
        const string prefix = "/" + Bucket + "/";
        var scheme = request.Headers.NonValidated.TryGetValues("Authorization", out var auth)
            ? auth.Single().Split(' ', 2)[0] : string.Empty;
        if (!uri.AbsolutePath.StartsWith(prefix, StringComparison.Ordinal)
            || scheme != "AWS4-HMAC-SHA256")
        {
            throw new InvalidOperationException(
                $"Unexpected path '{uri.AbsolutePath}' or signature scheme '{scheme}'.");
        }

        ObserveRequest?.Invoke(request);
        var key = Uri.UnescapeDataString(uri.AbsolutePath[prefix.Length..]);
        var ifMatch = request.Headers.IfMatch.SingleOrDefault()?.ToString();
        var ifNoneMatch = request.Headers.IfNoneMatch.SingleOrDefault()?.ToString();
        HttpResponseMessage? response;
        if (request.Method == HttpMethod.Get)
        {
            if (nextReadError is { } error)
            {
                nextReadError = null;
                response = Error(error.Status, error.Code);
            }
            else if (objects.TryGetValue(key, out var stored))
            {
                response = new HttpResponseMessage(HttpStatusCode.OK)
                {
                    Content = new ByteArrayContent(stored.Bytes),
                };
                response.Headers.ETag = EntityTagHeaderValue.Parse(stored.ETag);
            }
            else
            {
                response = Error(HttpStatusCode.NotFound, "NoSuchKey");
            }
        }
        else if (request.Method == HttpMethod.Put)
        {
            var bytes = await request.Content!.ReadAsByteArrayAsync(cancellationToken);
            var isHead = key.EndsWith("/InRelease", StringComparison.Ordinal);
            if (isHead && beforeCommit is { } interleave)
            {
                beforeCommit = null;
                await interleave();
            }

            var activeFault = PersistentWriteFault?.Invoke(key) ?? WriteFault.None;
            if (nextWriteFault is { } pending && pending.Matches(key))
            {
                activeFault = pending.Fault;
                nextWriteFault = null;
            }

            if (activeFault == WriteFault.DelayWrite)
            {
                delayedWrite = () => StoreIfCurrent(key, bytes, ifMatch, ifNoneMatch);
                response = Error(HttpStatusCode.ServiceUnavailable, "ServiceUnavailable");
            }
            else if (activeFault == WriteFault.Throttle)
            {
                response = Error(HttpStatusCode.TooManyRequests, "TooManyRequests");
            }
            else if (activeFault == WriteFault.DropBeforeWrite)
            {
                response = null;
            }
            else
            {
                response = StoreIfCurrent(key, bytes, ifMatch, ifNoneMatch);
                if (activeFault == WriteFault.LoseReplyAfterWrite && response.IsSuccessStatusCode)
                {
                    response.Dispose();
                    response = null;
                }
            }
        }
        else
        {
            throw new InvalidOperationException($"Unexpected S3 method {request.Method}.");
        }

        exchanges.Add(new Exchange(
            request.Method.Method, key, ifMatch, ifNoneMatch, response?.StatusCode,
            request.Headers.CacheControl?.ToString(),
            request.Content?.Headers.ContentType?.MediaType));
        if (response is null)
        {
            throw new HttpRequestException(
                "The origin connection closed without returning response headers.");
        }

        response.RequestMessage = request;
        return response;
    }

    private HttpResponseMessage StoreIfCurrent(
        string key, byte[] bytes, string? ifMatch, string? ifNoneMatch)
    {
        objects.TryGetValue(key, out var current);
        if ((ifNoneMatch == "*" && current is not null)
            || (ifMatch is not null && ifMatch != current?.ETag))
        {
            return Error(HttpStatusCode.PreconditionFailed, "PreconditionFailed");
        }

        var etag = string.Create(CultureInfo.InvariantCulture, $"\"rev-{++revision}\"");
        objects[key] = new Stored(bytes, etag);
        // Record the origin write even when the response will be lost.
        if (key.EndsWith("/InRelease", StringComparison.Ordinal))
        {
            ObserveCommit?.Invoke(key, bytes);
        }

        var response = new HttpResponseMessage(HttpStatusCode.OK);
        response.Headers.ETag = EntityTagHeaderValue.Parse(etag);
        return response;
    }

    private static HttpResponseMessage Error(HttpStatusCode status, string code) =>
        new(status)
        {
            Content = new StringContent(
                $"<Error><Code>{code}</Code><Message>{code}</Message></Error>",
                Encoding.UTF8, "application/xml"),
        };

    private sealed class Factory(ConditionalBucket handler) : HttpClientFactory
    {
        public override HttpClient CreateHttpClient(IClientConfig clientConfig) =>
            new(handler, disposeHandler: false);
        public override bool UseSDKHttpClientCaching(IClientConfig clientConfig) => false;
        public override bool DisposeHttpClientsAfterUse(IClientConfig clientConfig) => true;
    }
}
