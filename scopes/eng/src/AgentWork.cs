using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text.Json;

namespace Eng;

internal sealed record WorkState(string Head, bool Dirty, string Stamp);

internal sealed partial class GitChanges
{
    // A clean diff against HEAD misses commits made since session start.
    // A diff against the base alone also misses a staged edit undone on disk.
    internal async Task<WorkState> ObserveAsync()
    {
        var head = await Pin("HEAD");
        var index = await Git("ls-files", "--cached", "--stage", "-v", "-z");
        foreach (var entry in Tokens(index))
        {
            if (!entry.StartsWith("H 100644 ", StringComparison.Ordinal)
                && !entry.StartsWith("H 100755 ", StringComparison.Ordinal))
            {
                throw new InvalidDataException("Expected an ordinary visible index.");
            }
        }

        var status = await Status();
        var paths = new Paths(root, new Disk());
        var parts = new List<string> { head, EvidenceJson.Digest(index), EvidenceJson.Digest(status) };
        foreach (var (name, deleted) in StatusEntries(status))
        {
            // A replacement directory (or file at a former ancestor) is
            // not the deleted file. Its Git-visible additions have their
            // own status entries, including untracked same-path files.
            if (deleted)
            {
                parts.Add("absent");
                continue;
            }
            var file = paths.Resolve(new(name));
            if (file.Missing)
            {
                parts.Add("absent");
                continue;
            }
            if (file.Error != null || file.Directory)
            {
                throw new InvalidDataException("Cannot observe a changed file.");
            }

            // Keep only a digest. Re-editing a previously dirty file need
            // not change either its path, length or Git status.
            var path = Path.Join(root, file.Path.Value);
            // Git tracks the owner's executable bit independently of content.
            parts.Add(OperatingSystem.IsLinux() && File.GetUnixFileMode(path).HasFlag(UnixFileMode.UserExecute)
                ? "executable" : "ordinary");
            if (new FileInfo(path).Length == 0)
            {
                parts.Add("empty");
                continue;
            }
            using var stream = File.OpenRead(path);
            parts.Add(Convert.ToHexStringLower(SHA256.HashData(stream)));
        }
        return new(head, status.Length != 0, AgentFiles.Key([.. parts]));
    }

    internal async Task<bool> CoversAsync(string basis, WorkState work, AssessmentOrder order)
    {
        var request = order.Request;
        if (work.Dirty || request.Base != basis || request.Head != work.Head
            || request.Candidate.Length != basis.Length || !request.Candidate.All(char.IsAsciiHexDigitLower))
        {
            return false;
        }

        try
        {
            var merge = await Pin(request.Candidate);
            await CheckMerge(new(basis, Head: work.Head, Candidate: request.Candidate, Attempt: request.Attempt),
                basis, merge);
            var trees = Utf8.GetString(await Git("rev-parse", merge + "^{tree}", work.Head + "^{tree}"));
            var ids = trees.Split('\n');
            if (ids.Length != 3 || ids[2] != "" || ids[0].Length != basis.Length || ids[0] != ids[1]
                || Utf8.GetString(await Git("rev-parse", "--is-shallow-repository")) != "false\n")
            {
                return false;
            }
            var history = Utf8.GetString(await Git("rev-list", basis + ".." + work.Head, "--"))
                .Split('\n', StringSplitOptions.RemoveEmptyEntries);
            return order.FullHistory && history.Length == order.Commits.Length
                && history.ToHashSet().SetEquals(order.Commits);
        }
        catch (InvalidSubject)
        {
            return false;
        }
    }
}

// Private, stable Linux storage. No path is taken from an event or report.
internal static class AgentFiles
{
    private const UnixFileMode Private = UnixFileMode.UserRead | UnixFileMode.UserWrite | UnixFileMode.UserExecute;

    public static string Key(params string[] values) =>
        EvidenceJson.Digest(JsonSerializer.SerializeToUtf8Bytes(values));

    public static void CheckDirectory(string root, string path, bool create = false)
    {
        if (!OperatingSystem.IsLinux() || !Path.IsPathFullyQualified(path)
            || Path.GetFullPath(path) != path || Path.TrimEndingDirectorySeparator(path) == root
            || path.StartsWith(root + "/", StringComparison.Ordinal))
        {
            throw new InvalidDataException("Expected private external Linux storage.");
        }
        var chain = new Stack<DirectoryInfo>();
        for (var dir = new DirectoryInfo(path); dir != null; dir = dir.Parent) chain.Push(dir);
        foreach (var dir in chain)
        {
            if (dir.LinkTarget != null) throw new InvalidDataException("Linked feedback directory.");
        }
        if (create) Directory.CreateDirectory(path, Private);
        if (!Directory.Exists(path) || (File.GetUnixFileMode(path) & ~Private) != 0)
        {
            throw new InvalidDataException("Expected a private feedback directory.");
        }
    }

    // Linux statx(2) has a fixed 256-byte ABI. FileInfo.LinkTarget alone
    // says nothing about other directory entries for a regular file.
    [StructLayout(LayoutKind.Explicit, Size = 256)]
    private struct FileStatus
    {
        [FieldOffset(0)] public uint Mask;
        [FieldOffset(16)] public uint Links;
        [FieldOffset(28)] public ushort Mode;
    }

    [DllImport("libc", EntryPoint = "statx", ExactSpelling = true)]
    private static extern int Stat(int directory, [MarshalAs(UnmanagedType.LPUTF8Str)] string path,
        int flags, uint mask, out FileStatus status);

    private static bool SingleFile(string path)
    {
        const int current = -100, noFollow = 0x100;
        const uint typeAndLinks = 0x1 | 0x4;
        return OperatingSystem.IsLinux() && Stat(current, path, noFollow, typeAndLinks, out var status) == 0
            && (status.Mask & typeAndLinks) == typeAndLinks && status.Links == 1
            && (status.Mode & 0xf000) == 0x8000;
    }

    public static byte[] Read(string path, int limit = 65536)
    {
        var file = new FileInfo(path);
        if (file.LinkTarget != null || file.Length <= 0 || file.Length > limit || !SingleFile(path))
        {
            throw new InvalidDataException("Invalid or oversized feedback file.");
        }
        using var input = file.OpenRead();
        var bytes = new byte[(int)file.Length];
        input.ReadExactly(bytes);
        if (input.ReadByte() != -1) throw new InvalidDataException("Feedback file changed.");
        return bytes;
    }

    public static bool Unavailable(Exception ex) => Paths.IsAccessError(ex)
        || ex is InvalidSubject or InvalidDataException or JsonException or InvalidOperationException
        or DllNotFoundException or EntryPointNotFoundException;
}
