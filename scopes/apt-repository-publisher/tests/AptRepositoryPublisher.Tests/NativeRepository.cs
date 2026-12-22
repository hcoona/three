using System.Diagnostics;
using System.Globalization;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text;

namespace AptRepositoryPublisher.Tests;

internal sealed class NativeRepository : IAsyncDisposable
{
    private readonly DirectoryInfo directory = Directory.CreateTempSubdirectory("apt-repo-");
    private readonly string? previousHome = Environment.GetEnvironmentVariable("GNUPGHOME");
    private readonly string? previousPassphrase =
        Environment.GetEnvironmentVariable("APT_SIGNING_PASSPHRASE");
    private readonly CancellationToken cancellationToken;
    private string fingerprint = string.Empty;

    private NativeRepository(CancellationToken cancellationToken) =>
        this.cancellationToken = cancellationToken;

    internal ConditionalBucket Bucket { get; } = new();
    internal string Root => directory.FullName;
    internal string Keyring => Path.Combine(Root, "trusted.gpg");
    private string GpgHome => Path.Combine(Root, "gnupg");

    internal static async Task<NativeRepository> CreateAsync(CancellationToken cancellationToken)
    {
        var repository = new NativeRepository(cancellationToken);
        try
        {
            var home = Directory.CreateDirectory(repository.GpgHome);
            if (!OperatingSystem.IsWindows())
            {
                File.SetUnixFileMode(home.FullName,
                    UnixFileMode.UserRead | UnixFileMode.UserWrite | UnixFileMode.UserExecute);
            }

            Environment.SetEnvironmentVariable("GNUPGHOME", home.FullName);
            Environment.SetEnvironmentVariable("APT_SIGNING_PASSPHRASE", null);
            await RunAsync("gpg",
                [
                    "--no-options", "--batch", "--pinentry-mode", "loopback", "--passphrase", "",
                    "--quick-generate-key", "APT Fixture <fixture@example.invalid>",
                    "rsa2048", "sign", "0",
                ],
                cancellationToken);
            var keys = await RunAsync("gpg",
                ["--batch", "--with-colons", "--list-secret-keys"], cancellationToken);
            repository.fingerprint = keys.Split('\n')
                .First(line => line.StartsWith("fpr:", StringComparison.Ordinal)).Split(':')[9];
            await RunAsync("gpg",
                ["--batch", "--output", repository.Keyring, "--export", repository.fingerprint],
                cancellationToken);
            return repository;
        }
        catch
        {
            await repository.DisposeAsync();
            throw;
        }
    }

    internal async Task<string> MakeDebAsync(
        string name, string version, string arch, string payload, string? depends = null,
        string extraFields = "")
    {
        var folder = Directory.CreateTempSubdirectory("apt-deb-");
        try
        {
            var control = Directory.CreateDirectory(Path.Combine(folder.FullName, "DEBIAN"));
            var data = Directory.CreateDirectory(
                Path.Combine(folder.FullName, "usr", "share", name));
            await File.WriteAllTextAsync(
                Path.Combine(data.FullName, "marker"), payload, cancellationToken);
            var dependencies = depends is null ? string.Empty : $"Depends: {depends}\n";
            await File.WriteAllTextAsync(Path.Combine(control.FullName, "control"),
                $"Package: {name}\nVersion: {version}\nArchitecture: {arch}\n"
                + "Maintainer: Fixture <fixture@example.invalid>\n"
                + $"{dependencies}{extraFields}Description: test payload\n detail line\n",
                cancellationToken);
            var destination = Path.Combine(Root, folder.Name + ".deb");
            await RunAsync("dpkg-deb",
                ["--build", "--root-owner-group", folder.FullName, destination],
                cancellationToken);
            return destination;
        }
        finally
        {
            folder.Delete(recursive: true);
        }
    }

    internal Task<int> PublishAsync(string file, string suite = "stable", string component = "main",
        CancellationToken? token = null, string architectures = "amd64,arm64") =>
        PublishAsync([file], suite, component, token, architectures);

    internal async Task<int> PublishAsync(
        string[] files, string suite = "stable", string component = "main",
        CancellationToken? token = null, string architectures = "amd64,arm64",
        string? signingKey = null, string? timeoutSeconds = null)
    {
        using var client = Bucket.CreateClient();
        var store = new R2ObjectStore(client, ConditionalBucket.Bucket);
        var args = Arguments(files, Keyring, signingKey ?? fingerprint, suite, component,
            architectures, timeoutSeconds);
        return await Program.PublishAsync(args, store, token ?? cancellationToken);
    }

    internal static string[] Arguments(string[] files, string keyring, string signingKey,
        string suite = "stable", string component = "main", string architectures = "amd64,arm64",
        string? timeoutSeconds = null)
    {
        string[] timeout = timeoutSeconds is null ? [] : ["--timeout-seconds", timeoutSeconds];
        return ["publish", "--endpoint", ConditionalBucket.Endpoint.AbsoluteUri,
            "--bucket", ConditionalBucket.Bucket, "--suite", suite, "--components", "main,contrib",
            "--component", component, "--architectures", architectures,
            "--signing-key", signingKey, "--keyring", keyring, .. timeout, "--", .. files];
    }

    internal byte[] Head(string suite = "stable") =>
        Bucket.Objects[$"dists/{suite}/InRelease"].Bytes;

