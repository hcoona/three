using System.IO.Compression;
using System.Security.Cryptography;
using System.Text;
using WorkflowDelivery.Core;
using WorkflowDelivery.Platform;

namespace WorkflowDelivery.Ecosystems;

internal sealed record WindowsProductZipRecipe(string AssetPrefix, string Executable,
    string PackagingScript, string[] Payload, string[] SymbolNotices)
{
    private static readonly string[] Kinds =
        ["portable-zip", "symbols-zip", "package-sha256", "symbols-sha256"];
    internal string Asset(string version) => Asset("portable-zip", version);

    internal string Asset(string kind, string version)
    {
        string prefix = $"{AssetPrefix}-{version}-win-x64";
        return kind switch
        {
            "portable-zip" => prefix + ".zip",
            "symbols-zip" => prefix + "-symbols.zip",
            "package-sha256" => prefix + ".zip.sha256",
            "symbols-sha256" => prefix + "-symbols.zip.sha256",
            _ => throw new InvalidDataException("Unsupported Windows product asset kind."),
        };
    }

    internal async Task<QualifiedUnitOriginals?> QualifyAsync(UnitBuildSubject subject,
        string product, string scratch, string version, bool allowNonPublic,
        RecordNativeCheck check, Func<NativeCommand, Task<NativeCommandResult>> run)
    {
        string originals = Path.Combine(scratch, "originals");
        string portable = Path.Combine(originals, Asset(version));
        string consumer = Path.Combine(scratch, "consumers", "portable");
        UnitOriginal[] files = [];
        QualifiedUnitOriginals? result = null;
        await check("build", async () =>
        {
            string script = OwnedPath.ResolveWithin(product, PackagingScript,
                "Invalid Windows product directory.", "Packaging script is outside its product.");
            string[] arguments = ["-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                "Bypass", "-File", script, "-OutputDirectory", originals];
            if (allowNonPublic) arguments = [.. arguments, "-AllowNonPublicRelease"];
            RequireSuccess(await run(new("pwsh", product, arguments, 2700)),
                "Windows product packaging");
        });
        await check("contents", () =>
        {
            var expected = Kinds.Select(kind => Asset(kind, version))
                .ToHashSet(StringComparer.Ordinal);
            if (!Directory.Exists(originals) || !expected.SetEquals(
                    Directory.EnumerateFileSystemEntries(originals).Select(path =>
                        Path.GetFileName(path))))
                throw new InvalidDataException("Unexpected Windows product originals.");
            files = Kinds.Select(kind =>
            {
                string name = Asset(kind, version);
                string path = Path.Combine(originals, name);
                OwnedFile.RequireExists(path, "Missing expected Windows product original.");
                if ((File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
                    throw new InvalidDataException("Windows product original is a link.");
                (long size, string digest) = OwnedFile.Measure(path,
                    emptyMessage: "Empty Windows product original.");
                return new UnitOriginal(subject.ForKind(kind), name, version, path, size, digest);
            }).ToArray();
            if (!Payload.Contains(Executable, StringComparer.Ordinal))
                throw new InvalidDataException("Windows portable payload lacks its executable.");
            Inspect(portable, Payload, executable: Executable);
            string symbols = Original("symbols-zip").Path;
            string nativeSymbols = Path.GetFileNameWithoutExtension(Executable) + ".pdb";
            Inspect(symbols, [nativeSymbols, .. SymbolNotices], allowAdditionalSymbols: true);
            RequireMatchingNotices(portable, symbols);
            RequireChecksum(Original("package-sha256"), Original("portable-zip"));
            RequireChecksum(Original("symbols-sha256"), Original("symbols-zip"));
            return Task.CompletedTask;
        });
        await check("portable-consumer", async () =>
        {
            Verify(Original("portable-zip"));
            if (Directory.Exists(consumer) || File.Exists(consumer))
                throw new InvalidDataException("Windows portable consumer directory exists.");
            ZipFile.ExtractToDirectory(portable, consumer);
            string executable = Path.Combine(consumer, Executable);
            var environment = new Dictionary<string, string?>
            {
                ["PATH"] = Environment.SystemDirectory,
            };
            string command = Path.GetFileNameWithoutExtension(Executable);
            string full = $"{version}+{subject.Revision[..10]}";
            NativeCommandResult reported = await run(new(executable, consumer, ["--version"], 30,
                environment));
            RequireSuccess(reported, "Windows portable --version");
            if (reported.Stdout.TrimEnd('\r', '\n') != $"{command} {full}")
                throw new InvalidDataException("Windows portable version or revision differs.");

            NativeCommandResult help = await run(new(executable, consumer, ["--help"], 30,
                environment));
            RequireSuccess(help, "Windows portable --help");
            if (!help.Stdout.Split('\n').Any(line => line.TrimEnd('\r') == $"Version {full}") ||
                !help.Stdout.Contains($"{command} --version", StringComparison.Ordinal))
                throw new InvalidDataException("Windows portable help differs from the build.");
        });
        await check("original-bytes", () =>
        {
            foreach (UnitOriginal file in files) Verify(file);
            result = subject.Complete(files);
            return Task.CompletedTask;
        });
        return result;

        UnitOriginal Original(string kind) => files.Single(file => file.Output.Kind == kind);
    }

    private static void Inspect(string path, string[] required,
        bool allowAdditionalSymbols = false, string? executable = null)
    {
        var remaining = new HashSet<string>(required, StringComparer.Ordinal);
        if (remaining.Count != required.Length)
            throw new InvalidDataException("Invalid Windows product payload declaration.");
        using ZipArchive archive = ZipFile.OpenRead(path);
        var names = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (ZipArchiveEntry entry in archive.Entries)
        {
            string name = entry.FullName;
            bool optionalSymbol = allowAdditionalSymbols &&
                name.EndsWith(".pdb", StringComparison.Ordinal);
            if (!ValidName(name) || !names.Add(name) ||
                (!remaining.Remove(name) && !optionalSymbol) ||
                entry.Length == 0 || !RegularFile(entry))
                throw new InvalidDataException($"Invalid Windows portable ZIP entry: {name}");
            if (name != executable) continue;
            using Stream input = entry.Open();
            if (input.ReadByte() != 'M' || input.ReadByte() != 'Z')
                throw new InvalidDataException("The Windows executable has an invalid signature.");
        }
        if (remaining.Count != 0)
            throw new InvalidDataException("Windows portable ZIP lacks its declared payload.");

        static bool ValidName(string name) => name.Split('/').All(part =>
            part.Length != 0 && !part.EndsWith('.') && part.All(character =>
                char.IsAsciiLetterOrDigit(character) || character is '.' or '-' or '_'));

        static bool RegularFile(ZipArchiveEntry entry)
        {
            int attributes = entry.ExternalAttributes;
            int unixType = (attributes >> 16) & 0xF000;
            const FileAttributes nonFiles = FileAttributes.ReparsePoint | FileAttributes.Directory;
            return unixType is 0 or 0x8000 && (attributes & (int)nonFiles) == 0;
        }
    }

    private void RequireMatchingNotices(string portable, string symbols)
    {
        using ZipArchive productZip = ZipFile.OpenRead(portable);
        using ZipArchive symbolsZip = ZipFile.OpenRead(symbols);
        foreach (string notice in SymbolNotices)
        {
            ZipArchiveEntry product = productZip.GetEntry(notice) ??
                throw new InvalidDataException($"Product ZIP lacks the symbol notice: {notice}");
            ZipArchiveEntry symbol = symbolsZip.GetEntry(notice) ??
                throw new InvalidDataException($"Symbols ZIP lacks its notice: {notice}");
            using Stream productBytes = product.Open();
            using Stream symbolBytes = symbol.Open();
            if (product.Length != symbol.Length || !SHA256.HashData(productBytes).AsSpan()
                    .SequenceEqual(SHA256.HashData(symbolBytes)))
                throw new InvalidDataException($"Windows product notice differs: {notice}");
        }
    }

    private static void RequireChecksum(UnitOriginal checksum, UnitOriginal archive)
    {
        byte[] expected = Encoding.UTF8.GetBytes($"{archive.Sha256}  {archive.Name}\n");
        if (checksum.Size != expected.Length ||
            !File.ReadAllBytes(checksum.Path).AsSpan().SequenceEqual(expected))
            throw new InvalidDataException($"Windows product checksum differs: {checksum.Name}");
    }

    private static void Verify(UnitOriginal original) =>
        OwnedFile.Verify(original.Path, original.Size, original.Sha256,
            "Qualified Windows product original changed.");

    private static void RequireSuccess(NativeCommandResult result, string operation)
    {
        if (!result.Succeeded || result.Error is not null)
            throw new InvalidDataException($"{operation} did not succeed.");
    }
}
