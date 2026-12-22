using System.Text.Json;
using System.Text.Json.Nodes;
using Xunit;

namespace Hcoona.CodingAgentNotifier.Tests;

public sealed class UserHookConfigurationManagerTests
{
    [Fact]
    public void CopilotCliCleanupDeletesOnlyFullyOwnedVersionOneFiles()
    {
        using CliHookDirectory files = new();
        File.WriteAllText(files.Hook, LegacyHookFiles.CopilotCli(files.Binary));

        Assert.True(UserHookConfigurationManager.IsManagedCopilotCliHookFileInstalled(
            files.Hook, files.Binary));
        Assert.False(UserHookConfigurationManager.IsManagedCopilotCliHookFileInstalled(
            files.Hook, files.Binary + ".other"));

        var removed = UserHookConfigurationManager.UninstallManagedCopilotCliHookFile(files.Hook);
        Assert.True(removed.Applied, removed.Message);
        Assert.False(File.Exists(files.Hook));
        Assert.True(UserHookConfigurationManager.UninstallManagedCopilotCliHookFile(files.Hook)
            .Applied);
        Assert.False(File.Exists(files.Hook));
    }

    [Theory]
    [InlineData("version")]
    [InlineData("type")]
    [InlineData("command")]
    [InlineData("timeout-value")]
    [InlineData("explicit-null-timeout")]
    [InlineData("missing-timeout-sec")]
    [InlineData("marker")]
    [InlineData("event")]
    [InlineData("missing-event")]
    [InlineData("missing-surface")]
    [InlineData("foreign-surface")]
    public void CopilotCliValidationRequiresEachManagedField(string change)
    {
        using CliHookDirectory files = new();
        JsonObject document = JsonNode.Parse(LegacyHookFiles.CopilotCli(files.Binary))!.AsObject();
        JsonNode hooks = document["hooks"]!;
        JsonNode start = hooks["SessionStart"]![0]!;
        JsonNode prompt = hooks["UserPromptSubmit"]![0]!;
        JsonNode stop = hooks["Stop"]![0]!;
        switch (change)
        {
            case "version": document["version"] = 2; break;
            case "type": start["type"] = "shell"; break;
            case "command": prompt["command"] = start["command"]!.GetValue<string>(); break;
            case "timeout-value": stop["timeoutSec"] = 10; break;
            case "explicit-null-timeout": stop["timeout"] = null; break;
            case "missing-timeout-sec": start.AsObject().Remove("timeoutSec"); break;
            case "marker": start["env"]!["HCOONA_CODING_AGENT_NOTIFIER"] = "0"; break;
            case "event":
                prompt["env"]!["HCOONA_CODING_AGENT_NOTIFIER_EVENT"] = "SessionStart";
                break;
            case "missing-event":
                stop["env"]!.AsObject().Remove("HCOONA_CODING_AGENT_NOTIFIER_EVENT");
                break;
            case "missing-surface":
                start["env"]!.AsObject().Remove("HCOONA_CODING_AGENT_NOTIFIER_SURFACE");
                break;
            case "foreign-surface":
                stop["env"]!["HCOONA_CODING_AGENT_NOTIFIER_SURFACE"] = "other";
                break;
            default: throw new ArgumentOutOfRangeException(nameof(change));
        }

        File.WriteAllText(files.Hook, document.ToJsonString());
        Assert.False(UserHookConfigurationManager.IsManagedCopilotCliHookFileInstalled(
            files.Hook, files.Binary));
    }

    [Fact]
    public void CopilotCliCleanupPreservesForeignEntriesAcrossEvents()
    {
        using CliHookDirectory files = new();
        const string retained = """
            {
              "version": 1, "user": {"enabled": true},
              "hooks": {
                "Stop": [
                  {"type":"command", "command":"generic", "timeout":20,
                   "env":{"HCOONA_CODING_AGENT_NOTIFIER":"1"}},
                  {"type":"command", "command":"explicit null", "timeout":null, "timeoutSec":20,
                   "env":{"HCOONA_CODING_AGENT_NOTIFIER":"1"}},
                  {"type":"command", "command":"unknown surface", "timeoutSec":20,
                   "env":{"HCOONA_CODING_AGENT_NOTIFIER":"1",
                          "HCOONA_CODING_AGENT_NOTIFIER_SURFACE":"another-tool"}}
                ],
                "Notification": [
                  {"type":"command", "command":"custom", "options":[1,null,"two"],
                   "env":{"HCOONA_CODING_AGENT_NOTIFIER":"0",
                          "HCOONA_CODING_AGENT_NOTIFIER_SURFACE":"copilot-cli"}}
                ]
              }
            }
            """;
        JsonNode original = JsonNode.Parse(retained)!;
        JsonNode hooks = original["hooks"]!;
        hooks["Stop"]!.AsArray().Insert(1, JsonNode.Parse("""
            {"type":"command", "command":"old CLI", "timeoutSec":20,
             "env":{"HCOONA_CODING_AGENT_NOTIFIER":"1"}}
            """));
        hooks["Stop"]!.AsArray().Add(JsonNode.Parse("""
            {"type":"command", "command":"stale CLI", "timeout":10, "timeoutSec":10,
             "env":{"HCOONA_CODING_AGENT_NOTIFIER":"1",
                    "HCOONA_CODING_AGENT_NOTIFIER_SURFACE":"copilot-cli"}}
            """));
        hooks["Notification"]!.AsArray().Add(JsonNode.Parse("""
            {"type":"command", "command":"CLI without timeout",
             "env":{"HCOONA_CODING_AGENT_NOTIFIER":"1",
                    "HCOONA_CODING_AGENT_NOTIFIER_SURFACE":"copilot-cli"}}
            """));
        File.WriteAllText(files.Hook, original.ToJsonString());

        var result = UserHookConfigurationManager.UninstallManagedCopilotCliHookFile(files.Hook);

        Assert.True(result.Applied, result.Message);
        string remaining = File.ReadAllText(files.Hook);
        Assert.True(JsonNode.DeepEquals(JsonNode.Parse(retained), JsonNode.Parse(remaining)),
            remaining);
    }

