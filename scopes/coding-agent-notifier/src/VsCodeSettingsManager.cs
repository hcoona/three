using System.Text.Json;

namespace Hcoona.CodingAgentNotifier;

internal static class VsCodeSettingsManager
{
    private static readonly AppJsonSerializerContext ReadContext = new(
        new JsonSerializerOptions(AppJsonSerializerContext.Default.Options)
        {
            ReadCommentHandling = JsonCommentHandling.Skip,
            AllowTrailingCommas = true,
            AllowDuplicateProperties = false,
        });

    public static ConfigurationPlanResult PlanUnregisterHookFile(
        string settingsPath,
        string hookFilePath)
    {
        string original;
        VsCodeUserSettingsDocument settings;
        try
        {
            original = File.ReadAllText(settingsPath);
            settings = JsonSerializer.Deserialize(original, ReadContext.VsCodeUserSettingsDocument)
                ?? throw new JsonException("Expected a VS Code settings object.");
        }
        catch (Exception ex) when (ex is FileNotFoundException or DirectoryNotFoundException)
        {
            return new(true, $"VS Code settings already absent: {settingsPath}");
        }
        catch (Exception ex) when (
            ex is IOException or JsonException or UnauthorizedAccessException)
        {
            return new(false, $"Cannot read VS Code settings at '{settingsPath}': {ex.Message}");
        }

        Dictionary<string, bool>? locations = settings.ChatHookFilesLocations;
        if (locations is null || !RemoveLocations(locations, hookFilePath))
        {
            return new(true, $"No managed Local registration in: {settingsPath}");
        }

        if (locations.Count == 0)
        {
            settings.ChatHookFilesLocations = null;
        }

        return new(
            true,
            $"Planned Local hook registration removal: {settingsPath}",
            new VsCodeSettingsWritePlan(
                settingsPath,
                JsonSerializer.Serialize(
                    settings, AppJsonSerializerContext.Default.VsCodeUserSettingsDocument),
                original));
    }

    internal static ConfigurationApplyResult ApplyWritePlan(
        VsCodeSettingsWritePlan writePlan,
        string timestamp)
    {
        string path = writePlan.SettingsPath;
        try
        {
            if (File.ReadAllText(path) != writePlan.OriginalContent)
            {
                return new(false, $"VS Code settings changed after planning: {path}",
                    TryWriteCandidateFile(writePlan, timestamp));
            }

            AtomicTextFileWriter.WriteAllText(path, writePlan.SerializedSettings);
            return new(true, $"Removed Local hook registration from: {path}");
        }
        catch (Exception ex) when (
            ex is IOException or UnauthorizedAccessException or NotSupportedException)
        {
            return new(false, $"Failed to update VS Code settings at '{path}': {ex.Message}",
                TryWriteCandidateFile(writePlan, timestamp));
        }
    }

    private static bool RemoveLocations(Dictionary<string, bool> locations, string hookFilePath)
    {
        string fullPath = Path.GetFullPath(hookFilePath);
        string? homeRelative = GetSupportedHookFileLocation(fullPath);
        string normalized = fullPath.Replace('\\', '/');
        StringComparison comparison = OperatingSystem.IsWindows()
            ? StringComparison.OrdinalIgnoreCase
            : StringComparison.Ordinal;
        bool removed = false;
        foreach (string location in locations.Keys.ToArray())
        {
            if (location.Equals(homeRelative, comparison)
                || location.Equals(fullPath, comparison)
                || location.Equals(normalized, comparison))
            {
                removed |= locations.Remove(location);
            }
        }

        return removed;
    }

    private static string? GetSupportedHookFileLocation(string hookFilePath)
    {
        string home = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        if (string.IsNullOrEmpty(home))
        {
            throw new InvalidOperationException(
                "Cannot resolve the home directory for Local cleanup.");
        }

        string relative = Path.GetRelativePath(home, hookFilePath).Replace('\\', '/');
        return Path.IsPathRooted(relative) || relative is "." or ".."
            || relative.StartsWith("../", StringComparison.Ordinal)
            ? null
            : $"~/{relative}";
    }

    private static string? TryWriteCandidateFile(VsCodeSettingsWritePlan plan, string timestamp)
    {
        string path = plan.SettingsPath;
        string suffix = timestamp.Replace(":", string.Empty, StringComparison.Ordinal);
        string candidate = Path.ChangeExtension(
            path, $".{suffix}.candidate{Path.GetExtension(path)}");
        try
        {
            using StreamWriter writer = new(AppFileSystem.CreateNewFile(candidate));
            writer.Write(plan.SerializedSettings);
            return candidate;
        }
        catch (Exception ex) when (
            ex is IOException or UnauthorizedAccessException or NotSupportedException)
        {
            return null;
        }
    }
}
