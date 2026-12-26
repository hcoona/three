using System.Text;
using System.Text.RegularExpressions;
using Tomlyn;
using Tomlyn.Model;

namespace Eng;

// An assignment proposes concurrency; neither discovery nor the order grants it.
internal static partial class ModelEnrollment
{
    private const string BuiltIn = "repo/tests/test_ownership.py::test_tlc";

    internal static bool Original(string node) => node.EndsWith(']')
        && node.StartsWith(BuiltIn + "[", StringComparison.Ordinal);

    [GeneratedRegex(@"\A(?:[A-Za-z0-9_][A-Za-z0-9_.-]*/)+tests/test_[A-Za-z0-9_]+\.py::test_[A-Za-z0-9_]+\z")]
    private static partial Regex Family();

    private static string? FamilyOf(string node)
    {
        int bracket = node.IndexOf('[');
        return bracket > 0 && node.EndsWith(']') ? node[..bracket] : null;
    }

    // Only this slot consists exclusively of explicit literal families.
    // Compare native paths with the enrollment, not another worker's modules.
    internal static bool CompanionModules(string root, string[] nodes, string[] modules)
    {
        var expected = new HashSet<string>(StringComparer.Ordinal);
        foreach (var node in nodes)
        {
            if (FamilyOf(node) is not string family || family == BuiltIn || !Family().IsMatch(family))
            {
                return false;
            }
            expected.Add(Path.Join(root, family[..family.IndexOf(':')]));
        }
        return expected.Count > 0 && expected.Count == modules.Length && expected.SetEquals(modules);
    }

    internal static void Verify(PytestOrder order)
    {
        var approved = new HashSet<string>(StringComparer.Ordinal);
        var late = new HashSet<string>(StringComparer.Ordinal);
        if (order.Runtime.EnrollmentHash is string hash)
        {
            if (order.Project != ".")
            {
                throw new InvalidDataException("An isolated pytest project cannot share model enrollment.");
            }
            ReadManifest(hash, approved, late);
        }

        foreach (var (slot, nodes) in order.Assignments)
        {
            if (!PytestSlots.Peer(slot))
            {
                continue;
            }
            foreach (var node in nodes)
            {
                if (slot == "independent" && Original(node))
                {
                    continue;
                }
                if (FamilyOf(node) is not string family || !approved.Contains(family)
                    || late.Contains(family) != (slot == "companion"))
                {
                    throw new InvalidDataException($"Unexpected {slot} model worker assignment.");
                }
            }
        }
    }

    private static void ReadManifest(string hash, HashSet<string> approved, HashSet<string> late)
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
                && families.All(f => f is string name && Family().IsMatch(name) && approved.Add(name))
                && (!profile.TryGetValue("companion-tlc", out var peer) || peer is TomlArray companions
                    && companions.All(f => f is string name && name != BuiltIn && approved.Contains(name) && late.Add(name))))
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
