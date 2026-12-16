using System.ComponentModel;
using System.Diagnostics;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace EngineeringHarness;

internal sealed record Context(string[] Shared, Journey Journey,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    string[]? AdditionalJourneys);

[JsonSourceGenerationOptions(
    PropertyNamingPolicy = JsonKnownNamingPolicy.CamelCase, WriteIndented = true)]
[JsonSerializable(typeof(Context))]
[JsonSerializable(typeof(Impact))]
[JsonSerializable(typeof(Receipt))]
internal sealed partial class OutputJson : JsonSerializerContext;

internal static class Program
{
    private const string Usage = """
        EngineeringHarness context <journey|path>
        EngineeringHarness impact <accepted-ref>
        EngineeringHarness verify <journey|path> [--state <directory>]
        EngineeringHarness advise <journey|path> --state <directory>
        EngineeringHarness copilot-prompt <journey|path> --state <directory>
        Journeys: recovery (LA-REQ-011), overflow, projection, notifier, options, options-serial.
        Only notifier and options support disposable advisory state.
        Run from the repository root.
        """;

    private static int Main(string[] args) =>
        Run(args, Directory.GetCurrentDirectory(), Console.Out, Console.Error, Execute, Console.In);

    internal static int Run(string[] args, string root, TextWriter output, TextWriter error,
        Func<string[], int> execute, TextReader input)
    {
        try
        {
            switch (args)
            {
                case ["--help"] or ["-h"]:
                    output.WriteLine(Usage);
                    return 0;
                case ["impact", var reference] when !string.IsNullOrWhiteSpace(reference):
                    output.WriteLine(JsonSerializer.Serialize(Impact.Compare(root, reference),
                        OutputJson.Default.Impact));
                    return 0;
                case ["verify" or "advise" or "copilot-prompt", var key, "--state", var directory]
                    when !string.IsNullOrWhiteSpace(directory):
                    if (Journeys.Resolve(key) is not { Id: "options" or "notifier" } pilot)
                    {
                        error.WriteLine("Only options and notifier support --state.");
                        return 2;
                    }

                    var advisory = new Advisory(root, pilot, directory);
                    if (args[0] == "verify")
                        advisory.Track(() => Verify(pilot, root, output, error, execute));
                    else if (args[0] == "advise")
                        output.WriteLine(advisory.Read().Message);
                    else
                        output.WriteLine(CopilotPrompt.Respond(input, advisory));
                    return 0;
                case ["context" or "verify", var selector]:
                    var journey = Journeys.Resolve(selector);
                    if (journey is null)
                    {
                        error.WriteLine("No journey mapping for this selector.");
                        return 2;
                    }

                    if (args[0] == "context")
                    {
                        var context = new Context(Journeys.Shared, journey,
                            Journeys.AdditionalJourneys(selector, journey.Id));
                        output.WriteLine(JsonSerializer.Serialize(
                            context, OutputJson.Default.Context));
                        return 0;
                    }

                    Verify(journey, root, output, error, execute);
                    return 0;
                default:
                    error.WriteLine(Usage);
                    return 2;
            }
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or
            InvalidOperationException or Win32Exception or ArgumentException or JsonException or
            KeyNotFoundException)
        {
            error.WriteLine(ex.Message);
            return 1;
        }
    }

    private static void Verify(Journey journey, string root, TextWriter output, TextWriter error,
        Func<string[], int> execute)
    {
        foreach (var input in journey.Inputs)
        {
            if (!File.Exists(Path.Combine(root, input.File)))
            {
                throw new InvalidOperationException($"Incomplete: missing {input.File}.");
            }
        }

        var options = journey.Id == "options" ? new OptionsWitness(root, journey.Inputs) : null;
        DirectoryInfo? traces = null;
        try
        {
            foreach (var check in journey.Checks)
            {
                if (!check.Any(arg =>
                    arg.Contains(Journeys.TraceDirectory, StringComparison.Ordinal)))
                {
                    RunCheck(check);
                    continue;
                }

                if (journey.Id == "recovery" && !OperatingSystem.IsLinux())
                {
                    throw new InvalidOperationException("Workspace replay requires Linux.");
                }

                traces ??= Directory.CreateTempSubdirectory("engineering-harness-");
                if (check.Contains(NotifierTrace.Config))
                {
                    NotifierTrace.WriteConfig(traces.FullName);
                }

                RunCheck([.. check.Select(arg => arg.Replace(
                    Journeys.TraceDirectory, traces.FullName, StringComparison.Ordinal))]);
                if (journey.Id == "recovery")
                {
                    CheckReplayCases(root, traces.FullName);
                }
            }

            options?.Compare(traces, output);
        }
        finally
        {
            traces?.Delete(recursive: true);
        }

        void RunCheck(string[] command)
        {
            error.WriteLine($"> {string.Join(' ', command)}");
            var exitCode = execute(command);
            if (exitCode != 0)
            {
                var message = $"{command[0]} exited with {exitCode}.";
                // TLC distinguishes deadlock, safety and liveness violations from tool errors.
                if (command is ["python", "eng/scripts/tla.py", "tlc", ..] &&
                    exitCode is 11 or 12 or 13)
                {
                    throw new ContraryEvidenceException(message);
                }

                throw new InvalidOperationException(message);
            }
        }
    }

    private static void CheckReplayCases(string root, string traces)
    {
        // The adopted preset, not a second list in this app, owns the replay controls.
        using var preset = JsonDocument.Parse(File.ReadAllBytes(
            Path.Combine(root, Journeys.Preset)));
        var replay = preset.RootElement.GetProperty("checks").EnumerateArray().Single(check =>
            check.GetProperty("key").GetProperty("check").GetString() == "WorkspaceTraceReplay");
        var expected = replay.GetProperty("operation").GetProperty("expectedCases").EnumerateArray()
            .Select(item => item.GetString()).Order(StringComparer.Ordinal);
        using var report = JsonDocument.Parse(File.ReadAllBytes(
            Path.Combine(traces, "verification-cases.json")));
        var cases = report.RootElement.EnumerateArray();
        var observed = cases.Select(item => item.GetProperty("id").GetString());
        if (!cases.Any() || cases.Any(item => item.GetProperty("status").GetString() != "passed") ||
            !expected.SequenceEqual(observed.Order(StringComparer.Ordinal)))
        {
            throw new InvalidOperationException("Workspace replay cases incomplete or failed.");
        }
    }

    private static int Execute(string[] command)
    {
        var start = new ProcessStartInfo(command[0]) { UseShellExecute = false };
        if (command.Contains(NotifierTrace.Filter))
        {
            start.Environment.Remove("TG_BOT_TOKEN");
            start.Environment.Remove("TG_CHAT_ID");
        }

        foreach (var argument in command.Skip(1))
        {
            start.ArgumentList.Add(argument);
        }

        using var process = Process.Start(start)!;
        process.WaitForExit();
        return process.ExitCode;
    }
}
