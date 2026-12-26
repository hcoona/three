using System.Security.Cryptography;
using System.Text.Json;

namespace Eng;

internal sealed record NativeCompletion(int? Exit, bool Drained, bool LogFailed = false);
internal sealed record PytestSession(string Ticket, PytestRuntime Runtime, string[] Cases, int? Finish, int Returned,
    string PhaseHash, string[] Modules);
internal sealed record PhaseReport(string Ticket, string Node, string Phase, string Status, bool Child);
internal sealed record WorkerObservation(string Slot, string Ticket, long StartedMs, long EndedMs,
    int? Exit, bool Drained, PytestSession? Session, string? PhaseHash, string? ConfigurationHash,
    bool Failed, string[] Gaps)
{
    public static string Hash(byte[] bytes) => Convert.ToHexStringLower(SHA256.HashData(bytes));

    // A failed worker and a coverage gap can coexist. Keep reading the
    // other evidence even if the terminal record or a phase is unusable.
    internal static WorkerObservation Read(string directory, string slot, string ticket, PytestRuntime runtime,
        string[] nodes, long start, long end, NativeCompletion process)
    {
        var gaps = new SortedSet<string>(StringComparer.Ordinal);
        var failed = process.Exit is not null and not 0;
        if (process.Exit == null)
        {
            gaps.Add("launch");
            if (process.LogFailed)
            {
                gaps.Add("streams");
            }
            return new(slot, ticket, start, end, null, false, null, null, null, false, [.. gaps]);
        }
        // Only the two ordinary pytest outcomes can describe a complete
        // run. Cancellation and runner errors can follow the last case.
        if (process.Exit is not (0 or 1))
        {
            gaps.Add("interruption");
        }
        if (!process.Drained)
        {
            gaps.Add("streams");
        }

        PytestSession? session = null;
        try
        {
            session = SnapshotJson.Decode<PytestSession>(File.ReadAllBytes(Path.Combine(directory, "session.json")));
            if (session.Ticket != ticket || session.Runtime != runtime)
            {
                gaps.Add("identity");
            }
            if (session.Cases.Length != nodes.Length || !nodes.ToHashSet().SetEquals(session.Cases)
                || session.Modules.Length == 0 || session.Modules.Any(p => string.IsNullOrEmpty(p) || !Path.IsPathFullyQualified(p))
                || session.Modules.Distinct().Count() != session.Modules.Length
                || (slot == "companion" && !ModelEnrollment.CompanionModules(runtime.Directory, nodes, session.Modules)))
            {
                gaps.Add("collection");
            }
            if (session.Finish == null)
            {
                // Pytest can catch an interruption and still return zero.
                // Keep the collection and phases but not session completion.
                gaps.Add("session");
            }
            if (session.Finish is int finish && finish != process.Exit || session.Returned != process.Exit)
            {
                gaps.Add("exit");
            }
        }
        catch (Exception ex) when (Paths.IsAccessError(ex) || ex is JsonException)
        {
            gaps.Add("session");
        }

        string? hash = null;
        var selected = nodes.ToHashSet();
        var parents = new HashSet<(string, string)>();
        try
        {
            var bytes = File.ReadAllBytes(Path.Combine(directory, "phases.jsonl"));
            hash = Hash(bytes);
            if (session != null && hash != session.PhaseHash)
            {
                gaps.Add("journal");
            }
            foreach (var line in bytes.AsSpan().Split((byte)'\n'))
            {
                if (line.Start.Value == bytes.Length)
                {
                    break;
                }
                try
                {
                    var row = SnapshotJson.Decode<PhaseReport>(bytes.AsSpan()[line]);
                    if (row.Ticket != ticket)
                    {
                        gaps.Add("ticket");
                        continue;
                    }
                    failed |= row.Status == "failed";
                    if (!selected.Contains(row.Node) || row.Phase is not ("setup" or "call" or "teardown"))
                    {
                        gaps.Add("unexpected phase");
                    }
                    else if (!row.Child)
                    {
                        parents.Add((row.Node, row.Phase));
                    }
                }
                catch (JsonException)
                {
                    gaps.Add("invalid phase");
                }
            }
        }
        catch (Exception ex) when (Paths.IsAccessError(ex))
        {
            gaps.Add("journal");
        }
        if (parents.Count != 3 * nodes.Length)
        {
            gaps.Add("phases");
        }
        // Fix the model journal at the same boundary. The attempt still
        // owns the configuration inventory and the links to native cases.
        string? configurations = null;
        try
        {
            var path = Path.Combine(directory, "tlc.jsonl");
            configurations = Hash(File.Exists(path) ? File.ReadAllBytes(path) : []);
        }
        catch (Exception ex) when (Paths.IsAccessError(ex))
        {
            gaps.Add("configurations");
        }
        return new(slot, ticket, start, end, process.Exit, process.Drained, session, hash, configurations,
            failed, [.. gaps]);
    }
}