    internal async Task<Dictionary<string, List<Dictionary<string, string>>>> VerifyViewAsync(
        byte[] inRelease, string suite = "stable",
        IReadOnlyDictionary<string, ConditionalBucket.Stored>? snapshot = null)
    {
        var objects = snapshot ?? Bucket.Objects;
        var signedFile = Path.Combine(Root, "check.InRelease");
        await File.WriteAllBytesAsync(signedFile, inRelease, cancellationToken);
        var text = await RunAsync("gpgv",
            ["--keyring", Keyring, "--output", "-", signedFile], cancellationToken);
        var lines = text.Split('\n');
        Assert.Contains("Acquire-By-Hash: yes", lines);
        var shaStart = Array.IndexOf(lines, "SHA256:");
        Assert.IsGreaterThanOrEqualTo(0, shaStart);
        Dictionary<string, byte[]> indexed = new(StringComparer.Ordinal);
        foreach (var line in lines.Skip(shaStart + 1).TakeWhile(line => line.StartsWith(' ')))
        {
            var parts = line.Split(' ', StringSplitOptions.RemoveEmptyEntries);
            Assert.HasCount(3, parts);
            var name = parts[2];
            var slot = name[..name.LastIndexOf('/')];
            var bytes = objects[$"dists/{suite}/{slot}/by-hash/SHA256/{parts[0]}"].Bytes;
            Assert.AreEqual(long.Parse(parts[1], CultureInfo.InvariantCulture),
                bytes.LongLength, name);
            Assert.AreEqual(parts[0], Hash(bytes), name);
            indexed.Add(name, bytes);
        }

        Dictionary<string, List<Dictionary<string, string>>> result = new(StringComparer.Ordinal);
        foreach (var component in new[] { "main", "contrib" })
        {
            foreach (var arch in new[] { "amd64", "arm64" })
            {
                var path = $"{component}/binary-{arch}/Packages";
                var plain = indexed[path];
                using var compressed = new MemoryStream(indexed[path + ".gz"]);
                using var gzip = new GZipStream(compressed, CompressionMode.Decompress);
                using var uncompressed = new MemoryStream();
                await gzip.CopyToAsync(uncompressed, cancellationToken);
                CollectionAssert.AreEqual(plain, uncompressed.ToArray(), path);
                var packages = new List<Dictionary<string, string>>();
                foreach (var stanza in Encoding.UTF8.GetString(plain).Trim()
                    .Split("\n\n", StringSplitOptions.RemoveEmptyEntries))
                {
                    var fields = stanza.Split('\n').Where(line => !char.IsWhiteSpace(line[0]))
                        .Select(line => line.Split(':', 2))
                        .ToDictionary(pair => pair[0], pair => pair[1].Trim(),
                            StringComparer.Ordinal);
                    var archive = objects[fields["Filename"]].Bytes;
                    Assert.AreEqual(fields["SHA256"], Hash(archive), fields["Filename"]);
                    Assert.AreEqual(long.Parse(fields["Size"], CultureInfo.InvariantCulture),
                        archive.LongLength);
                    packages.Add(fields);
                }

                result.Add(path, packages);
            }
        }

        Assert.HasCount(8, indexed);
        return result;
    }

    internal void Export(string path)
    {
        foreach (var (key, stored) in Bucket.Objects)
        {
            var destination = Path.Combine(path, key);
            Directory.CreateDirectory(Path.GetDirectoryName(destination)!);
            File.WriteAllBytes(destination, stored.Bytes);
        }
    }

    internal static string Hash(byte[] bytes) => Convert.ToHexStringLower(SHA256.HashData(bytes));

    internal static async Task<string> RunAsync(
        string file, string[] args, CancellationToken cancellationToken,
        IReadOnlyDictionary<string, string>? environment = null)
    {
        var start = new ProcessStartInfo(file)
        {
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            UseShellExecute = false,
        };
        foreach (var argument in args)
        {
            start.ArgumentList.Add(argument);
        }

        start.Environment["LC_ALL"] = "C";
        if (environment is not null)
        {
            foreach (var (name, value) in environment)
            {
                start.Environment[name] = value;
            }
        }

        using var process = Process.Start(start)
            ?? throw new InvalidOperationException($"Could not run {file}.");
        var stdout = process.StandardOutput.ReadToEndAsync(cancellationToken);
        var stderr = process.StandardError.ReadToEndAsync(cancellationToken);
        try
        {
            await process.WaitForExitAsync(cancellationToken);
        }
        catch (OperationCanceledException)
        {
            if (!process.HasExited)
            {
                process.Kill(entireProcessTree: true);
            }

            throw;
        }

        var output = await stdout;
        var errors = await stderr;
        if (process.ExitCode != 0)
        {
            throw new InvalidOperationException(
                $"{file} exited {process.ExitCode}.\n{output}\n{errors}");
        }

        return output;
    }

    public async ValueTask DisposeAsync()
    {
        try
        {
            await RunAsync("gpgconf",
                ["--homedir", GpgHome, "--kill", "gpg-agent"], CancellationToken.None);
        }
        finally
        {
            Environment.SetEnvironmentVariable("GNUPGHOME", previousHome);
            Environment.SetEnvironmentVariable("APT_SIGNING_PASSPHRASE", previousPassphrase);
            Bucket.Dispose();
            directory.Delete(recursive: true);
        }
    }
}
