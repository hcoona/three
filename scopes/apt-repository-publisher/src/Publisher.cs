using System.IO.Compression;

namespace AptRepositoryPublisher;

internal sealed class Publisher(IObjectStore store, RepositoryOptions options, DebianTools tools)
{
    private readonly string head = $"dists/{options.Suite}/InRelease";

    internal async Task<bool> PublishAsync(string archive, CancellationToken ct)
    {
        PackageEntry package = await DebianTools.DescribeAsync(archive, ct).ConfigureAwait(false);
        int retryDelay = 100;
        bool poolStaged = false;
        while (true)
        {
            ct.ThrowIfCancellationRequested();
            var catalog = new RepositoryCatalog(options);
            var (validator, previous) = await RestoreAsync(catalog, ct).ConfigureAwait(false);
            if (!catalog.Include(package))
            {
                // The authenticated catalog identifies the request even if its PUT reply was lost.
                if (!poolStaged)
                {
                    await VerifyStoredAsync(package.PoolKey, package.Sha256, ct)
                        .ConfigureAwait(false);
                }

                return false;
            }

            // A successful create or byte comparison stays valid across head retries for this DEB.
            if (!poolStaged)
            {
                using var file = File.OpenRead(archive);
                await EnsureImmutableAsync(package.PoolKey, file, package.Sha256, ct)
                    .ConfigureAwait(false);
                poolStaged = true;
            }

            var refs = new List<IndexReference>();
            foreach (string path in catalog.Paths)
            {
                byte[] plain = catalog.Encode(path);
                await StageIndexAsync(path, plain).ConfigureAwait(false);
                await StageIndexAsync(path + ".gz", RepositoryCatalog.Compress(plain))
                    .ConfigureAwait(false);
            }

            byte[] signed = await tools.SignAsync(catalog.Release(refs), ct).ConfigureAwait(false);
            using var data = new MemoryStream(signed, writable: false);
            if (await store.TryPutAsync(head, data, validator, immutable: false, ct)
                    .ConfigureAwait(false))
            {
                return true;
            }

            // The store may still apply a timed-out PUT. Every attempt compares its own base.
            retryDelay = await BackoffAsync(retryDelay, ct).ConfigureAwait(false);

            async Task StageIndexAsync(string path, byte[] bytes)
            {
                var index = new IndexReference(path, bytes.Length, DebianControl.Digest(bytes));
                refs.Add(index);
                if (previous.TryGetValue(path, out IndexReference? known) && known == index)
                {
                    return;
                }

                using var content = new MemoryStream(bytes, writable: false);
                await EnsureImmutableAsync(index.Key(options.Suite), content, index.Hash, ct)
                    .ConfigureAwait(false);
            }
        }
    }

    private async Task<(string? Validator, Dictionary<string, IndexReference> Refs)> RestoreAsync(
        RepositoryCatalog catalog, CancellationToken ct)
    {
        using var pointer = await store.GetAsync(head, ct).ConfigureAwait(false);
        if (pointer is null)
        {
            return (null, new(StringComparer.Ordinal));
        }

        using var signed = new MemoryStream();
        await pointer.Body.CopyToAsync(signed, ct).ConfigureAwait(false);
        byte[] release = await tools.VerifyAsync(signed.ToArray(), ct).ConfigureAwait(false);
        var refs = catalog.ReadManifest(release);
        foreach (string path in catalog.Paths)
        {
            byte[] plain = await ReadIndexAsync(refs[path], ct).ConfigureAwait(false);
            byte[] compressed = await ReadIndexAsync(refs[path + ".gz"], ct).ConfigureAwait(false);
            using var input = new MemoryStream(compressed, writable: false);
            using var gzip = new GZipStream(input, CompressionMode.Decompress);
            byte[] decoded = await ReadExactAsync(gzip, plain.Length, ct).ConfigureAwait(false);
            if (!plain.AsSpan().SequenceEqual(decoded))
            {
                throw new InvalidDataException($"The two index encodings disagree for {path}.");
            }

            catalog.Load(path, plain);
        }

        return (pointer.ETag, refs);
    }

    private async Task<byte[]> ReadIndexAsync(IndexReference index, CancellationToken ct)
    {
        string key = index.Key(options.Suite);
        using var value = await store.GetAsync(key, ct).ConfigureAwait(false)
            ?? throw new InvalidDataException($"Missing committed index {key}.");
        byte[] bytes = await ReadExactAsync(value.Body, index.Size, ct).ConfigureAwait(false);
        if (DebianControl.Digest(bytes) != index.Hash)
        {
            throw new InvalidDataException($"Index digest mismatch for {key}.");
        }

        return bytes;
    }

    private static async Task<byte[]> ReadExactAsync(Stream input, long size, CancellationToken ct)
    {
        byte[] bytes = new byte[checked((int)size)];
        await input.ReadExactlyAsync(bytes, ct).ConfigureAwait(false);
        if (await input.ReadAsync(new byte[1], ct).ConfigureAwait(false) != 0)
        {
            throw new InvalidDataException("Index exceeds its authenticated length.");
        }

        return bytes;
    }

    private async Task EnsureImmutableAsync(
        string key, Stream body, string hash, CancellationToken ct)
    {
        int retryDelay = 100;
        while (true)
        {
            ct.ThrowIfCancellationRequested();
            body.Position = 0;
            if (await store.TryPutAsync(key, body, null, immutable: true, ct).ConfigureAwait(false))
            {
                return;
            }

            using var existing = await store.GetAsync(key, ct).ConfigureAwait(false);
            if (existing is not null)
            {
                await CheckDigestAsync(key, existing.Body, hash, ct).ConfigureAwait(false);
                return;
            }

            retryDelay = await BackoffAsync(retryDelay, ct).ConfigureAwait(false);
        }
    }

    private static async Task<int> BackoffAsync(int delay, CancellationToken ct)
    {
        await Task.Delay(Random.Shared.Next(delay / 2, delay + 1), ct).ConfigureAwait(false);
        return Math.Min(5000, delay * 2);
    }

    private async Task VerifyStoredAsync(string key, string hash, CancellationToken ct)
    {
        using var existing = await store.GetAsync(key, ct).ConfigureAwait(false)
            ?? throw new InvalidDataException($"Missing committed package {key}.");
        await CheckDigestAsync(key, existing.Body, hash, ct).ConfigureAwait(false);
    }

    private static async Task CheckDigestAsync(
        string key, Stream bytes, string expected, CancellationToken ct)
    {
        if (await DebianControl.DigestAsync(bytes, ct).ConfigureAwait(false) != expected)
        {
            throw new InvalidDataException($"Conflicting bytes at immutable object {key}.");
        }
    }
}
