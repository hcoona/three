using System.Text.Json;
using System.Xml;
using System.Xml.Linq;

namespace EngineeringHarness;

internal static class NotifierTrace
{
    internal const string Test = "Hcoona.CodingAgentNotifier.Tests.UserCommandServiceTests." +
        "UpgradeCleansLocalAndRetriesAfterSettingsFailure";
    internal const string Filter = "-p:VSTestTestCaseFilter=FullyQualifiedName=" + Test;
    internal const string Config = Journeys.TraceDirectory + "/InstallationReplay.cfg";
    private const string Prefix = "InstallationTrace ";
    private static readonly string[] Checkpoints =
        ["BeforeUpgrade", "UpgradeFailed", "Upgraded", "Uninstalled"];
    private static readonly string[] Fields =
        ["binary", "legacy", "hook", "extension", "desktop", "server", "edit", "queue"];

    internal static void WriteConfig(string directory)
    {
        try
        {
            var report = Directory.EnumerateFiles(directory, "*.trx", SearchOption.AllDirectories)
                .Single();
            XNamespace trx = "http://microsoft.com/schemas/VisualStudio/TeamTest/2010";
            var result = XDocument.Load(report).Descendants(trx + "UnitTestResult").Single();
            var text = result.Descendants(trx + "StdOut").Single().Value.Trim();
            if ((string?)result.Attribute("testName") != Test ||
                (string?)result.Attribute("outcome") != "Passed" ||
                !text.StartsWith(Prefix, StringComparison.Ordinal))
            {
                throw new InvalidOperationException("Expected the passing migration scenario.");
            }

            var trace = JsonElement.Parse(text[Prefix.Length..],
                new JsonDocumentOptions { AllowDuplicateProperties = false });
            using var config = File.CreateText(Path.Combine(directory, Path.GetFileName(Config)));
            config.WriteLine("CONSTANT Fault = \"none\"");
            foreach (var name in Checkpoints)
            {
                var sample = trace.GetProperty(name);
                var present = Fields.Where(key => sample.GetProperty(key).GetBoolean())
                    .Select(key => $"\"{key}\"");
                config.WriteLine($"CONSTANT {name} = {{{string.Join(", ", present)}}}");
            }

            config.WriteLine("SPECIFICATION ReplaySpec\nPROPERTY Spec Complete\nINVARIANT Matches");
        }
        catch (Exception ex) when (ex is XmlException or JsonException or KeyNotFoundException
            or InvalidOperationException)
        {
            throw new InvalidOperationException("Incomplete: expected a full notifier trace.", ex);
        }
    }
}
