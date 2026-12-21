using System.Text;

namespace Eng;

internal sealed record PlanRequest(string? Base, bool Full = false, bool Prior = false,
    string? Head = null, string? Candidate = null, string? Attempt = null)
{
    public static PlanRequest? Parse(string[] args) => args switch
    {
        ["impact", "--snapshot"] => new(Base: null),
        ["impact" or "plan", "--base", var basis] => new(basis, args[0] == "plan"),
        ["impact" or "plan", "--base", var basis, "--prior-stdin"] => new(basis, args[0] == "plan", true),
        ["plan", "--base", var basis, "--head", var head, "--candidate", var merge, "--attempt", var attempt]
            => new(basis, true, false, head, merge, attempt),
        _ => null,
    };
}

internal sealed record PlanSubject(string Base, string Checkout, string Target, string? Head, string? Attempt);
internal sealed record Change(string Status, string Path, Site? Before, Site? After);
internal sealed record Delta(string Status, string Path);
internal sealed record ChangeSet(PlanSubject Subject, Delta[] Changes, HashSet<string> Old, HashSet<string> Current,
    string[] Pending);
internal sealed class InvalidSubject(string message) : Exception(message);

// Use Git's view, not a recursive walk or a diff against the index alone.
internal sealed partial class GitChanges(string root, RunProcess run)
{
    private static readonly UTF8Encoding Utf8 = new(false, true);

    private async Task<byte[]> Git(params string[] args)
    {
        var response = await run(root, "git", ["--no-replace-objects", "--no-optional-locks", .. args]);
        // --exit-code distinguishes a real empty diff from lost output.
        var expected = args[0] == "diff" && response.Output.Length > 0 ? 1 : 0;
        if (response.ExitCode != expected || response.Error.Length != 0)
        {
            throw new InvalidDataException($"Git {args[0]} could not confirm coverage. {response.Error}".TrimEnd());
        }
        return response.Output;
    }

    internal async Task<string> Pin(string value)
    {
        if (string.IsNullOrWhiteSpace(value))
        {
            throw new InvalidSubject("Expected a base commit.");
        }
        var raw = Utf8.GetString(await Git("rev-parse", "--verify", "--end-of-options", value + "^{commit}"));
        if (raw.Length is not (41 or 65) || raw[^1] != '\n' || !raw[..^1].All(char.IsAsciiHexDigitLower))
        {
            throw new InvalidDataException("Git did not identify a single commit.");
        }
        // In a rev:path expression the peel suffix can be literal path
        // text. Do not mistake such a tree ID for a comparison commit.
        var id = raw[..^1];
        if (Utf8.GetString(await Git("cat-file", "-t", id)) != "commit\n")
        {
            throw new InvalidDataException("Expected a Git commit, not a path or tree.");
        }
        return id;
    }

    private static string[] Tokens(byte[] data)
    {
        if (data.Length == 0) return [];
        if (data[^1] != 0) throw new InvalidDataException("Truncated Git change record.");
        return Utf8.GetString(data, 0, data.Length - 1).Split('\0');
    }

    private static string Name(string name)
    {
        if (name.Split('/').Any(part => part is "" or "." or "..") ||
            (OperatingSystem.IsWindows() && name.IndexOfAny(['\\', ':']) >= 0))
        {
            throw new InvalidDataException("Expected a checkout-relative Git path.");
        }
        return name;
    }

    private Task<byte[]> Status() => Git("status", "--porcelain=v1", "-z", "--no-renames",
        "--untracked-files=all", "--ignore-submodules=none");

    private static IEnumerable<(string Path, bool Deleted)> StatusEntries(byte[] status)
    {
        foreach (var item in Tokens(status))
        {
            if (item.Length < 4 || item[2] != ' ' || (item[..2] != "??" &&
                (item[..2] == "  " || item[..2].Any(c => c is not (' ' or 'A' or 'D' or 'M' or 'T')))))
            {
                throw new InvalidDataException("Unsupported working change.");
            }
            yield return (Name(item[3..]), item[0] == 'D' || item[1] == 'D');
        }
    }

