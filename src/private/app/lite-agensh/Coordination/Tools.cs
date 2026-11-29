using System.Text.Json;
using System.Text.Json.Nodes;
using ModelContextProtocol.Protocol;

namespace LiteAgensh;

internal sealed record ToolField(string Name, string Type = "string", bool Required = false)
{
    internal bool Accepts(JsonNode? node) =>
        Type switch
        {
            "integer" => IsInteger(node),
            "boolean" => node?.GetValueKind() is JsonValueKind.True or JsonValueKind.False,
            "array" => node is JsonArray items && items.All(IsInteger),
            "string" => node?.GetValueKind() == JsonValueKind.String,
            _ => throw new InvalidOperationException($"Unknown schema type {Type}."),
        };

    private static bool IsInteger(JsonNode? node) =>
        node?.GetValueKind() == JsonValueKind.Number
        && long.TryParse(
            node.ToJsonString(),
            System.Globalization.CultureInfo.InvariantCulture,
            out _
        );

    internal JsonObject Schema()
    {
        var result = new JsonObject { ["type"] = Type };
        if (Type == "array")
            result["items"] = new JsonObject { ["type"] = "integer" };
        return result;
    }
}

internal sealed class ToolDescription(string name, string description, params ToolField[] fields)
{
    private readonly Dictionary<string, ToolField> properties = fields.ToDictionary(
        f => f.Name,
        StringComparer.Ordinal
    );
    private readonly string name = name;
    private readonly string description = description;
    private static readonly ToolField Action = new("action", Required: true);
    private static readonly ToolField Id = new("id", "integer");
    private static readonly ToolField Cursor = new("cursor", "integer");
    private static readonly ToolField PageSize = new("limit", "integer");
    private static readonly ToolDescription[] Catalog =
    [
        new("org_status", "Read the common goal, members and active claims."),
        new(
            "task_mutate",
            "Create, update, comment on or close a task.",
            Action,
            Id,
            new("title"),
            new("body")
        ),
        new(
            "task_query",
            "Read one task with comments and claims, or page through tasks.",
            Id,
            new("state"),
            new("query"),
            Cursor,
            PageSize
        ),
        new(
            "message_post",
            "Post to the team or one peer. A reply stays in its original conversation.",
            new("to", Required: true),
            new("body", Required: true),
            new("replyTo", "integer"),
            new("urgent", "boolean")
        ),
        new(
            "message_query",
            "Read visible messages. Filter by conversation, root thread or text.",
            new("channel"),
            new("threadSeq", "integer"),
            new("query"),
            Cursor,
            PageSize
        ),
        new(
            "context_publish",
            "Publish a FACT, OBSERVED, FAIL, CLAIM or PATCH_SUMMARY. A claim needs a workLabel.",
            new("type", Required: true),
            new("summary", Required: true),
            new("detail"),
            new("workLabel"),
            new("ttlSeconds", "integer"),
            new("replacesSeq", "integer")
        ),
        new(
            "context_query",
            "Use recent for current summaries, search for full-history FTS5, or expand with "
            + "exact seqs.",
            new("mode", Required: true),
            new("query"),
            new("seqs", "array"),
            Cursor,
            PageSize
        ),
        new(
            "proposal_mutate",
            "Open, update, comment, review (approve or revoke) or request_integrate. Supply "
            + "the observed Git head for review and integration.",
            Action,
            Id,
            new("title"),
            new("body"),
            new("head"),
            new("decision")
        ),
        new(
            "proposal_query",
            "Read proposals, versioned patches, reviews and check outcomes.",
            Id,
            new("status"),
            Cursor,
            PageSize
        ),
    ];

    internal static List<Tool> List() =>
        Catalog
            .Select(t => new Tool
            {
                Name = t.name,
                Description = t.description,
                InputSchema = JsonSerializer.SerializeToElement(t.Schema()),
            })
            .ToList();

    internal static void Validate(string name, JsonObject input)
    {
        var tool = Catalog.SingleOrDefault(t => t.name == name)
            ?? throw new RunError("invalid", "Unknown collaboration tool.");
        if (tool.properties.Values.Any(field => field.Required && !input.ContainsKey(field.Name)))
            throw new RunError("invalid", "Missing required tool argument.");
        foreach (var (key, value) in input)
        {
            if (!tool.properties.TryGetValue(key, out var field) || !field.Accepts(value))
                throw new RunError("invalid", $"Unknown or invalid argument {key}.");
        }
    }

    private JsonObject Schema()
    {
        var entries = new JsonObject();
        var required = new JsonArray();
        foreach (var field in properties.Values)
        {
            entries[field.Name] = field.Schema();
            if (field.Required)
                required.Add(field.Name);
        }
        return new()
        {
            ["type"] = "object",
            ["properties"] = entries,
            ["required"] = required,
            ["additionalProperties"] = false,
        };
    }
}

internal static class Arguments
{
    internal static string? Str(this JsonObject input, string key) => (string?)input[key];

    internal static string Require(this JsonObject input, string key) =>
        input.Str(key) is { } value && !string.IsNullOrWhiteSpace(value)
            ? value
            : throw new RunError("invalid", $"{key} is required.");

    internal static long? Num(this JsonObject input, string key) =>
        input[key] is { } value
            ? long.Parse(value.ToJsonString(), System.Globalization.CultureInfo.InvariantCulture)
            : null;

    internal static long Id(this JsonObject input) =>
        input.Num("id") ?? throw new RunError("invalid", "Expected an id.");

    internal static int Limit(this JsonObject input)
    {
        long limit = input.Num("limit") ?? 20;
        return limit is >= 1 and <= 100
            ? (int)limit
            : throw new RunError("invalid", "limit must be between 1 and 100.");
    }

    internal static JsonObject Page(List<JsonObject> rows, int limit, string key)
    {
        long? next = rows.Count > limit ? rows[limit - 1].Num(key) : null;
        return new() { ["items"] = Wire.Array(rows.Take(limit)), ["nextCursor"] = next };
    }
}
