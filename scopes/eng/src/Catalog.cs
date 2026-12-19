using System.Text.Json;
using System.Text.Json.Serialization;

namespace Eng;

internal sealed record Component(string PrimaryProject, string[] AdditionalProjects, Dictionary<string, string> Contracts);
internal sealed record Group(Dictionary<string, Component> Components, string[] Projects);
internal sealed record JointContract(string[] Participants, string[] Projects);
internal sealed record Catalog(Dictionary<string, Component> Components, Dictionary<string, Group> Groups,
    Dictionary<string, JointContract> JointContracts);

internal static class SnapshotJson
{
    private static readonly JsonSerializerOptions Options = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        AllowDuplicateProperties = false,
        RespectNullableAnnotations = true,
        RespectRequiredConstructorParameters = true,
        UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,
    };

    public static T Decode<T>(ReadOnlySpan<byte> bytes) where T : class =>
        JsonSerializer.Deserialize<T>(bytes, Options) ?? throw new JsonException($"Expected a {typeof(T).Name} object.");
}

internal static class CatalogReader
{
    internal const string Export = "repo/verification/catalog/Export.pkl";

    public static async Task<Catalog> ReadAsync(string root, RunProcess run)
    {
        var result = await run(root, "pkl", "eval", "--no-project", "--root-dir", ".",
            "--allowed-modules", "pkl:,file:", "--allowed-resources", "^$", Export);
        if (result.ExitCode != 0)
        {
            var stage = result.ExitCode is int code ? $"Pkl evaluation exited with {code}." : "Pkl could not complete.";
            throw new InvalidDataException($"{stage} {result.Error}".TrimEnd());
        }

        return Decode(result.Output);
    }

    internal static Catalog Decode(ReadOnlySpan<byte> bytes)
    {
        var catalog = SnapshotJson.Decode<Catalog>(bytes);
        ValidateComponents(catalog.Components);
        foreach (var (path, group) in catalog.Groups)
        {
            ValidatePath(path);
            if (group is null)
            {
                throw new JsonException($"Missing group at '{path}'.");
            }

            if (group.Components.Count == 0)
            {
                throw new JsonException($"Group '{path}' needs a direct component.");
            }

            ValidateComponents(group.Components);
            ValidateProjects(group.Projects, null);
        }

        foreach (var (path, contract) in catalog.JointContracts)
        {
            ValidatePath(path);
            if (contract is null || contract.Participants.Length < 2 ||
                contract.Participants.Any(string.IsNullOrWhiteSpace) ||
                contract.Participants.Distinct(StringComparer.Ordinal).Count() != contract.Participants.Length)
            {
                throw new JsonException($"Joint contract '{path}' needs distinct component references.");
            }

            ValidateProjects(contract.Projects, null);
        }

        return catalog;
    }

    private static void ValidateComponents(Dictionary<string, Component> components)
    {
        foreach (var (path, component) in components)
        {
            ValidatePath(path);
            if (component is null)
            {
                throw new JsonException($"Missing component at '{path}'.");
            }

            ValidatePath(component.PrimaryProject);
            if (component.PrimaryProject.StartsWith("tests/", StringComparison.Ordinal))
            {
                throw new JsonException($"Primary project of '{path}' is inside its test tree.");
            }

            ValidateProjects(component.AdditionalProjects, component.PrimaryProject);
            foreach (var (kind, audience) in component.Contracts)
            {
                if (kind is not ("app" or "lib" or "apm") || audience is not ("private" or "public"))
                {
                    throw new JsonException($"Invalid '{kind}' contract for '{path}'.");
                }
            }
        }
    }

    private static void ValidateProjects(string[] projects, string? primary)
    {
        var paths = new HashSet<string>(StringComparer.Ordinal);
        foreach (var path in projects)
        {
            ValidatePath(path);
            if (primary is null && !path.StartsWith("tests/", StringComparison.Ordinal))
            {
                throw new JsonException($"Verification project '{path}' must be under tests/.");
            }

            if (path == primary || !paths.Add(path))
            {
                throw new JsonException($"Repeated project path '{path}'.");
            }
        }
    }

    private static void ValidatePath(string path)
    {
        if (string.IsNullOrWhiteSpace(path) || path.IndexOfAny([':', '\\', '\0']) >= 0
            || path.Split('/').Any(part => part is "" or "." or ".."))
        {
            throw new JsonException($"Invalid relative catalog path '{path}'.");
        }
    }
}
