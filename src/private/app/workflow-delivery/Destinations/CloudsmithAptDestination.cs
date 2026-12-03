using System.Diagnostics;
using System.Globalization;
using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using WorkflowDelivery.Core;
using WorkflowDelivery.Platform;
using WorkflowDelivery.Release;

namespace WorkflowDelivery.Destinations;

internal sealed record AptSuite(string Distribution, string Codename)
{
    internal string Output => Distribution + "-" + Codename;
    internal string Coordinate => Distribution + "/" + Codename;

    internal ReleaseFile Package(string version)
    {
        string nativeVersion = version.Replace('-', '~') + "-1+" + Codename;
        string file = $"{CloudsmithAptRepository.Package}_{nativeVersion}_amd64.deb";
        return new("apt", Output, "deb-amd64", file, nativeVersion, "packages/" + file, 0, "");
    }
}

internal static class CloudsmithAptRepository
{
    internal const string Repository = "hcoona/one";
    internal const string Package = "cf-ddns-updater";
    internal const string IndexCheck = "apt-index";
    internal static readonly AptSuite[] Suites =
        [new("debian", "trixie"), new("ubuntu", "noble"), new("ubuntu", "resolute")];
}

internal sealed class CloudsmithAptObservation(HttpClient client)
{
    private const int IndexLimit = 16 * 1024 * 1024;
    private static readonly Encoding IndexEncoding = new UTF8Encoding(false, true);

    internal async Task<ReleaseObservationResult> ObserveAsync(ReleaseSubject subject,
        ReleaseFile[] originals, CancellationToken token)
    {
        var reads = new List<DestinationRead>();
        var files = new List<ReleaseFileObservation>();
        foreach (ReleaseFile file in originals)
        {
            AptSuite suite = CloudsmithAptRepository.Suites.Single(s => s.Output == file.Output);
            var root = new Uri($"https://dl.cloudsmith.io/public/" +
                $"{CloudsmithAptRepository.Repository}/deb/{suite.Distribution}/");
            using var timeout = CancellationTokenSource.CreateLinkedTokenSource(token);
            timeout.CancelAfter(TimeSpan.FromSeconds(30));
            try
            {
                files.Add(await ReadAsync(root, suite, file, reads, timeout.Token));
            }
            catch (Exception ex) when (ex is HttpRequestException or IOException or
                InvalidDataException or DecoderFallbackException or
                OperationCanceledException && !token.IsCancellationRequested)
            {
                reads.Add(new(file.Output, null, "Could not verify the public APT data."));
                files.Add(Observation(file, ReleaseFileState.Unknown));
            }
        }
        string check = CloudsmithAptRepository.IndexCheck;
        return new(new(subject, [.. files], [check],
            [new(check, files.Any(file => file.State == ReleaseFileState.Unknown)
                ? ReleaseCheckStatus.Failed : ReleaseCheckStatus.Passed)]), [.. reads]);
    }

