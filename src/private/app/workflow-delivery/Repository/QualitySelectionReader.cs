using System.Text.Json;
using WorkflowDelivery.CI;
using WorkflowDelivery.Platform;
using static WorkflowDelivery.Repository.StrictYaml;

namespace WorkflowDelivery.Repository;

internal sealed record QualitySelection(string Preset, string SourcePath,
    VerificationPreset? Verification = null)
{
    // A verification declaration still shadows ancestors when it extends native-retained work.
    internal QualitySelection? NativeSelection => Verification is null ? this :
        Verification.NativePreset is { } preset ? new(preset, SourcePath) : null;
}

// Resolve the nearest declaration and its static preset in the same materialized revision.
internal sealed class QualitySelectionReader
{
    private const string FileName = "workflow-delivery.quality.yml";
    private readonly string root;
    private readonly Func<string, CancellationToken, Task<string?>> read;
    private readonly Dictionary<string, VerificationPreset> presets = new(StringComparer.Ordinal);

    internal QualitySelectionReader(string root)
        : this(root, async (path, token) =>
        {
            try
            {
                return await File.ReadAllTextAsync(Path.Combine(root, path), token);
            }
            catch (IOException error) when (error is FileNotFoundException or
                DirectoryNotFoundException)
            {
                return null;
            }
        })
    { }

    internal QualitySelectionReader(string root,
        Func<string, CancellationToken, Task<string?>> read)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(root);
        this.root = Path.TrimEndingDirectorySeparator(Path.GetFullPath(root));
        this.read = read;
    }

    internal async Task<QualitySelection?> ReadAsync(string manifestDirectory, string ecosystem,
        CancellationToken token)
    {
        QualitySelection? declared = await ReadDeclarationAsync(manifestDirectory, ecosystem,
            token);
        return declared is null ? null : await ResolveAsync(declared, ecosystem, token);
    }

    internal async Task<QualitySelection?> ReadDeclarationAsync(string manifestDirectory,
        string ecosystem, CancellationToken token)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(manifestDirectory);
        ArgumentException.ThrowIfNullOrWhiteSpace(ecosystem);
        RelativePath(manifestDirectory, allowDirectoryRoot: true);

        string directory = manifestDirectory == "." ? root : Path.Combine(root, manifestDirectory);
        if (!Directory.Exists(directory))
            throw new DirectoryNotFoundException("The manifest directory is not materialized.");

        while (true)
        {
            token.ThrowIfCancellationRequested();
            string path = Path.GetRelativePath(root, Path.Combine(directory, FileName))
                .Replace('\\', '/');
            // A bound committed reader distinguishes true absence from untracked files.
            string? content = await read(path, token);

            if (content is not null)
            {
                Dictionary<string, string> selections = ReadSelections(content, path);
                if (selections.TryGetValue(ecosystem, out string? preset))
                    return new(preset, path);
            }

            if (directory == root)
                return null;
            directory = Path.GetDirectoryName(directory)!;
        }
    }

    internal async Task<QualitySelection?> ReadNativeAsync(string directory, string ecosystem,
        CancellationToken token) => (await ReadAsync(directory, ecosystem, token))?.NativeSelection;

    private async Task<QualitySelection> ResolveAsync(QualitySelection selection, string ecosystem,
        CancellationToken token)
    {
        string name = selection.Preset;
        if (VerificationPreset.IsNative(ecosystem, name) ||
            !name.StartsWith(ecosystem + "/", StringComparison.Ordinal) ||
            name.Count(c => c == '/') != 1) return selection;
        ImpactPlanner.ValidatePath(name);
        if (!presets.TryGetValue(name, out VerificationPreset? preset))
        {
            string? text = await read(VerificationPreset.RegistrationPath(name), token);
            // Each caller retains its own admission check for unregistered preset names.
            if (text is null) return selection;
            try
            {
                using JsonDocument document = StrictJson.Parse(text);
                preset = document.RootElement.Deserialize(TransferJson.Default.VerificationPreset);
            }
            catch (JsonException exception)
            {
                throw new InvalidDataException("Invalid verification preset: " + name, exception);
            }
            if (preset is null || preset.Checks.Length == 0 || (preset.NativePreset is { } native &&
                !VerificationPreset.IsNative(ecosystem, native)))
                throw new InvalidDataException("Unresolved verification preset: " + name);
            presets.Add(name, preset);
        }
        return selection with { Verification = preset };
    }

    private static Dictionary<string, string> ReadSelections(string content, string sourcePath)
    {
        const string declaration = "quality-selection";
        Dictionary<string, object?> fields = Mapping(Parse(content, declaration, sourcePath),
            declaration, "schema", "ecosystems");
        if (Text(fields["schema"]) != "workflow-delivery/v3/quality-selection")
            throw new InvalidDataException("Invalid quality-selection schema.");
        Dictionary<string, object?> entries = Mapping(fields["ecosystems"], declaration);
        if (entries.Count == 0)
            throw new InvalidDataException("Quality selection requires ecosystem entries.");
        var selections = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach ((string ecosystem, object? selection) in entries)
        {
            selections.Add(ecosystem, Text(Mapping(selection, declaration, "preset")["preset"]));
        }
        return selections;
    }
}
