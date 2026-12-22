using System.Text.Json;
using System.Text.Json.Nodes;

namespace Hcoona.CodingAgentNotifier;

internal static class UserHookConfigurationManager
{
    public static HookRemoval? PlanLocalRemoval(string hookFilePath)
        => PlanRemoval(hookFilePath, copilotCli: false);

    public static ConfigurationApplyResult UninstallManagedCopilotCliHookFile(string hookFilePath)
    {
        try
        {
            HookRemoval? removal = PlanRemoval(hookFilePath, copilotCli: true);
            if (removal is null)
            {
                return new(true, "No managed Copilot CLI hook entries were found.");
            }

            removal.Apply();
            return new(true, $"Removed legacy Copilot CLI hooks: {hookFilePath}");
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
            or InvalidOperationException or JsonException)
        {
            return new(false,
                $"Cannot clean up Copilot CLI hooks at '{hookFilePath}': {ex.Message}");
        }
    }

    public static bool IsManagedCopilotCliHookFileInstalled(
        string hookFilePath,
        string installedBinaryPath)
    {
        try
        {
            JsonObject document = ParseHookFile(File.ReadAllText(hookFilePath));
            return document["version"]?.GetValue<int>() == 1
                && HasEntry("SessionStart", "session-start", 10)
                && HasEntry("UserPromptSubmit", "user-prompt-submit", 10)
                && HasEntry("Stop", "stop", 20);

            bool HasEntry(string eventName, string command, int timeout)
                => document["hooks"]?[eventName] is JsonArray entries
                    && entries.OfType<JsonObject>().Any(entry =>
                        IsManaged(entry)
                        && IsCopilotCliSurface(entry)
                        && !entry.ContainsKey("timeout")
                        && entry["timeoutSec"]?.GetValue<int>() == timeout
                        && entry["type"]?.GetValue<string>() == "command"
                        && entry["command"]?.GetValue<string>() ==
                            $"\"{installedBinaryPath}\" hook {command}"
                        && entry["env"]?[AppConstants.ManagedHookEventEnvironmentVariable]
                            ?.GetValue<string>() == eventName);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
            or InvalidOperationException or JsonException or FormatException)
        {
            return false;
        }
    }

    private static HookRemoval? PlanRemoval(string path, bool copilotCli)
    {
        string original;
        try
        {
            original = File.ReadAllText(path);
        }
        catch (Exception ex) when (ex is FileNotFoundException or DirectoryNotFoundException)
        {
            return null;
        }

        JsonObject document = ParseHookFile(original);
        if (copilotCli && document["version"]?.GetValue<int>() != 1)
        {
            throw new InvalidOperationException(
                "Unsupported or missing Copilot CLI hook schema version. "
                + "Review the file manually before removing managed entries.");
        }

        if (document["hooks"] is null)
        {
            return null;
        }

        JsonObject hooks = document["hooks"]!.AsObject();
        bool changed = false;
        foreach ((string name, JsonNode? items) in hooks.ToArray())
        {
            if (!copilotCli && name is not ("SessionStart" or "UserPromptSubmit"
                or "PreToolUse" or "Stop"))
            {
                continue;
            }

            if (items is null)
            {
                continue;
            }

            JsonArray entries = items.AsArray();
            int originalCount = entries.Count;
            for (int index = entries.Count - 1; index >= 0; index--)
            {
                if (entries[index] is JsonObject entry && IsManaged(entry)
                    && (!copilotCli || IsCopilotCliSurface(entry) || IsLegacyCliEntry(entry)))
                {
                    entries.RemoveAt(index);
                }
            }

            if (originalCount != entries.Count)
            {
                changed = true;
                if (entries.Count == 0)
                {
                    hooks.Remove(name);
                }
            }
        }

        if (!changed)
        {
            return null;
        }

        // A mixed file must stay registered. A file with only extra metadata
        // still belongs to the user but no longer needs the registration.
        bool delete = hooks.Count == 0 && document.Count == (copilotCli ? 2 : 1);
        return new HookRemoval(
            path,
            original,
            delete ? null : document.ToJsonString(AppJsonSerializerContext.Default.Options),
            KeepRegistration: hooks.Count != 0);
    }

    private static JsonObject ParseHookFile(string content)
        => JsonNode.Parse(content, documentOptions: new() { AllowDuplicateProperties = false })
            as JsonObject ?? throw new JsonException("Expected a hook file object.");

    private static bool IsManaged(JsonObject entry)
        => entry["env"]?[AppConstants.ManagedHookEnvironmentVariable]?.GetValue<string>()
            == AppConstants.ManagedHookEnvironmentValue;

    private static bool IsCopilotCliSurface(JsonObject entry)
        => entry["env"]?[AppConstants.ManagedHookSurfaceEnvironmentVariable]?.GetValue<string>()
            == AppConstants.ManagedHookCopilotCliSurfaceValue;

    private static bool IsLegacyCliEntry(JsonObject entry)
        => entry["timeoutSec"] is not null
            && !entry.ContainsKey("timeout")
            && !entry["env"]!.AsObject().ContainsKey(
                AppConstants.ManagedHookSurfaceEnvironmentVariable);

    internal sealed record HookRemoval(
        string Path,
        string Original,
        string? Replacement,
        bool KeepRegistration)
    {
        internal void Apply()
        {
            if (File.ReadAllText(Path) != Original)
            {
                throw new IOException($"Hook file changed during cleanup: {Path}");
            }

            if (Replacement is null)
            {
                File.Delete(Path);
            }
            else
            {
                AtomicTextFileWriter.WriteAllText(Path, Replacement);
            }
        }
    }
}