    private async Task<ReleaseFileObservation> ReadAsync(Uri root, AptSuite suite, ReleaseFile file,
        List<DestinationRead> reads, CancellationToken token)
    {
        using var index = new HttpRequestMessage(HttpMethod.Get,
            new Uri(root, $"dists/{suite.Codename}/main/binary-amd64/Packages"));
        index.Headers.CacheControl = new() { NoCache = true };
        using HttpResponseMessage indexed = await client.SendAsync(index,
            HttpCompletionOption.ResponseHeadersRead, token);
        reads.Add(new(file.Output, (int)indexed.StatusCode, "Public APT package index."));
        if (indexed.StatusCode != System.Net.HttpStatusCode.OK)
            return Observation(file, ReleaseFileState.Unknown);
        await using Stream indexStream = await indexed.Content.ReadAsStreamAsync(token);
        string indexText = IndexEncoding.GetString(await RegistryBody.LimitedAsync(indexStream,
            indexed.Content.Headers.ContentLength, IndexLimit, token));
        Dictionary<string, string>[] entries = [.. ReadIndex(indexText).Where(entry =>
            entry["Package"] == CloudsmithAptRepository.Package &&
            entry["Version"] == file.Version)];
        if (entries.Length == 0) return Observation(file, ReleaseFileState.Absent);
        if (entries is not [var entry] || entry["Architecture"] != "amd64")
            return Observation(file, ReleaseFileState.Conflict);
        if (!entry.TryGetValue("Size", out string? bytes) ||
            !long.TryParse(bytes, NumberStyles.None, CultureInfo.InvariantCulture, out long size) ||
            !entry.TryGetValue("SHA256", out string? checksum))
            throw new InvalidDataException("Missing APT package size or digest.");
        if (size != file.Size || !checksum.Equals(file.Sha256, StringComparison.OrdinalIgnoreCase))
            return Observation(file, ReleaseFileState.Conflict);
        if (!entry.TryGetValue("Filename", out string? relative) ||
            !relative.StartsWith("pool/", StringComparison.Ordinal) ||
            !Uri.TryCreate(root, relative, out Uri? blob) || blob.Authority != root.Authority ||
            blob.Scheme != root.Scheme || blob.Query.Length != 0 || blob.Fragment.Length != 0 ||
            !blob.AbsolutePath.StartsWith(root.AbsolutePath + "pool/", StringComparison.Ordinal))
            throw new InvalidDataException("Invalid APT package filename.");
        using HttpResponseMessage download = await client.GetAsync(blob,
            HttpCompletionOption.ResponseHeadersRead, token);
        reads.Add(new(file.Output, (int)download.StatusCode, "Public APT package bytes."));
        if (download.StatusCode != System.Net.HttpStatusCode.OK)
            return Observation(file, ReleaseFileState.Unknown);
        if (download.Content.Headers.ContentLength is { } length && length != file.Size)
            return Observation(file, ReleaseFileState.Conflict);
        await using Stream stream = await download.Content.ReadAsStreamAsync(token);
        RegistryOriginalBytes served = await RegistryBody.OriginalAsync(stream,
            download.Content.Headers.ContentLength, file.Size, retain: false, token);
        return served.Size == file.Size && served.Sha256 == file.Sha256
            ? new(file.Output, file.Name, file.Version, ReleaseFileState.Exact,
                served.Size, served.Sha256)
            : Observation(file, ReleaseFileState.Conflict);
    }

    private static IEnumerable<Dictionary<string, string>> ReadIndex(string text)
    {
        using var reader = new StringReader(text);
        var entry = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        while (reader.ReadLine() is { } line)
        {
            if (line.Length == 0)
            {
                if (entry.Count == 0) continue;
                yield return Validate(entry);
                entry = new(StringComparer.OrdinalIgnoreCase);
            }
            else if (!char.IsWhiteSpace(line[0]))
            {
                int split = line.IndexOf(':');
                if (split <= 0 || !entry.TryAdd(line[..split], line[(split + 1)..].Trim()))
                    throw new InvalidDataException("Malformed APT package index.");
            }
            else if (entry.Count == 0)
                throw new InvalidDataException("Unexpected continuation in the APT package index.");
        }
        if (entry.Count != 0) yield return Validate(entry);

        static Dictionary<string, string> Validate(Dictionary<string, string> entry) =>
            entry.ContainsKey("Package") && entry.ContainsKey("Version") &&
                entry.ContainsKey("Architecture") ? entry :
                throw new InvalidDataException("Incomplete APT package index entry.");
    }

    private static ReleaseFileObservation Observation(ReleaseFile file, ReleaseFileState state) =>
        new(file.Output, file.Name, file.Version, state, null, null);
}

internal sealed class CloudsmithAptPublication(HttpClient client, Func<string, string?> environment)
{
    private const string Api = "https://api.cloudsmith.io";
    private const string Audience = "cloudsmith";
    private const int MetadataLimit = 64 * 1024;
    private string? credential;

