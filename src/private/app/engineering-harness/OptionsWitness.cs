namespace EngineeringHarness;

internal sealed class OptionsWitness(string root, Input[] inputs)
{
    internal const string Report = Journeys.TraceDirectory + "/NotificationHistory.txt";

    // Compare whole rows from the locked TLC, not just the count or the model's verdicts.
    private const string Default = """<<"default", <<"A2", "B2", "A1">>""";
    private const string Named = """<<"Secondary", <<"default:B2", "B2", "B1">>""";
    private static readonly string[] Expected =
    [
        Default + """, "snapshot", <<2, 3>>, TRUE, TRUE>>""",
        Default + """, "identity", <<1, 3>>, FALSE, TRUE>>""",
        Default + """, "overlap", <<2, 3>>, TRUE, TRUE>>""",
        Default + """, "overlap", <<3, 2>>, TRUE, FALSE>>""",
        Named + """, "snapshot", <<2>>, TRUE, TRUE>>""",
        Named + """, "shared", <<>>, FALSE, TRUE>>""",
    ];

    private readonly Dictionary<string, byte[]> before = inputs.ToDictionary(
        input => input.File, input => File.ReadAllBytes(Path.Combine(root, input.File)));

    internal void Compare(DirectoryInfo? directory, TextWriter output)
    {
        foreach (var (file, original) in before)
        {
            var path = Path.Combine(root, file);
            if (!File.Exists(path) || !original.AsSpan().SequenceEqual(File.ReadAllBytes(path)))
            {
                throw new InvalidOperationException($"Stale: {file} changed during the check.");
            }
        }

        var report = directory == null ? null :
            Path.Combine(directory.FullName, Path.GetFileName(Report));
        var rows = File.Exists(report) ? File.ReadAllLines(report) : [];
        if (rows.Length < Expected.Length ||
            rows.Distinct(StringComparer.Ordinal).Count() != rows.Length)
        {
            throw new InvalidOperationException(
                "Incomplete: expected six distinct options histories from this TLC run.");
        }

        if (rows.Except(Expected, StringComparer.Ordinal).FirstOrDefault() is { } row)
        {
            if (Expected.Any(item => item.StartsWith(row, StringComparison.Ordinal)))
                throw new InvalidOperationException($"Incomplete: options history {row}");
            throw new ContraryEvidenceException($"Unexpected: options history {row}");
        }

        output.WriteLine("Model only: subscription, inputs, policy, calls, Exact, Ordered.");
        foreach (var history in rows)
            output.WriteLine(history);
    }
}
