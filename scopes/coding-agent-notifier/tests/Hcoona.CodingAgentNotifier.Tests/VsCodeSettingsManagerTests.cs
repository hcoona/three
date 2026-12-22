using System.Text.Json;
using System.Text.Json.Nodes;
using Xunit;

namespace Hcoona.CodingAgentNotifier.Tests;

public sealed class VsCodeSettingsManagerTests
{
    [Fact]
    public void StaleRemovalLeavesEditedSettingsAndOffersOnlyAReviewCandidate()
    {
        DirectoryInfo root = Directory.CreateTempSubdirectory();
        try
        {
            string path = Path.Combine(root.FullName, "settings.json");
            string hook = Path.Combine(root.FullName, "old.hooks.json");
            File.WriteAllText(path, $$"""
                {
                  // The disabled absolute alias is still ours.
                  "chat.hookFilesLocations": {
                    {{JsonSerializer.Serialize(hook)}}: false,
                    "~/other.hooks.json": true,
                  },
                  "editor.fontSize": 14
                }
                """);
            ConfigurationPlanResult plan = VsCodeSettingsManager.PlanUnregisterHookFile(path, hook);
            VsCodeSettingsWritePlan write = Assert.IsType<VsCodeSettingsWritePlan>(plan.WritePlan);
            const string Edited = """{ "editor.fontSize": 18 }""";
            File.WriteAllText(path, Edited);

            ConfigurationApplyResult result = VsCodeSettingsManager.ApplyWritePlan(
                write, "2026-03-15T04:40:01.000Z");

            Assert.False(result.Applied);
            Assert.Equal(Edited, File.ReadAllText(path));
            Assert.NotNull(result.CandidatePath);
            Assert.Equal(Path.Join(root.FullName, "settings.2026-03-15T044001.000Z.candidate.json"),
                result.CandidatePath);
            FileAssertions.AssertOwnerOnlyFileMode(result.CandidatePath);
            JsonNode? candidate = JsonNode.Parse(File.ReadAllText(result.CandidatePath));
            Assert.True(JsonNode.DeepEquals(candidate, JsonNode.Parse("""
                {
                  "chat.hookFilesLocations": { "~/other.hooks.json": true },
                  "editor.fontSize": 14
                }
                """)));
        }
        finally
        {
            root.Delete(recursive: true);
        }
    }
}
