using System.Net;
using System.Net.Http.Headers;
using Amazon.Runtime;
using Amazon.S3;
using Amazon.S3.Model;

namespace AptRepositoryPublisher;

internal sealed class StoredObject(Stream body, string etag, IDisposable owner) : IDisposable
{
    internal Stream Body { get; } = body;
    internal string ETag { get; } = etag;
    public void Dispose() => owner.Dispose();
}

internal interface IObjectStore
{
    Task<StoredObject?> GetAsync(string key, CancellationToken ct);

    // A null validator means create-only. False requires rereading the origin.
    Task<bool> TryPutAsync(
        string key, Stream body, string? validator, bool immutable, CancellationToken ct);
}

internal sealed class R2ObjectStore(IAmazonS3 client, string bucket) : IObjectStore
{
    internal static AmazonS3Config Configuration(Uri endpoint) => new()
    {
        ServiceURL = endpoint.AbsoluteUri,
        AuthenticationRegion = "auto",
        ForcePathStyle = true,
        RequestChecksumCalculation = RequestChecksumCalculation.WHEN_REQUIRED,
        ResponseChecksumValidation = ResponseChecksumValidation.WHEN_REQUIRED,
    };

    internal static AmazonS3Client CreateClient(Uri endpoint, AWSCredentials credentials) =>
        new(credentials, Configuration(endpoint));

    public async Task<StoredObject?> GetAsync(string key, CancellationToken ct)
    {
        try
        {
            var response = await client.GetObjectAsync(bucket, key, ct).ConfigureAwait(false);
            if (!EntityTagHeaderValue.TryParse(response.ETag, out var tag)
                || tag.IsWeak || tag.Tag == "*")
            {
                response.Dispose();
                throw new InvalidDataException($"Expected a strong object validator for {key}.");
            }

            return new StoredObject(response.ResponseStream, response.ETag, response);
        }
        catch (AmazonS3Exception ex) when (ex.StatusCode == HttpStatusCode.NotFound &&
                                           ex.ErrorCode is "NoSuchKey" or "NotFound" or "404")
        {
            return null;
        }
    }

    public async Task<bool> TryPutAsync(
        string key, Stream body, string? validator, bool immutable, CancellationToken ct)
    {
        var request = new PutObjectRequest
        {
            BucketName = bucket,
            Key = key,
            InputStream = body,
            AutoCloseStream = false,
            UseChunkEncoding = false,
            DisablePayloadSigning = client.Config.ServiceURL.StartsWith(
                "https://", StringComparison.OrdinalIgnoreCase),
            DisableDefaultChecksumValidation = true,
            IfMatch = validator,
            IfNoneMatch = validator is null ? "*" : null,
            ContentType = key.EndsWith(".deb", StringComparison.Ordinal)
                ? "application/vnd.debian.binary-package"
                : immutable ? "application/octet-stream" : "text/plain",
        };
        request.Headers.CacheControl = immutable
            ? "public, max-age=31536000, immutable" : "no-store";
        try
        {
            await client.PutObjectAsync(request, ct).ConfigureAwait(false);
            return true;
        }
        catch (AmazonServiceException ex) when (ex.StatusCode is HttpStatusCode.PreconditionFailed
            or HttpStatusCode.Conflict or HttpStatusCode.RequestTimeout
            or HttpStatusCode.TooManyRequests or HttpStatusCode.InternalServerError
            or HttpStatusCode.BadGateway
            or HttpStatusCode.ServiceUnavailable or HttpStatusCode.GatewayTimeout ||
            (ex.StatusCode == 0 && ex.InnerException is HttpRequestException or IOException))
        {
            return false;
        }
        catch (HttpRequestException)
        {
            return false;
        }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested)
        {
            return false;
        }
    }
}
