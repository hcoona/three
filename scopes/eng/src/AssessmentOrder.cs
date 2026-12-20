using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace Eng;

internal sealed record AssessmentRequest(string Base, string Head, string Candidate, string Attempt)
{
    public bool Matches(JsonElement subject, bool merge = false) =>
        subject.Field("base").Text() == Base && subject.Field("head").Text() == Head
        && subject.Field("attempt").Text() == Attempt
        && subject.Field(merge ? "checkout" : "candidate").Text() == Candidate
        && (merge ? subject.Field("target").Text() == "commit" : subject.Keys().Count == 4);
}

internal sealed record AssessmentOrder(AssessmentRequest Request, string Checkout, string Tool, string AssemblyHash,
    string Invocation, bool FullHistory, string[] Commits, Dictionary<string, string> Sections,
    Dictionary<string, string> Expansion, Dictionary<string, string> Tools, Dictionary<string, string> Inputs,
    Dictionary<string, string> Selections, Dictionary<string, string> Outcomes, Dictionary<string, int[]> Codes,
    Dictionary<string, Dictionary<string, string>> Setups,
    Dictionary<string, string> Deliveries, Dictionary<string, string> Subtests, Dictionary<string, string> References,
    Dictionary<string, string> NodeRuntimes, Dictionary<string, string> NodeListings);

// Missing observations are data, not exceptions that should cancel unrelated checks.
internal static class EvidenceJson
{
    public static bool IsObject(this JsonElement e) => e.ValueKind == JsonValueKind.Object;

    public static JsonElement Field(this JsonElement e, string key) =>
        e.IsObject() && e.TryGetProperty(key, out var value) ? value : default;

    public static IEnumerable<(string Key, JsonElement Value)> Fields(this JsonElement e)
    {
        if (e.IsObject())
        {
            foreach (var item in e.EnumerateObject())
            {
                yield return (item.Name, item.Value);
            }
        }
    }

    public static HashSet<string> Keys(this JsonElement e) => e.Fields().Select(p => p.Key).ToHashSet();

    public static IEnumerable<JsonElement> Items(this JsonElement e) =>
        e.ValueKind == JsonValueKind.Array ? e.EnumerateArray() : [];

    public static string Text(this JsonElement e) => e.ValueKind == JsonValueKind.String ? e.GetString()! : "";

    public static int? Number(this JsonElement e) =>
        e.ValueKind == JsonValueKind.Number && e.TryGetInt32(out var number) ? number : null;

    public static string[] Names(this JsonElement e) => e.Items().Select(v => v.Text()).ToArray();

    public static bool UniqueNames(this JsonElement e)
    {
        var items = e.Names();
        return e.ValueKind == JsonValueKind.Array && !items.Any(string.IsNullOrEmpty)
            && items.Distinct().Count() == items.Length;
    }

    public static bool NonemptyNames(this JsonElement e) => e.UniqueNames() && e.GetArrayLength() > 0;

    public static bool SameSet(this JsonElement e, IEnumerable<string> wanted)
    {
        var names = wanted.ToArray();
        return e.UniqueNames() && e.GetArrayLength() == names.Length && e.Names().ToHashSet().SetEquals(names);
    }

    public static bool SameSet(this JsonElement e, JsonElement other) =>
        other.UniqueNames() && e.SameSet(other.Names());

    public static string Digest(byte[] bytes) => Convert.ToHexStringLower(SHA256.HashData(bytes));

    public static bool Sealed(this JsonElement e, string? expected) =>
        e.ValueKind != JsonValueKind.Undefined && expected == Digest(Encoding.UTF8.GetBytes(e.GetRawText()));

    public static bool IsDigest(this JsonElement e) =>
        e.Text() is { Length: 64 } text && text.All(char.IsAsciiHexDigitLower);
}
