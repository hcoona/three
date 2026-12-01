using System.Text.Json;
using System.Text.RegularExpressions;
using WorkflowDelivery.CI;

namespace WorkflowDelivery.Repository;

internal sealed record DotNetToolGroup(string Key, Dictionary<string, string> Tools, string Runner);

// Each runner and external tool set has its own native .NET execution group.
internal static partial class DotNetTools
{
    internal const string Dimension = "tools";
    internal const string None = "none";
    internal const string Bundled = "bundled";

    internal static string Key(IEnumerable<string> names)
    {
        string[] sorted = DotNetRequiredTools.Names(names);
        return sorted.Length == 0 ? None : string.Join('+', sorted);
    }

    // The planned version of each declared tool from the candidate's committed configuration.
    internal static Dictionary<string, string> Planned(string[] names,
        IReadOnlyDictionary<string, string> versions)
    {
        var tools = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (string name in DotNetRequiredTools.Names(names))
        {
            if (!versions.TryGetValue(name, out string? version))
                throw new InvalidDataException("Missing planned version for external tool " +
                    name + ".");
            Version(name, version);
            tools.Add(name, version);
        }
        return tools;
    }

    // A compact object in ordinal name order, so equal tool sets carry equal dimensions.
    internal static string Serialize(Dictionary<string, string> tools)
    {
        using var stream = new MemoryStream();
        using (var writer = new Utf8JsonWriter(stream))
        {
            writer.WriteStartObject();
            foreach ((string name, string version) in tools.OrderBy(pair => pair.Key,
                         StringComparer.Ordinal))
                writer.WriteString(name, version);
            writer.WriteEndObject();
        }
        return System.Text.Encoding.UTF8.GetString(stream.ToArray());
    }

    // Execution reading applies the planning name and version rules to the dimension.
    internal static Dictionary<string, string> Parse(string dimension)
    {
        Dictionary<string, string> tools = JsonSerializer.Deserialize(dimension,
            TransferJson.Default.DictionaryStringString)
            ?? throw new InvalidDataException("Missing external tool dimension.");
        DotNetRequiredTools.Names(tools.Keys);
        foreach ((string name, string version) in tools)
            Version(name, version);
        if (Serialize(tools) != dimension)
            throw new InvalidDataException("Non-canonical external tool dimension.");
        return new(tools, StringComparer.Ordinal);
    }

    internal static void Version(string tool, string version)
    {
        if (tool == "npm" ? version != Bundled : !ExactVersion().IsMatch(version))
            throw new InvalidDataException("Malformed planned " + tool + " version '" +
                version + "'.");
    }

    // Package preset checks carry no tools and belong to the none group.
    internal static string Group(PlannedCheck check)
    {
        if (!check.Origins.SequenceEqual([CheckOrigin.NativeRetained]))
            return check.Work.Dimensions.ContainsKey(Dimension) ||
                check.Work.Runner != DotNetChecks.WindowsRunner
                ? throw new InvalidDataException("Unsupported package check execution group.")
                : None;
        if (!check.Work.Dimensions.TryGetValue(Dimension, out string? dimension))
            throw new InvalidDataException("Missing external tool dimension.");
        string tools = Key(Parse(dimension).Keys);
        return check.Work.Runner switch
        {
            DotNetChecks.WindowsRunner => tools,
            DotNetChecks.LinuxRunner when tools == None => "linux-none",
            _ => throw new InvalidDataException("Unsupported native .NET runner."),
        };
    }

    // Each distinct group in the plan with its planned versions, plus the default Windows group.
    internal static DotNetToolGroup[] Groups(CiPlan plan)
    {
        var groups = new SortedDictionary<string, DotNetToolGroup>(
            StringComparer.Ordinal)
        { [None] = new(None, [], DotNetChecks.WindowsRunner) };
        foreach (PlannedCheck check in plan.Checks)
        {
            string key = Group(check);
            Dictionary<string, string> tools = check.Work.Dimensions.TryGetValue(Dimension,
                out string? dimension) ? Parse(dimension) : [];
            if (groups.TryGetValue(key, out DotNetToolGroup? planned))
            {
                if (Serialize(planned.Tools) != Serialize(tools))
                    throw new InvalidDataException("External tool group " + key +
                        " has different planned versions.");
            }
            else groups.Add(key, new(key, tools, check.Work.Runner));
        }
        return groups.Values.ToArray();
    }

    internal static CiPlan Select(CiPlan plan, string key)
    {
        if (!Groups(plan).Any(group => group.Key == key))
            throw new InvalidDataException("Unknown planned external tool group: " + key);
        return plan with { Checks = plan.Checks.Where(check => Group(check) == key).ToArray() };
    }

    [GeneratedRegex("^[0-9]+\\.[0-9]+\\.[0-9]+$", RegexOptions.CultureInvariant)]
    private static partial Regex ExactVersion();
}
