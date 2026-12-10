using System.Text.Json;
using WorkflowDelivery.CI;
using WorkflowDelivery.Platform;

namespace WorkflowDelivery.Repository;

// Positive evidence for a future content edit. The protected push join intersects the three
// providers and binds the result to the exact tree. Ordinary selection uses its original diff.
internal static class DocumentationRecords
{
    internal static bool Consider(GitEntry entry) =>
        entry is { Mode: "100644", ObjectType: "blob" } &&
        entry.Path.EndsWith(".md", StringComparison.Ordinal) &&
        (entry.Path.StartsWith("docs/", StringComparison.Ordinal) ||
            entry.Path.Contains("/docs/", StringComparison.Ordinal));

    internal static string[] ReadCandidates(JsonElement value, GitRevision revision)
    {
        if (value.ValueKind != JsonValueKind.Array) return [];
        var eligible = revision.Entries.Where(Consider).Select(entry => entry.Path)
            .ToHashSet(StringComparer.Ordinal);
        var result = new SortedSet<string>(StringComparer.Ordinal);
        foreach (JsonElement item in value.EnumerateArray())
            if (item.ValueKind != JsonValueKind.String || item.GetString() is not { } path ||
                !eligible.Contains(path) || !result.Add(path))
                return [];
        return [.. result];
    }

    internal static string[] RootPaths(ScopeCoordinate[] records, GroupEndpointFacts facts,
        ILookup<string, ScopeResponsibility> preparation)
    {
        return records.Where(row => row.Present && row.Mode == "100644" &&
            row.Reasons.Any(reason => reason.Owner == "record-system" &&
                reason.Rule.StartsWith("record-binding:", StringComparison.Ordinal)) &&
            row.Reasons.All(reason => reason.Owner is "record-system" or "conformance") &&
            !preparation.Contains(row.Path) &&
            !NativePreparationQualification.Consumes(row.Path) &&
            ImpactPlanner.DirectConsumers(facts.DotNet, row.Path).Length == 0 &&
            ImpactPlanner.DirectConsumers(facts.Node, row.Path).Length == 0)
            .Select(row => row.Path).Order(StringComparer.Ordinal).ToArray();
    }

    internal static T[] TryClassify<T>(Func<T[]> collect)
    {
        try { return collect(); }
        catch (InvalidDataException error)
        {
            RunnerLog.Write(Console.Error, "Optional documentation classification unavailable: " +
                error.Message, "  | ");
            return [];
        }
    }

    internal static string[] Unconsumed(RepositoryFacts facts, SelectionReason[] reasons)
    {
        var selected = reasons.Select(reason => reason.Path).ToHashSet(StringComparer.Ordinal);
        return facts.UnaffectedPaths.Where(path => !selected.Contains(path) &&
            ImpactPlanner.DirectConsumers(facts, path).Length == 0)
            .Order(StringComparer.Ordinal).ToArray();
    }
}
