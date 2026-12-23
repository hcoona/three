using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Xml;
using Microsoft.Build.Construction;
using Microsoft.Build.Exceptions;
using Microsoft.Build.Framework;
using Tomlyn;
using Tomlyn.Model;
using Tomlyn.Parsing;
using YamlDotNet.Core;
using YamlDotNet.RepresentationModel;

namespace Eng;

internal enum FileRole { Ordinary, Project, Configuration, Deployment, Unresolved }

internal sealed record Inspection(FileRole Role, string? Name = null, bool IsTest = false,
    Diagnostic? Error = null, bool HidesIdentity = false)
{
    // A read failure might conceal an ID. A parsed manifest that lacks
    // the required name cannot, even when its role remains uncertain.
    public static Inspection Failed(Diagnostic reason, bool nameAbsent = false) =>
        new(FileRole.Unresolved, Error: reason, HidesIdentity: !nameAbsent &&
            reason.Code is "read-failed" or "unresolved-evidence" or "unsupported-format");
}

internal static partial class ProjectInspector
{
    private static readonly UTF8Encoding Utf8 = new(false, true);
    private static readonly Inspection Configuration = new(FileRole.Configuration);

    // Decode the declaration only after matching any deployment digest over
    // the original bytes. A UTF-8 signature is not part of the first key.
    private static string Decode(ReadOnlySpan<byte> bytes)
    {
        var bom = Encoding.UTF8.Preamble;
        return Utf8.GetString(bytes.StartsWith(bom) ? bytes[bom.Length..] : bytes);
    }

    public static bool Candidate(RepoPath path, StringComparison comparison = StringComparison.Ordinal)
    {
        var name = path.Name;
        return name.Equals("pyproject.toml", comparison) || name.Equals("package.json", comparison)
            || name.Equals("apm.yml", comparison) || name.EndsWith(".csproj", StringComparison.OrdinalIgnoreCase)
            || name.EndsWith(".gemspec", StringComparison.OrdinalIgnoreCase);
    }

    public static Inspection Inspect(RepoPath path, byte[] bytes, bool bundle = false,
        Func<RepoPath, byte[]?>? readSupportingFile = null)
    {
        try
        {
            return path.Name switch
            {
                "apm.yml" => Apm(path, Yaml(bytes), bundle),
                "pyproject.toml" => Python(path, Decode(bytes)),
                "package.json" => Node(path, bytes, readSupportingFile),
                _ when path.Name.EndsWith(".gemspec", StringComparison.OrdinalIgnoreCase) => Ruby(path, Decode(bytes)),
                _ when Candidate(path) => CSharp(path, bytes),
                _ => Inspection.Failed(new("unsupported-format", $"No inspector for '{path.Value}'.", path.Value)),
            };
        }
        catch (Exception ex) when (ex is JsonException or XmlException or InvalidProjectFileException
            or TomlException or YamlException
            or InvalidDataException or DecoderFallbackException
            // System.Text.Json also decodes property names and string values
            // lazily. Unpaired surrogate escapes can fail at that point.
            || (path.Name == "package.json" && ex is InvalidOperationException))
        {
            return Inspection.Failed(new("invalid-declaration", $"Invalid '{path.Value}'. {ex.Message}", path.Value));
        }
    }

    private static Inspection Uncertain(RepoPath path, bool nameAbsent) =>
        Inspection.Failed(new("unresolved-evidence", $"Cannot establish the role of '{path.Value}'.", path.Value),
            nameAbsent);

    private static Inspection Project(string? name, bool isTest = false) =>
        new(FileRole.Project, string.IsNullOrWhiteSpace(name) ? null : name, isTest);

    // RubyGems evaluates gemspecs. Recognize the entire small declaration
    // instead, never a fragment found in a string, a conditional or a comment.
    [GeneratedRegex("""\Arequire_relative "(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+"\z""")]
    private static partial Regex RubyImport();

    [GeneratedRegex("""
        \A Gem::Specification\.new\( "([A-Za-z0-9][A-Za-z0-9._-]*)"
        (?: ,[ ]+ &[A-Z][A-Za-z0-9_]*\.method\(:[a-z_][a-z_0-9]*\) )? \) \z
        """, RegexOptions.IgnorePatternWhitespace)]
    private static partial Regex RubyConstructor();

    private static Inspection Ruby(RepoPath path, string text)
    {
        var lines = text.Replace("\r\n", "\n", StringComparison.Ordinal).Split('\n')
            .Where(line => line != "" && !line.StartsWith('#')).ToArray();
        if (path.Name.EndsWith(".gemspec", StringComparison.Ordinal)
            && !text.Contains('\0') && (lines.Length == 1 || (lines.Length == 2 && RubyImport().IsMatch(lines[0]))))
        {
            var name = RubyConstructor().Match(lines[^1]).Groups[1].Value;
            if (name.Any(char.IsAsciiLetter))
            {
                return Project(name);
            }
        }
        return Inspection.Failed(new("unresolved-evidence",
            $"Expected a literal Gem::Specification constructor in '{path.Value}'.", path.Value));
    }

