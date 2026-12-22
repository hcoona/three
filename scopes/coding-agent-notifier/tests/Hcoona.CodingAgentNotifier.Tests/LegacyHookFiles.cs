using System.Text.Json;

namespace Hcoona.CodingAgentNotifier.Tests;

// On-disk input from before Local was retired, independent of the cleanup code.
internal static class LegacyHookFiles
{
    public static string Local(string binary) => $$"""
        {
          "hooks": {
            "SessionStart": [{
              "type": "command", "command": {{Command(binary, "session-start")}}, "timeout": 10,
              "env": {
                "HCOONA_CODING_AGENT_NOTIFIER": "1",
                "HCOONA_CODING_AGENT_NOTIFIER_EVENT": "SessionStart"
              }
            }],
            "UserPromptSubmit": [{
              "type": "command", "command": {{Command(binary, "user-prompt-submit")}},
              "timeout": 10,
              "env": {
                "HCOONA_CODING_AGENT_NOTIFIER": "1",
                "HCOONA_CODING_AGENT_NOTIFIER_EVENT": "UserPromptSubmit"
              }
            }],
            "PreToolUse": [{
              "type": "command", "command": {{Command(binary, "pre-tool-use")}}, "timeout": 20,
              "env": {
                "HCOONA_CODING_AGENT_NOTIFIER": "1",
                "HCOONA_CODING_AGENT_NOTIFIER_EVENT": "PreToolUse"
              }
            }],
            "Stop": [{
              "type": "command", "command": {{Command(binary, "stop")}}, "timeout": 20,
              "env": {
                "HCOONA_CODING_AGENT_NOTIFIER": "1",
                "HCOONA_CODING_AGENT_NOTIFIER_EVENT": "Stop"
              }
            }]
          }
        }
        """;

    public static string CopilotCli(string binary) => $$"""
        {
          "version": 1,
          "hooks": {
            "SessionStart": [{
              "type": "command", "command": {{Command(binary, "session-start")}}, "timeoutSec": 10,
              "env": {
                "HCOONA_CODING_AGENT_NOTIFIER": "1",
                "HCOONA_CODING_AGENT_NOTIFIER_EVENT": "SessionStart",
                "HCOONA_CODING_AGENT_NOTIFIER_SURFACE": "copilot-cli"
              }
            }],
            "UserPromptSubmit": [{
              "type": "command", "command": {{Command(binary, "user-prompt-submit")}},
              "timeoutSec": 10,
              "env": {
                "HCOONA_CODING_AGENT_NOTIFIER": "1",
                "HCOONA_CODING_AGENT_NOTIFIER_EVENT": "UserPromptSubmit",
                "HCOONA_CODING_AGENT_NOTIFIER_SURFACE": "copilot-cli"
              }
            }],
            "Stop": [{
              "type": "command", "command": {{Command(binary, "stop")}}, "timeoutSec": 20,
              "env": {
                "HCOONA_CODING_AGENT_NOTIFIER": "1",
                "HCOONA_CODING_AGENT_NOTIFIER_EVENT": "Stop",
                "HCOONA_CODING_AGENT_NOTIFIER_SURFACE": "copilot-cli"
              }
            }]
          }
        }
        """;

    private static string Command(string binary, string verb)
        => JsonSerializer.Serialize($"\"{binary}\" hook {verb}");
}
