using System.Globalization;
using System.IO.Compression;
using System.Net;
using System.Security.Cryptography;
using System.Text;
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
        string file = $"{R2AptRepository.Package}_{nativeVersion}_amd64.deb";
        return new("apt", Output, "deb-amd64", file, nativeVersion, "packages/" + file, 0, "");
    }
}

internal static class R2AptRepository
{
    internal const string Package = "cf-ddns-updater";
    internal const string IndexCheck = "apt-index";
    internal static readonly Uri PublicRoot = new("https://apt.shuaizhang.cc/");
    internal static readonly AptSuite[] Suites =
        [new("debian", "trixie"), new("ubuntu", "noble"), new("ubuntu", "resolute")];
}

// Reads the signed pointer and immutable By-Hash index actually consumed by APT.
// The caller supplies a keyring already bound to the reviewed release request.
internal sealed class R2AptObservation(HttpClient client, Uri root, string keyring,
    Func<NativeCommand, CancellationToken, Task<NativeCommandResult>>? verify = null)
{
    private const int MetadataLimit = 16 * 1024 * 1024;
    private static readonly Encoding Utf8 = new UTF8Encoding(false, true);

    internal async Task<ReleaseObservationResult> ObserveAsync(ReleaseSubject subject,
        ReleaseFile[] originals, CancellationToken token)
    {
        if (!Path.IsPathFullyQualified(keyring) || !File.Exists(keyring))
            throw new InvalidDataException("A reviewed APT public keyring is required.");
        var reads = new List<DestinationRead>();
        var files = new List<ReleaseFileObservation>();
        foreach (ReleaseFile file in originals)
        {
            AptSuite suite = R2AptRepository.Suites.Single(s => s.Output == file.Output);
            using var timeout = CancellationTokenSource.CreateLinkedTokenSource(token);
            timeout.CancelAfter(TimeSpan.FromSeconds(30));
            try
            {
                files.Add(await ReadAsync(suite, file, reads, timeout.Token));
            }
            catch (Exception ex) when (ex is HttpRequestException or IOException or
                InvalidDataException or DecoderFallbackException or
                OperationCanceledException && !token.IsCancellationRequested)
            {
                reads.Add(new(file.Output, null, "Could not verify the public APT data."));
                files.Add(Observation(file, ReleaseFileState.Unknown));
            }
        }

        string check = R2AptRepository.IndexCheck;
        return new(new(subject, [.. files], [check],
            [new(check, files.Any(file => file.State == ReleaseFileState.Unknown)
                ? ReleaseCheckStatus.Failed : ReleaseCheckStatus.Passed)]), [.. reads]);
    }

    private async Task<ReleaseFileObservation> ReadAsync(AptSuite suite, ReleaseFile file,
        List<DestinationRead> reads, CancellationToken token)
    {
        using var pointer = new HttpRequestMessage(HttpMethod.Get,
            new Uri(root, $"dists/{suite.Codename}/InRelease"));
        pointer.Headers.CacheControl = new() { NoCache = true };
        using HttpResponseMessage response = await client.SendAsync(pointer,
            HttpCompletionOption.ResponseHeadersRead, token);
        reads.Add(new(file.Output, (int)response.StatusCode, "Public signed APT release."));
        if (response.StatusCode == HttpStatusCode.NotFound)
            return Observation(file, ReleaseFileState.Absent);
        if (response.StatusCode != HttpStatusCode.OK)
            return Observation(file, ReleaseFileState.Unknown);
        await using Stream stream = await response.Content.ReadAsStreamAsync(token);
        byte[] signed = await RegistryBody.LimitedAsync(stream,
            response.Content.Headers.ContentLength, MetadataLimit, token);
        string manifest = await VerifyAsync(signed, token);
        string digest = IndexDigest(manifest, suite.Codename, "Packages", out long expectedSize);
        string gzipDigest = IndexDigest(manifest, suite.Codename, "Packages.gz", out long gzipSize);
        byte[] bytes = await ReadIndexAsync(suite, file, digest, expectedSize, reads, token);
        byte[] compressed = await ReadIndexAsync(suite, file, gzipDigest, gzipSize, reads, token);
        await VerifyGzipAsync(compressed, bytes, token);

        Dictionary<string, string>[] entries = [.. ReadIndex(Utf8.GetString(bytes)).Where(entry =>
            entry["Package"] == R2AptRepository.Package && entry["Version"] == file.Version)];
        if (entries.Length == 0) return Observation(file, ReleaseFileState.Absent);
        if (entries is not [var entry] || entry["Architecture"] != "amd64")
            return Observation(file, ReleaseFileState.Conflict);
        if (!entry.TryGetValue("Size", out string? rawSize) ||
            !long.TryParse(rawSize, NumberStyles.None, CultureInfo.InvariantCulture,
                out long size) ||
            !entry.TryGetValue("SHA256", out string? checksum))
            throw new InvalidDataException("Missing APT package size or digest.");
        if (size != file.Size || !checksum.Equals(file.Sha256, StringComparison.OrdinalIgnoreCase))
            return Observation(file, ReleaseFileState.Conflict);
        if (!entry.TryGetValue("Filename", out string? path) ||
            !path.StartsWith("pool/", StringComparison.Ordinal) ||
            !Uri.TryCreate(root, path, out Uri? blob) || blob.Authority != root.Authority ||
            blob.Scheme != root.Scheme || blob.Query.Length != 0 || blob.Fragment.Length != 0 ||
            !blob.AbsolutePath.StartsWith(root.AbsolutePath + "pool/", StringComparison.Ordinal))
            throw new InvalidDataException("Invalid APT package filename.");
        using HttpResponseMessage download = await client.GetAsync(blob,
            HttpCompletionOption.ResponseHeadersRead, token);
        reads.Add(new(file.Output, (int)download.StatusCode, "Public APT package bytes."));
        download.EnsureSuccessStatusCode();
        await using Stream body = await download.Content.ReadAsStreamAsync(token);
        RegistryOriginalBytes served = await RegistryBody.OriginalAsync(body,
            download.Content.Headers.ContentLength, file.Size, retain: false, token);
        return served.Size == file.Size && served.Sha256 == file.Sha256
            ? new(file.Output, file.Name, file.Version, ReleaseFileState.Exact,
                served.Size, served.Sha256)
            : Observation(file, ReleaseFileState.Conflict);
    }

    private async Task<byte[]> ReadIndexAsync(AptSuite suite, ReleaseFile file, string digest,
        long expectedSize, List<DestinationRead> reads, CancellationToken token)
    {
        using HttpResponseMessage index = await client.GetAsync(new Uri(root,
            $"dists/{suite.Codename}/main/binary-amd64/by-hash/SHA256/{digest}"),
            HttpCompletionOption.ResponseHeadersRead, token);
        reads.Add(new(file.Output, (int)index.StatusCode, "Public APT By-Hash index."));
        index.EnsureSuccessStatusCode();
        await using Stream stream = await index.Content.ReadAsStreamAsync(token);
        byte[] bytes = await RegistryBody.LimitedAsync(stream,
            index.Content.Headers.ContentLength, MetadataLimit, token);
        if (bytes.LongLength != expectedSize ||
            !Convert.ToHexStringLower(SHA256.HashData(bytes))
                .Equals(digest, StringComparison.Ordinal))
            throw new InvalidDataException("APT index does not match its signed digest.");
        return bytes;
    }

    private static async Task VerifyGzipAsync(byte[] compressed, byte[] expected,
        CancellationToken token)
    {
        using var input = new MemoryStream(compressed, writable: false);
        await using var gzip = new GZipStream(input, CompressionMode.Decompress);
        byte[] plain = await RegistryBody.LimitedAsync(gzip, null, expected.Length, token);
        if (!plain.AsSpan().SequenceEqual(expected))
            throw new InvalidDataException("APT compressed and plain indexes differ.");

        // GZipStream can return all bytes even when the gzip trailer is truncated.
        // Validate the complete member and trailer after bounding expansion above.
        var workspace = Directory.CreateTempSubdirectory("r2-apt-gzip-");
        try
        {
            string path = Path.Combine(workspace.FullName, "Packages.gz");
            await File.WriteAllBytesAsync(path, compressed, token);
            NativeCommandResult result = await NativeProcess.ExecuteAsync(new("/usr/bin/gzip",
                workspace.FullName, ["--test", "--", path], 30, InheritEnvironment: false), token);
            token.ThrowIfCancellationRequested();
            if (!result.Succeeded)
                throw new InvalidDataException("Invalid compressed APT index.");
        }
        finally
        {
            workspace.Delete(recursive: true);
        }
    }

    private async Task<string> VerifyAsync(byte[] signed, CancellationToken token)
    {
        if (!signed.AsSpan().StartsWith("-----BEGIN PGP SIGNED MESSAGE-----"u8))
            throw new InvalidDataException("Expected a clear-signed APT release.");
        var workspace = Directory.CreateTempSubdirectory("r2-apt-observe-");
        try
        {
            string input = Path.Combine(workspace.FullName, "InRelease");
            await File.WriteAllBytesAsync(input, signed, token);
            NativeCommandResult result = await (verify ?? NativeProcess.ExecuteAsync)(
                new("/usr/bin/gpgv", workspace.FullName,
                    ["--keyring", keyring, "--output", "-", "--", input], 30,
                    InheritEnvironment: false), token);
            token.ThrowIfCancellationRequested();
            if (!result.Succeeded)
                throw new InvalidDataException("APT release signature verification failed.");
            return result.Stdout;
        }
        finally
        {
            workspace.Delete(recursive: true);
        }
    }

    private static string IndexDigest(string release, string suite, string name, out long size)
    {
        string[] lines = release.Split('\n');
        if (lines.Count(line => line == "Suite: " + suite) != 1 ||
            lines.Count(line => line == "Codename: " + suite) != 1 ||
            lines.Count(line => line == "Acquire-By-Hash: yes") != 1 ||
            lines.Count(line => line == "SHA256:") != 1)
            throw new InvalidDataException("Unexpected signed APT release layout.");
        int position = Array.IndexOf(lines, "SHA256:") + 1;
        string[][] entries = [.. lines.Skip(position).TakeWhile(line => line.StartsWith(' '))
            .Select(line => line.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries))
            .Where(parts => parts.Length == 3 && parts[2] == "main/binary-amd64/" + name)];
        if (entries is not [var entry] || entry[0].Length != 64 ||
            !entry[0].All(char.IsAsciiHexDigit) ||
            !long.TryParse(entry[1], NumberStyles.None, CultureInfo.InvariantCulture, out size) ||
            size > MetadataLimit)
            throw new InvalidDataException("Invalid signed APT index reference.");
        return entry[0].ToLowerInvariant();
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
