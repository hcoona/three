using WorkflowDelivery.Platform;

namespace WorkflowDelivery.Release;

internal sealed record PortableReleaseSubject(string RunId, string Attempt, string Revision,
    string SelectedRef, string Unit, string Declaration, string Channel, bool DryRun)
{
    internal static PortableReleaseSubject From(ReleaseSubject subject,
        string runId, string attempt) =>
        new(runId, attempt, subject.Revision, subject.SelectedRef, subject.Unit,
            subject.Declaration, subject.Channel, subject.DryRun);
}

internal sealed record PortableReleasePart(PortableReleaseSubject Subject, string Producer,
    ReleaseFile File, ReleaseCheck[] Checks);

// The caller supplies these from expected jobs, independently of their transferred result contents.
internal sealed record PortableReleaseDelivery(string Producer, string ArtifactId, string Directory,
    PortableReleasePart Part);

internal static class PortableReleaseJoin
{
    internal static readonly string[] RequiredChecks = ["publish", "contents", "clean-consumer"];

    internal static async Task<ReleaseFile[]> JoinAsync(PortableReleaseSubject subject,
        IReadOnlyDictionary<string, ReleaseFile> expected,
        IReadOnlyList<PortableReleaseDelivery> deliveries, string originals,
        CancellationToken cancellationToken)
    {
        if (expected.Count == 0 || deliveries.Count != expected.Count ||
            expected.Values.Select(file => file.Name).Distinct(StringComparer.OrdinalIgnoreCase)
                .Count() != expected.Count ||
            Directory.EnumerateFileSystemEntries(originals).Any())
            throw new InvalidDataException(
                "Incomplete roster or nonempty portable Release output.");

        var artifacts = new HashSet<string>(StringComparer.Ordinal);
        var parts = new Dictionary<string, PortableReleaseDelivery>(StringComparer.Ordinal);
        foreach (PortableReleaseDelivery delivery in deliveries)
        {
            if (!ValidArtifactId(delivery.ArtifactId) || !artifacts.Add(delivery.ArtifactId) ||
                !expected.TryGetValue(delivery.Producer, out ReleaseFile? output) ||
                !parts.TryAdd(delivery.Producer, delivery))
                throw new InvalidDataException(
                    "Unexpected, duplicate or unidentified portable producer.");
            PortableReleasePart part = delivery.Part;
            if (part.Subject != subject || part.Producer != delivery.Producer ||
                (part.File with { Size = output.Size, Sha256 = output.Sha256 }) != output ||
                part.File.Size <= 0 || part.File.Path != part.File.Name ||
                !ChecksPassed(part.Checks))
                throw new InvalidDataException(
                    "Portable producer result does not match its request.");
            string source = Resolve(delivery.Directory, part.File.Name);
            if (!Directory.EnumerateFileSystemEntries(delivery.Directory).SequenceEqual([source],
                    StringComparer.Ordinal))
                throw new InvalidDataException("Unexpected portable producer artifact contents.");
            await OwnedFile.VerifyAsync(source, part.File.Size, part.File.Sha256,
                "Transferred portable original changed.", cancellationToken);
        }

        var result = new List<ReleaseFile>();
        foreach (string producer in expected.Keys)
        {
            cancellationToken.ThrowIfCancellationRequested();
            PortableReleaseDelivery delivery = parts[producer];
            ReleaseFile file = delivery.Part.File;
            string source = Resolve(delivery.Directory, file.Name);
            string destination = Resolve(originals, file.Name);
            File.Copy(source, destination, overwrite: false);
            await OwnedFile.VerifyAsync(destination, file.Size, file.Sha256,
                "Staged portable original changed.", cancellationToken);
            result.Add(file);
        }
        return [.. result];
    }

    private static bool ChecksPassed(ReleaseCheck[] checks) =>
        checks.Length == RequiredChecks.Length && RequiredChecks.All(id => checks.Count(check =>
            check.Id == id && check.Status == ReleaseCheckStatus.Passed) == 1);

    private static bool ValidArtifactId(string id) =>
        id.Length > 0 && id[0] != '0' && id.All(char.IsAsciiDigit);

    private static string Resolve(string directory, string name) =>
        OwnedPath.ResolveWithin(directory, name, "Portable original directory must be absolute.",
            "Portable original escapes its transfer root.");
}