    private async Task CheckMerge(PlanRequest request, string basis, string checkout)
    {
        if (request.Base != basis || request.Candidate != checkout || string.IsNullOrWhiteSpace(request.Attempt))
        {
            throw new InvalidSubject("Expected full matching revisions and a nonempty attempt.");
        }

        // Commit messages need not be UTF-8. Only read the ASCII parent headers.
        var header = Encoding.ASCII.GetString(await Git("cat-file", "commit", checkout));
        if (!header.Contains("\n\n", StringComparison.Ordinal))
        {
            throw new InvalidDataException("Incomplete Git commit headers.");
        }
        var parents = header.Split('\n').TakeWhile(l => l.Length > 0)
            .Where(l => l.StartsWith("parent ", StringComparison.Ordinal)).Select(l => l[7..]);
        if (!parents.SequenceEqual([basis, request.Head]))
        {
            throw new InvalidSubject("The candidate's parents do not match the base and head.");
        }
    }

    public async Task<ChangeSet> ReadAsync(PlanRequest request, IReadOnlySet<RepoPath> inventory)
    {
        var checkout = await Pin("HEAD");
        var basis = request.Base is null or "HEAD" ? checkout : await Pin(request.Base);
        var pinned = request.Base == null || request.Candidate != null;
        if (request.Candidate != null) await CheckMerge(request, basis, checkout);
        if (pinned && (await Status()).Length != 0)
        {
            throw new InvalidSubject("Expected a clean checkout for the snapshot or candidate.");
        }

        var old = new HashSet<string>();
        foreach (var entry in Tokens(await Git("ls-tree", "-r", "-z", "--name-only", basis)))
        {
            if (!old.Add(Name(entry))) throw new InvalidDataException("Duplicate path in the Git tree.");
        }

        // The qualification inventory also contains deleted but still indexed
        // names. A deletion has both an H and an R record in this tagged view.
        var tracked = new HashSet<string>();
        var removed = new HashSet<string>();
        var additions = new HashSet<string>();
        foreach (var entry in Tokens(await Git("ls-files", "-v", "-z", "--cached", "--deleted",
            "--others", "--exclude-standard")))
        {
            var bucket = entry switch
            {
                ['H', ' ', ..] => tracked,
                ['R', ' ', ..] => removed,
                ['?', ' ', ..] => additions,
                _ => throw new InvalidDataException($"Unsupported or unresolved index entry: {entry}"),
            };
            if (!bucket.Add(Name(entry[2..]))) throw new InvalidDataException("Duplicate index entry.");
        }
        if (!removed.IsSubsetOf(tracked) || tracked.Overlaps(additions)
            || !inventory.SetEquals(tracked.Concat(additions).Select(p => new RepoPath(p)))
            || (pinned && (removed.Count != 0 || additions.Count != 0)))
        {
            throw new InvalidDataException("Git inventories disagree.");
        }
        tracked.ExceptWith(removed);

        var changes = new List<Delta>();
        var names = new HashSet<string>();
        string[] end = pinned ? [checkout, "--"] : ["--"];
        var tokens = Tokens(await Git(["diff", "--exit-code", "--no-renames", "--no-ext-diff", "--no-textconv",
            "--ignore-submodules=none", "--name-status", "-z", basis, .. end]));
        for (var i = 0; i < tokens.Length; i += 2)
        {
            if (i + 1 == tokens.Length || tokens[i] is not ("A" or "D" or "M" or "T"))
            {
                throw new InvalidDataException("Unsupported or incomplete Git change.");
            }
            var file = Name(tokens[i + 1]);
            var status = tokens[i];
            if (!names.Add(file) || old.Contains(file) != (status != "A") || tracked.Contains(file) != (status != "D"))
            {
                throw new InvalidDataException($"Inconsistent Git change at '{file}'.");
            }
            changes.Add(new(status, file));
        }
        if (old.Except(tracked).Concat(tracked.Except(old)).Any(p => !names.Contains(p)))
        {
            throw new InvalidDataException("The Git change set omits a path.");
        }
        changes.AddRange(additions.Select(p => new Delta("?", p)));
        tracked.UnionWith(additions);
        var subject = new PlanSubject(basis, checkout, pinned ? "commit" : "worktree", request.Head, request.Attempt);
        // The comparison is a net diff. A staged edit can be undone on
        // disk and still require review, even with no base-to-file delta.
        string[] pending = pinned ? [] : StatusEntries(await Status()).Select(e => e.Path)
            .Except(changes.Select(c => c.Path))
            .Order(StringComparer.Ordinal).ToArray();
        return new(subject, [.. changes.OrderBy(c => c.Path, StringComparer.Ordinal)], old, tracked, pending);
    }
}