    private static Inspection CSharp(RepoPath path, byte[] bytes)
    {
        using var stream = new MemoryStream(bytes);
        using var reader = XmlReader.Create(stream, new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
        });
        // Read declarations without evaluating properties, resolving SDKs or loading imports.
        var root = ProjectRootElement.Create(reader);
        static bool TestSdk(string name) => name.Equals("MSTest.Sdk", StringComparison.OrdinalIgnoreCase);
        static bool TestReference(string? value) =>
            !string.IsNullOrWhiteSpace(value) && SdkReference.TryParse(value, out var sdk) && TestSdk(sdk.Name);
        static bool Unconditional(ProjectElement element) => string.IsNullOrWhiteSpace(element.Condition);

        var test = root.Sdk?.Split(';', StringSplitOptions.TrimEntries).Any(TestReference) == true
            || root.Children.OfType<ProjectSdkElement>().Any(s => Unconditional(s) && TestSdk(s.Name))
            || root.Imports.Any(i => Unconditional(i)
                && (i.Parent is not ProjectImportGroupElement group || Unconditional(group))
                && TestReference(i.Sdk))
            || root.PropertyGroups.Where(Unconditional)
                .SelectMany(g => g.Properties)
                .Any(p => p.Name.Equals("IsTestProject", StringComparison.OrdinalIgnoreCase)
                    && Unconditional(p) && p.Value.Trim().Equals("true", StringComparison.OrdinalIgnoreCase));
        return Project(Path.GetFileNameWithoutExtension(path.Name), test);
    }

    [GeneratedRegex(@"\A[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?\z")]
    private static partial Regex PythonName();

    [GeneratedRegex("[-_.]+")]
    private static partial Regex PythonSeparators();

    private static TomlTable? Table(TomlTable? parent, string key)
    {
        if (parent == null || !parent.TryGetValue(key, out var value))
        {
            return null;
        }

        return value as TomlTable ?? throw new InvalidDataException($"Expected a table for '{key}'.");
    }

    internal static TomlTable PythonManifest(string text)
    {
        // TomlTable alone can silently accept duplicate keys (Tomlyn #149).
        SyntaxParser.ParseStrict(text, validate: true);
        return TomlSerializer.Deserialize<TomlTable>(text)!;
    }

    private static Inspection Python(RepoPath path, string text)
    {
        var document = PythonManifest(text);
        var top = document.Keys;
        var tool = Table(document, "tool");
        var groups = Table(document, "dependency-groups");
        var project = Table(document, "project");
        var hatch = Table(Table(tool, "hatch"), "build");
        var hasTarget = Table(hatch, "targets") is { Count: > 0 };
        if (project == null)
        {
            if (hasTarget)
            {
                return Project(null);
            }
            return document.Count > 0 && top.All(k => k is "tool" or "dependency-groups")
                ? Configuration : Uncertain(path, nameAbsent: true);
        }

        string? normalized = null;
        if (project.TryGetValue("name", out var name))
        {
            if (name is not string id || !PythonName().IsMatch(id))
            {
                throw new InvalidDataException("Expected a valid Python distribution name.");
            }
            normalized = PythonSeparators().Replace(id, "-").ToLowerInvariant();
        }

        if (!hasTarget && tool != null && Table(tool, "uv") is { } uv
            && uv.TryGetValue("package", out var package) && package is false
            && !uv.ContainsKey("build-backend") && tool.Keys.Any(k => k != "uv")
            && groups is { Count: > 0 }
            && top.All(k => k is "project" or "tool" or "dependency-groups")
            && project.Keys.All(k => k is "name" or "version" or "requires-python"))
        {
            return Configuration;
        }

        return Project(normalized);
    }

    // Component identity is not a publishing check. Keep legacy uppercase
    // names and preserve the scope, but require URL-safe path segments.
    [GeneratedRegex(@"\A(?:@(?![._-])[A-Za-z0-9.!~*'()_-]+/|(?![._-]))[A-Za-z0-9.!~*'()_-]+\z")]
    private static partial Regex NodeName();

    // Recognize a direct local script and simple literal arguments only.
    [GeneratedRegex("""
        \A node [ \t]+ (?:\./)?
        (?: \.?[A-Za-z0-9_][A-Za-z0-9_.-]* / )*
        [A-Za-z0-9_][A-Za-z0-9_.-]* \.[cm]?[jt]s
        (?: [ \t]+ [A-Za-z0-9_./:=-]+ )* \z
        """, RegexOptions.IgnorePatternWhitespace)]
    private static partial Regex NodeEntry();

    private static Inspection Node(RepoPath path, byte[] bytes, Func<RepoPath, byte[]?>? readSupportingFile)
    {
        using var json = JsonDocument.Parse(Decode(bytes), new JsonDocumentOptions { AllowDuplicateProperties = false });
        var root = json.RootElement;
        if (root.ValueKind != JsonValueKind.Object)
        {
            throw new InvalidDataException("Expected a package object.");
        }

        var fields = root.EnumerateObject().Select(p => p.Name).ToHashSet(StringComparer.Ordinal);
        string? name = null;
        if (root.TryGetProperty("name", out var id))
        {
            if (id.ValueKind != JsonValueKind.String || id.GetString() is not { } value
                || !NodeName().IsMatch(value) || value.ToLowerInvariant() is "node_modules" or "favicon.ico")
            {
                throw new InvalidDataException("Expected a valid package name, optionally prefixed by @scope/.");
            }

            name = value;
        }

        if (fields.Overlaps(["exports", "bin", "main", "module", "types", "browser"]))
        {
            return Project(name);
        }

        var workspace = Configuration;
        if (root.TryGetProperty("scripts", out var scripts))
        {
            if (scripts.ValueKind != JsonValueKind.Object)
            {
                throw new InvalidDataException("Expected a scripts object.");
            }
            // Decode every start variant before testing for an entry point.
            var starts = scripts.EnumerateObject()
                .Where(p => p.Name == "start" || p.Name.StartsWith("start:", StringComparison.Ordinal))
                .Select(p => p.Value.ValueKind == JsonValueKind.String
                    ? p.Value.GetString()!.Trim() : throw new InvalidDataException("Expected a string start script."))
                .ToArray();
            if (starts.Any(NodeEntry().IsMatch))
            {
                return Project(name);
            }
            if (starts.Length > 0)
            {
                workspace = Uncertain(path, nameAbsent: name == null);
            }
        }

        string[] tooling = ["type", "devDependencies", "packageManager", "engines", "prettier", "eslintConfig"];
        if (root.TryGetProperty("private", out var privacy) && privacy.ValueKind == JsonValueKind.True
            && fields.IsSubsetOf(["name", "version", "private", "workspaces", "scripts", .. tooling]))
        {
            if (root.TryGetProperty("workspaces", out var workspaces))
            {
                var members = workspaces.ValueKind == JsonValueKind.Object && workspaces.TryGetProperty("packages", out var packages)
                    ? packages : workspaces;
                if (members.ValueKind != JsonValueKind.Array || members.EnumerateArray().Any(item =>
                        item.ValueKind != JsonValueKind.String || string.IsNullOrWhiteSpace(item.GetString())))
                {
                    return Uncertain(path, nameAbsent: name == null);
                }

                if (members.GetArrayLength() > 0)
                {
                    return workspace;
                }
            }

            // pnpm can select members without duplicating them in package.json.
            var settings = path.Parent.Join("pnpm-workspace.yaml");
            try
            {
                if (readSupportingFile?.Invoke(settings) is { } data && SelectsMembers(data))
                {
                    return workspace;
                }
            }
            catch (Exception ex) when (Paths.IsAccessError(ex) || ex is InvalidDataException or YamlException)
            {
                return Inspection.Failed(new("unresolved-evidence",
                    $"Cannot establish workspace membership from '{settings.Value}'. {ex.Message}", path.Value,
                    [settings.Value]), nameAbsent: name == null);
            }
        }

        if (name != null)
        {
            return Project(name);
        }

        return fields.Count > 0 && fields.IsSubsetOf(tooling)
            ? Configuration : Uncertain(path, nameAbsent: true);
    }

    private static bool SelectsMembers(byte[] bytes)
    {
        if (!Yaml(bytes).Children.TryGetValue("packages", out var node))
        {
            return false;
        }

        if (node is not YamlSequenceNode members || !members.Children.All(StringValue))
        {
            throw new InvalidDataException("Expected a list of workspace member patterns.");
        }

        return members.Children.Count > 0;
    }

    internal static YamlMappingNode Yaml(byte[] bytes) => Yaml(Decode(bytes));

    private static YamlMappingNode Yaml(string text)
    {
        var stream = new YamlStream();
        stream.Load(new StringReader(text));
        if (stream.Documents.Count != 1 || stream.Documents[0].RootNode is not YamlMappingNode root)
        {
            throw new InvalidDataException("Expected one YAML mapping.");
        }

        return root;
    }

    // APM accepts plain Markdown in an agent source directory. Explicit
    // front matter can instead describe a document, even in a .agent.md file.
    internal static bool IsAgent(byte[] bytes)
    {
        using var lines = new StringReader(Decode(bytes));
        if (lines.ReadLine()?.TrimEnd() != "---")
        {
            return true;
        }

        var header = new StringBuilder();
        while (lines.ReadLine() is { } line)
        {
            if (line.TrimEnd() == "---")
            {
                var text = header.ToString();
                if (string.IsNullOrWhiteSpace(text))
                {
                    return true;
                }

                var fields = Yaml(text).Children;
                return fields.Count == 0 || fields.Keys.OfType<YamlScalarNode>().Any(key =>
                    key.Value is "allowed-tools" or "argument-hint" or "color" or "description"
                        or "input" or "mcp_servers" or "model" or "name" or "tools");
            }

            header.AppendLine(line);
        }

        return true;
    }

    // YamlScalarNode.Value exposes the text even for nulls and numbers.
    // APM treats these plain values as non-strings. Quoting is significant.
    [GeneratedRegex("""
        \A(?:
            ~ | null | Null | NULL | true | True | TRUE | false | False | FALSE |
            yes | Yes | YES | no | No | NO | on | On | ON | off | Off | OFF |
            # Plain integers include octal and base-60 notation.
            [-+]?(?:0b[01_]+ | 0x[0-9a-fA-F_]+ | 0[0-7_]* | [1-9][0-9_]*(?::[0-5]?[0-9])*) |
            [-+]?(?:[0-9][0-9_]*\.[0-9_]*(?:[eE][-+][0-9]+)? |
                [0-9][0-9_]*(?::[0-5]?[0-9])+\.[0-9_]* | \.(?:inf|Inf|INF)) |
            \.[0-9][0-9_]*(?:[eE][-+][0-9]+)? | \.(?:nan|NaN|NAN) |
            [0-9]{4}-[0-9]{2}-[0-9]{2} |
            [0-9]{4}-[0-9]{1,2}-[0-9]{1,2}[Tt \t]+[0-9]{1,2}:[0-9]{2}:[0-9]{2}
                (?:\.[0-9]*)?(?:[ \t]*(?:Z|[-+][0-9]{1,2}(?::[0-9]{2})?))?
        )\z
        """, RegexOptions.IgnorePatternWhitespace)]
    private static partial Regex NonStringName();

    private static bool IsString(YamlScalarNode scalar)
    {
        if (!scalar.Tag.IsEmpty)
        {
            return scalar.Tag == "tag:yaml.org,2002:str";
        }

        return scalar.Style != ScalarStyle.Plain || !NonStringName().IsMatch(scalar.Value ?? "");
    }

    private static bool StringValue(YamlNode node) =>
        node is YamlScalarNode s && IsString(s) && !string.IsNullOrWhiteSpace(s.Value);

    private static bool ConsumerSettings(YamlMappingNode root)
    {
        static bool ValidTargets(YamlNode node) => node is YamlSequenceNode list
            ? list.Children.Count > 0 && list.Children.All(StringValue)
            : StringValue(node);

        static bool ValidGroups(YamlNode? node) => node == null || node is YamlMappingNode groups
            && groups.Children.All(pair => StringValue(pair.Key) && pair.Value is YamlSequenceNode);

        var fields = root.Children;
        fields.TryGetValue("targets", out var targets);
        fields.TryGetValue("target", out var legacy);
        fields.TryGetValue("dependencies", out var dependencies);
        fields.TryGetValue("devDependencies", out var devDependencies);

        // APM accepts either target spelling, but not both.
        if (targets != null && legacy != null)
        {
            return false;
        }

        var selected = targets ?? legacy;
        return (selected != null || dependencies != null || devDependencies != null)
            && (selected == null || ValidTargets(selected))
            && ValidGroups(dependencies) && ValidGroups(devDependencies);
    }

    public static Inspection DisputedBundle(RepoPath path, byte[] bytes, Diagnostic reason)
    {
        // Test whether even an authored bundle could contribute a name.
        // The disputed role itself remains unresolved.
        var possible = Inspect(path, bytes, bundle: true);
        return Inspection.Failed(reason, nameAbsent: possible.Name == null);
    }

    private static Inspection Apm(RepoPath path, YamlMappingNode root, bool bundle)
    {
        if (root.AllNodes.Any(n => !n.Anchor.IsEmpty))
        {
            throw new InvalidDataException("APM manifests cannot use YAML anchors or aliases.");
        }

        if (!bundle && ConsumerSettings(root))
        {
            return Configuration;
        }

        if (!root.Children.TryGetValue("name", out var name))
        {
            return bundle ? Project(null) : Uncertain(path, nameAbsent: true);
        }

        if (name is not YamlScalarNode scalar || !IsString(scalar))
        {
            throw new InvalidDataException("Expected a string APM package name.");
        }

        return bundle ? Project(scalar.Value) : Uncertain(path, nameAbsent: string.IsNullOrWhiteSpace(scalar.Value));
    }
}