    internal async Task CheckIdentityAsync(CancellationToken token)
    {
        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(token);
        timeout.CancelAfter(TimeSpan.FromSeconds(60));
        string expected = Required("CLOUDSMITH_SERVICE_SLUG");
        using HttpRequestMessage request = Request(HttpMethod.Get, Api + "/v1/user/self/",
            await CredentialAsync(timeout.Token));
        using HttpResponseMessage response = await client.SendAsync(request,
            HttpCompletionOption.ResponseHeadersRead, timeout.Token);
        using JsonDocument identity = await ReadJsonAsync(response, timeout.Token);
        if (!identity.RootElement.GetProperty("authenticated").GetBoolean() ||
            identity.RootElement.GetProperty("slug").GetString() != expected)
            throw new InvalidDataException("Cloudsmith returned a different publisher identity.");
    }

    internal async Task<ReleaseWriteStep> PublishAsync(ReleaseFile file, string originals,
        CancellationToken token)
    {
        long start = Stopwatch.GetTimestamp();
        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(token);
        timeout.CancelAfter(TimeSpan.FromMinutes(2));
        var stage = CloudsmithAptWriteStage.Exchange;
        try
        {
            string bearer = await CredentialAsync(timeout.Token);
            AptSuite suite = CloudsmithAptRepository.Suites.Single(s => s.Output == file.Output);
            string path = OwnedPath.ResolveWithin(originals, file.Path,
                "APT originals directory must be absolute.", "APT original leaves its root.");
            await using FileStream artifact = File.OpenRead(path);
            // Cloudsmith requires MD5 for file reservation. Release identity uses SHA-256.
#pragma warning disable CA5351
            string md5 = Convert.ToHexStringLower(await MD5.HashDataAsync(artifact, timeout.Token));
#pragma warning restore CA5351
            artifact.Position = 0;
            stage = CloudsmithAptWriteStage.Reserve;
            using var reserve = Request(HttpMethod.Post,
                $"{Api}/v1/files/{CloudsmithAptRepository.Repository}/", bearer,
                new JsonObject
                {
                    ["filename"] = file.Name,
                    ["md5_checksum"] = md5,
                    ["method"] = "post",
                });
            using HttpResponseMessage reservationResponse = await client.SendAsync(reserve,
                HttpCompletionOption.ResponseHeadersRead, timeout.Token);
            using JsonDocument reservation = await ReadJsonAsync(reservationResponse,
                timeout.Token);
            string upload = RequiredString(reservation.RootElement, "upload_url");
            if (!Uri.TryCreate(upload, UriKind.Absolute, out Uri? url) || url.Scheme != "https" ||
                url.UserInfo.Length != 0 || !url.IsDefaultPort ||
                !url.IdnHost.EndsWith(".amazonaws.com", StringComparison.Ordinal))
                throw new InvalidDataException("Unsupported Cloudsmith file storage endpoint.");
            stage = CloudsmithAptWriteStage.Upload;
            using var body = new MultipartFormDataContent();
            foreach (JsonProperty field in reservation.RootElement.GetProperty("upload_fields")
                .EnumerateObject())
            {
                string value = field.Value.GetString() ??
                    throw new InvalidDataException("Invalid Cloudsmith upload field.");
                body.Add(new StringContent(value), field.Name);
            }
            body.Add(new StreamContent(artifact), "file", file.Name);
            using var uploadRequest = new HttpRequestMessage(HttpMethod.Post, url)
            {
                Content = body,
            };
            using HttpResponseMessage uploaded = await client.SendAsync(uploadRequest,
                HttpCompletionOption.ResponseHeadersRead, timeout.Token);
            uploaded.EnsureSuccessStatusCode();
            using var create = Request(HttpMethod.Post,
                $"{Api}/v1/packages/{CloudsmithAptRepository.Repository}/upload/deb/", bearer,
                new JsonObject
                {
                    ["package_file"] = RequiredString(reservation.RootElement, "identifier"),
                    ["distribution"] = suite.Coordinate,
                    ["component"] = "main",
                    ["republish"] = false,
                });
            stage = CloudsmithAptWriteStage.Create;
            using HttpResponseMessage response = await client.SendAsync(create,
                HttpCompletionOption.ResponseHeadersRead, timeout.Token);
            return Result((int)response.StatusCode);
        }
        catch (Exception ex) when (ex is HttpRequestException or IOException or
            InvalidDataException or JsonException or
            KeyNotFoundException or InvalidOperationException or OperationCanceledException)
        {
            return Result((int?)(ex as HttpRequestException)?.StatusCode,
                token.IsCancellationRequested);
        }

        ReleaseWriteStep Result(int? status, bool cancelled = false) =>
            ReleaseWriteStep.FromCloudsmithApt(file.Output, new(stage, status, cancelled,
                Stopwatch.GetElapsedTime(start).TotalSeconds));
    }

