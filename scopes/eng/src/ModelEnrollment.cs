using System.Text;
using System.Text.RegularExpressions;
using Tomlyn;
using Tomlyn.Model;

namespace Eng;

// An assignment proposes concurrency; neither discovery nor the order grants it.
internal static partial class ModelEnrollment
{
    internal static bool Original(string node) => node.EndsWith(']')
        && node.StartsWith("repo/tests/test_ownership.py::test_tlc[", StringComparison.Ordinal);

    [GeneratedRegex(@"\A(?:[A-Za-z0-9_][A-Za-z0-9_.-]*/)+tests/test_[A-Za-z0-9_]+\.py::test_[A-Za-z0-9_]+\z")]
    private static partial Regex Family();

    internal static void Verify(PytestOrder order)
    {
        var approved = new HashSet<string>(StringComparer.Ordinal);
        if (order.Runtime.EnrollmentHash is string hash)
        {
            if (order.Project != ".")
            {
                throw new InvalidDataException("An isolated pytest project cannot share model enrollment.");
            }
            ReadManifest(hash, approved);
        }

        foreach (var node in order.Assignments.GetValueOrDefault("independent", []))
        {
            if (Original(node))
            {
                continue;
            }
            int bracket = node.IndexOf('[');
            if (bracket <= 0 || !node.EndsWith(']') || !approved.Contains(node[..bracket]))
            {
                throw new InvalidDataException("Unexpected independent model worker assignment.");
            }
        }
    }

    private static void ReadManifest(string hash, HashSet<string> approved)
    {
        var file = new FileInfo("pyproject.toml");
        if (file.LinkTarget != null || !file.Exists || file.Length == 0)
        {
            throw new InvalidDataException("Expected a regular shared pytest manifest.");
        }
        var bytes = File.ReadAllBytes(file.FullName);
        if (WorkerObservation.Hash(bytes) != hash)
        {
            throw new InvalidDataException("Shared pytest manifest changed after discovery.");
        }

        try
        {
            var document = ProjectInspector.PythonManifest(new UTF8Encoding(false, true).GetString(bytes));
            if (document.TryGetValue("tool", out var tools) && tools is TomlTable table
                && table.TryGetValue("eng", out var eng) && eng is TomlTable profile
                && profile.TryGetValue("independent-tlc", out var list) && list is TomlArray { Count: > 0 } families
                && families.All(f => f is string name && Family().IsMatch(name) && approved.Add(name)))
            {
                return;
            }
        }
        catch (Exception error) when (error is TomlException or DecoderFallbackException)
        {
            throw new InvalidDataException("Invalid shared pytest manifest.", error);
        }
        throw new InvalidDataException("Expected distinct independent TLC families.");
    }
}