    private sealed class CliHookDirectory : IDisposable
    {
        private readonly DirectoryInfo root = Directory.CreateTempSubdirectory();

        public string Binary => Path.Combine(root.FullName, "worker with spaces");

        public string Hook => Path.Combine(root.FullName, "coding-agent-notifier.json");

        public void Dispose() => root.Delete(recursive: true);
    }

    [Fact]
    public void UninstallManagedCopilotCliHookFilePreservesVersion2HookFile()
    {
        DirectoryInfo tempDirectory = Directory.CreateTempSubdirectory();

        try
        {
            string hookFilePath = Path.Combine(
                tempDirectory.FullName,
                AppConstants.CopilotCliHookFileName);
            const string OriginalContent =
                """
                {
                  "version": 2,
                  "hooks": {
                    "SessionStart": [
                      {
                        "type": "command",
                        "command": "managed session-start",
                        "timeoutSec": 10,
                        "env": {
                          "HCOONA_CODING_AGENT_NOTIFIER": "1",
                          "HCOONA_CODING_AGENT_NOTIFIER_SURFACE": "copilot-cli"
                        }
                      }
                    ],
                    "UserPromptSubmit": [
                      {
                        "type": "command",
                        "command": "managed user-prompt-submit",
                        "timeoutSec": 10,
                        "env": {
                          "HCOONA_CODING_AGENT_NOTIFIER": "1",
                          "HCOONA_CODING_AGENT_NOTIFIER_SURFACE": "copilot-cli"
                        }
                      }
                    ],
                    "Stop": [
                      {
                        "type": "command",
                        "command": "managed stop",
                        "timeoutSec": 20,
                        "env": {
                          "HCOONA_CODING_AGENT_NOTIFIER": "1",
                          "HCOONA_CODING_AGENT_NOTIFIER_SURFACE": "copilot-cli"
                        }
                      }
                    ]
                  }
                }
                """;
            File.WriteAllText(hookFilePath, OriginalContent);

            ConfigurationApplyResult uninstallResult =
                UserHookConfigurationManager.UninstallManagedCopilotCliHookFile(hookFilePath);

            Assert.False(uninstallResult.Applied);
            Assert.Contains("manual", uninstallResult.Message, StringComparison.OrdinalIgnoreCase);
            Assert.True(File.Exists(hookFilePath));
            Assert.Equal(OriginalContent, File.ReadAllText(hookFilePath));
        }
        finally
        {
            tempDirectory.Delete(recursive: true);
        }
    }

    [Fact]
    public void UninstallManagedCopilotCliHookFilePreservesHookFileWithoutVersion()
    {
        DirectoryInfo tempDirectory = Directory.CreateTempSubdirectory();

        try
        {
            string hookFilePath = Path.Combine(
                tempDirectory.FullName,
                AppConstants.CopilotCliHookFileName);
            const string OriginalContent =
                """
                {
                  "hooks": {
                    "SessionStart": [
                      {
                        "type": "command",
                        "command": "managed session-start",
                        "timeoutSec": 10,
                        "env": {
                          "HCOONA_CODING_AGENT_NOTIFIER": "1",
                          "HCOONA_CODING_AGENT_NOTIFIER_SURFACE": "copilot-cli"
                        }
                      }
                    ],
                    "UserPromptSubmit": [
                      {
                        "type": "command",
                        "command": "managed user-prompt-submit",
                        "timeoutSec": 10,
                        "env": {
                          "HCOONA_CODING_AGENT_NOTIFIER": "1",
                          "HCOONA_CODING_AGENT_NOTIFIER_SURFACE": "copilot-cli"
                        }
                      }
                    ],
                    "Stop": [
                      {
                        "type": "command",
                        "command": "managed stop",
                        "timeoutSec": 20,
                        "env": {
                          "HCOONA_CODING_AGENT_NOTIFIER": "1",
                          "HCOONA_CODING_AGENT_NOTIFIER_SURFACE": "copilot-cli"
                        }
                      }
                    ]
                  }
                }
                """;
            File.WriteAllText(hookFilePath, OriginalContent);

            ConfigurationApplyResult uninstallResult =
                UserHookConfigurationManager.UninstallManagedCopilotCliHookFile(hookFilePath);

            Assert.False(uninstallResult.Applied);
            Assert.Contains("manual", uninstallResult.Message, StringComparison.OrdinalIgnoreCase);
            Assert.True(File.Exists(hookFilePath));
            Assert.Equal(OriginalContent, File.ReadAllText(hookFilePath));
        }
        finally
        {
            tempDirectory.Delete(recursive: true);
        }
    }
}