    private async Task<string> CredentialAsync(CancellationToken token)
    {
        if (credential is not null) return credential;
        string requested = Required("ACTIONS_ID_TOKEN_REQUEST_URL");
        if (!Uri.TryCreate(requested, UriKind.Absolute, out Uri? url) || url.Scheme != "https" ||
            !url.IsDefaultPort || url.UserInfo.Length != 0 ||
            !url.IdnHost.EndsWith(".actions.githubusercontent.com", StringComparison.Ordinal))
            throw new InvalidDataException("Unsupported GitHub Actions OIDC endpoint.");
        var audience = new UriBuilder(url)
        {
            Query = url.Query.TrimStart('?') + "&audience=" + Audience,
        };
        using var github = new HttpRequestMessage(HttpMethod.Get, audience.Uri);
        github.Headers.Authorization = new("Bearer", Required("ACTIONS_ID_TOKEN_REQUEST_TOKEN"));
        github.Headers.Accept.ParseAdd("application/json; api-version=2.0");
        using HttpResponseMessage jwtResponse = await client.SendAsync(github,
            HttpCompletionOption.ResponseHeadersRead, token);
        using JsonDocument jwt = await ReadJsonAsync(jwtResponse, token);
        using var exchange = Request(HttpMethod.Post, Api + "/openid/hcoona/", null,
            new JsonObject
            {
                ["service_slug"] = Required("CLOUDSMITH_SERVICE_SLUG"),
                ["oidc_token"] = RequiredString(jwt.RootElement, "value"),
            });
        using HttpResponseMessage tokenResponse = await client.SendAsync(exchange,
            HttpCompletionOption.ResponseHeadersRead, token);
        using JsonDocument issued = await ReadJsonAsync(tokenResponse, token);
        return credential = RequiredString(issued.RootElement, "token");
    }

    private static HttpRequestMessage Request(HttpMethod method, string url, string? bearer,
        JsonObject? payload = null)
    {
        var request = new HttpRequestMessage(method, url);
        if (bearer is not null) request.Headers.Add("X-Api-Key", "Bearer " + bearer);
        if (payload is not null)
            request.Content = new StringContent(payload.ToJsonString(),
                Encoding.UTF8, new MediaTypeHeaderValue("application/json"));
        return request;
    }

    private static async Task<JsonDocument> ReadJsonAsync(HttpResponseMessage response,
        CancellationToken token)
    {
        response.EnsureSuccessStatusCode();
        await using Stream stream = await response.Content.ReadAsStreamAsync(token);
        byte[] metadata = await RegistryBody.LimitedAsync(stream,
            response.Content.Headers.ContentLength, MetadataLimit, token);
        return JsonDocument.Parse(metadata);
    }

    private string Required(string name) => environment(name) is { Length: > 0 } value ? value :
        throw new InvalidDataException("Missing Cloudsmith workflow setting: " + name);

    private static string RequiredString(JsonElement json, string name) =>
        json.TryGetProperty(name, out JsonElement value) &&
        value.ValueKind == JsonValueKind.String &&
        value.GetString() is { Length: > 0 } text ? text :
        throw new InvalidDataException("Incomplete Cloudsmith response.");
}
