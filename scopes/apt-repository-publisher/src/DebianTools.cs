using System.Diagnostics;
using System.Text;

namespace AptRepositoryPublisher;

internal sealed class DebianTools(string keyring, string fingerprint, string workspace)
{
    internal static async Task<PackageEntry> DescribeAsync(string archive, CancellationToken ct)
    {
        byte[] output = await RunAsync("dpkg-deb", ["--field", archive], null, capture: true, ct)
            .ConfigureAwait(false);
        string control = DebianControl.Utf8.GetString(output);
        var entry = new PackageEntry(DebianControl.Paragraphs(control).Single());
        await RunAsync("dpkg", ["--validate-version", entry.Version], null, capture: false, ct)
            .ConfigureAwait(false);
        // A truncated DEB can have readable control fields. Check its data before binding the key.
        await RunAsync("dpkg-deb", ["--contents", archive], null, capture: false, ct)
            .ConfigureAwait(false);
        using var file = File.OpenRead(archive);
        string digest = await DebianControl.DigestAsync(file, ct).ConfigureAwait(false);
        entry.SetArchive(file.Length, digest);
        return entry;
    }

    internal async Task<byte[]> VerifyAsync(byte[] signed, CancellationToken ct)
    {
        if (!signed.AsSpan().StartsWith("-----BEGIN PGP SIGNED MESSAGE-----"u8))
        {
            throw new InvalidDataException("Expected a clear-signed InRelease.");
        }

        return await RunAsync("gpgv", ["--keyring", keyring, "--output", "-", "-"], signed,
            capture: true, ct).ConfigureAwait(false);
    }

    internal async Task<byte[]> SignAsync(byte[] release, CancellationToken ct)
    {
        string path = Path.Combine(workspace, "Release");
        await File.WriteAllBytesAsync(path, release, ct).ConfigureAwait(false);
        List<string> args =
            ["--batch", "--no-tty", "--local-user", fingerprint, "--digest-algo", "SHA256"];
        string? passphrase = Environment.GetEnvironmentVariable("APT_SIGNING_PASSPHRASE");
        byte[]? input = null;
        if (!string.IsNullOrEmpty(passphrase))
        {
            args.AddRange(["--pinentry-mode", "loopback", "--passphrase-fd", "0"]);
            input = Encoding.UTF8.GetBytes(passphrase + "\n");
        }

        args.AddRange(["--output", "-", "--clearsign", "--", path]);
        byte[] signed = await RunAsync("gpg", args, input, capture: true, ct).ConfigureAwait(false);
        // Catch a mismatched signing key and reader keyring before the pointer changes.
        byte[] verified = await VerifyAsync(signed, ct).ConfigureAwait(false);
        if (!release.AsSpan().SequenceEqual(verified))
        {
            throw new InvalidDataException("Signed Release contents differ after verification.");
        }

        return signed;
    }

    private static async Task<byte[]> RunAsync(
        string name, IEnumerable<string> args, byte[]? input, bool capture, CancellationToken ct)
    {
        var start = new ProcessStartInfo(name)
        {
            UseShellExecute = false,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
        };
        foreach (string arg in args)
        {
            start.ArgumentList.Add(arg);
        }

        string[] secrets = [
            "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN",
            "APT_SIGNING_PASSPHRASE",
        ];
        foreach (string key in secrets)
        {
            start.Environment.Remove(key);
        }

        using var process = Process.Start(start)
            ?? throw new IOException($"Could not start {name}.");
        using var cancellation = ct.Register(() =>
        {
            try
            {
                if (!process.HasExited)
                {
                    process.Kill(entireProcessTree: true);
                }
            }
            catch (InvalidOperationException)
            {
                // The process exited between inspection and cancellation.
            }
        });
        using var output = new MemoryStream();
        Task copy = process.StandardOutput.BaseStream.CopyToAsync(
            capture ? output : Stream.Null, ct);
        Task<string> error = process.StandardError.ReadToEndAsync(ct);
        try
        {
            if (input is not null)
            {
                await process.StandardInput.BaseStream.WriteAsync(input, ct).ConfigureAwait(false);
            }
        }
        finally
        {
            process.StandardInput.Close();
        }

        await Task.WhenAll(copy, error, process.WaitForExitAsync(ct)).ConfigureAwait(false);
        if (process.ExitCode != 0)
        {
            throw new InvalidDataException(
                $"{name} exited with {process.ExitCode}: {error.Result.Trim()}");
        }

        return output.ToArray();
    }
}
