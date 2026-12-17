using System.Security.Cryptography;
using YamlDotNet.Core;
using YamlDotNet.RepresentationModel;

namespace Eng;

internal sealed class BundleEvidenceException(RepoPath file, Exception cause)
    : IOException($"{file.Value}: {cause.Message}", cause)
{
    public string EvidencePath => file.Value;
}

// APM owns lock validation. Only exact project-relative file records can
// establish a deployment. Directory entries never exempt a subtree.
internal sealed class Deployments
{
    private readonly Dictionary<RepoPath, string?> records = [];
    public Diagnostic? Error { get; private set; }

    public bool Contains(RepoPath path) => records.ContainsKey(path);

    public static Deployments Load(Paths paths)
    {
        var result = new Deployments();
        var file = paths.Resolve(new("apm.lock.yaml"));
        if (file.Missing)
        {
            return result;
        }

        try
        {
            var root = ProjectInspector.Yaml(paths.Read(file));
            if (!root.Children.TryGetValue("deployments", out var node))
            {
                return result;
            }

            if (node is not YamlSequenceNode deployments)
            {
                throw new InvalidDataException("Expected a deployments sequence.");
            }

            foreach (var item in deployments.Children)
            {
                if (item is not YamlMappingNode entry)
                {
                    throw new InvalidDataException("Expected a deployment record.");
                }

                if (Field(entry, "kind") != "project-relative")
                {
                    continue;
                }

                var path = Field(entry, "value");
                if (string.IsNullOrWhiteSpace(path) || !result.records.TryAdd(new(path), Field(entry, "content_hash")))
                {
                    throw new InvalidDataException("Missing or repeated deployment path.");
                }
            }
        }
        catch (Exception ex) when (Paths.IsAccessError(ex) || ex is InvalidDataException or YamlException)
        {
            result.Error = new("unresolved-evidence", $"Cannot read APM deployment records. {ex.Message}", file.Path.Value);
        }

        return result;
    }

    private static string? Field(YamlMappingNode entry, string name) =>
        entry.Children.TryGetValue(name, out var node) && node is YamlScalarNode scalar ? scalar.Value : null;

    // Only the package's own authored files establish a bundle. A directory
    // marker in the lock says nothing about unrecorded children.
    public bool HasBundle(Paths paths, RepoPath parent)
    {
        bool Authored(Location file, bool agent = false)
        {
            if (file.Missing || file.Directory)
            {
                return false;
            }

            if (file.Error is { } error)
            {
                throw new IOException(error.Message);
            }

            try
            {
                if (!Contains(file.Path))
                {
                    return !agent || ProjectInspector.IsAgent(paths.Read(file));
                }

                if (Match(file.Path, paths.Read(file))?.Error is { } mismatch)
                {
                    throw new InvalidDataException(mismatch.Message);
                }

                return false;
            }
            catch (Exception ex) when (Paths.IsAccessError(ex) || ex is InvalidDataException or YamlException)
            {
                throw new BundleEvidenceException(file.Path, ex);
            }
        }

        // Check every relevant deployment even after finding an authored
        // primitive. A disputed copy must not depend on directory order.
        var bundle = Authored(paths.Resolve(parent.Join("SKILL.md")));

        void InspectPrimitives(RepoPath folder, bool recursive, params string[] suffixes)
        {
            var pending = new Stack<RepoPath>();
            pending.Push(folder);
            while (pending.TryPop(out var directory))
            {
                foreach (var path in paths.Children(directory))
                {
                    var name = path.Name;
                    var suffix = suffixes.FirstOrDefault(s => name.EndsWith(s, StringComparison.Ordinal));
                    if (!recursive && suffix == null)
                    {
                        continue;
                    }

                    var file = paths.Resolve(path);
                    if (file.Error is { } error)
                    {
                        throw new IOException(error.Message);
                    }

                    if (recursive && file.Directory)
                    {
                        pending.Push(file.Path);
                    }
                    else if (suffix != null)
                    {
                        // Only agent files need their front matter inspected.
                        bundle |= Authored(file, agent: suffix is ".agent.md" or ".md");
                    }
                }
            }
        }

        InspectPrimitives(parent, recursive: false, ".agent.md", ".prompt.md", ".instructions.md");
        InspectPrimitives(parent.Join("hooks"), recursive: false, ".json");
        var skills = paths.Children(parent.Join("skills"));
        if (paths.OptionalDirectory(parent.Join(".apm")) is { } primitives)
        {
            // APM can compile nested instructions locally even when installing
            // the package would not copy them into another workspace.
            InspectPrimitives(primitives.Join("hooks"), recursive: false, ".json");
            InspectPrimitives(primitives.Join("prompts"), recursive: false, ".prompt.md");
            InspectPrimitives(primitives.Join("instructions"), recursive: true, ".instructions.md");
            InspectPrimitives(primitives.Join("agents"), recursive: true, ".md");
            skills = skills.Concat(paths.Children(primitives.Join("skills")));
        }

        foreach (var skill in skills)
        {
            if (paths.OptionalDirectory(skill) is { } directory)
            {
                bundle |= Authored(paths.Resolve(directory.Join("SKILL.md")));
            }
        }

        return bundle;
    }

    public Inspection? Match(RepoPath path, byte[] bytes)
    {
        if (Error != null)
        {
            return Inspection.Failed(Error);
        }

        if (!records.TryGetValue(path, out var expected))
        {
            return null;
        }

        var actual = "sha256:" + Convert.ToHexStringLower(SHA256.HashData(bytes));
        return actual == expected ? new(FileRole.Deployment)
            : Inspection.Failed(new("unresolved-evidence", "APM deployment digest is missing or differs from the file.",
                path.Value, ["apm.lock.yaml"]));
    }
}
