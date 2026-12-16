using System.Diagnostics;
using System.Text;
using System.Text.Json.Serialization;

namespace EngineeringHarness;

internal sealed record Change(string Status, string Path, string? Journey, string Role,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    string[]? AdditionalJourneys = null);

internal sealed record Impact(
    string Baseline, List<Change> Review, List<Change> Implementation, List<Change> Unmapped)
{
    internal static Impact Compare(string directory, string reference)
    {
        var root = Git(directory, "rev-parse", "--show-toplevel").TrimEnd('\r', '\n');
        var baseline = Git(root, "rev-parse", "--verify", "--end-of-options",
            reference + "^{commit}").TrimEnd('\r', '\n');
        var report = new Impact(baseline, [], [], []);

        // Keep both sides of moves: the deleted path can be the last link to an obligation.
        var delta = Git(root, "diff", "--name-status", "-z", "--no-renames", "--no-relative",
            "--no-ext-diff", "--no-textconv", "--ignore-submodules=none", baseline, "--");
        var fields = delta.Split('\0', StringSplitOptions.RemoveEmptyEntries);
        for (var i = 0; i < fields.Length; i += 2)
        {
            report.Add(fields[i], fields[i + 1]);
        }

        var untracked = Git(root, "ls-files", "--others", "--exclude-standard", "-z");
        foreach (var path in untracked.Split('\0', StringSplitOptions.RemoveEmptyEntries))
        {
            report.Add("?", path);
        }

        return report;
    }

    private void Add(string status, string path)
    {
        var (journey, role) = Journeys.Classify(path);
        var group = role switch
        {
            "implementation" => Implementation,
            "unmapped" => Unmapped,
            _ => Review,
        };
        group.Add(new(status, path, journey, role, Journeys.AdditionalJourneys(path, journey)));
    }

    private static string Git(string directory, params string[] arguments)
    {
        var start = new ProcessStartInfo("git")
        {
            WorkingDirectory = directory,
            UseShellExecute = false,
            RedirectStandardOutput = true,
            StandardOutputEncoding = new UTF8Encoding(false, true),
            ArgumentList = { "--no-pager", "--no-lazy-fetch", "--no-replace-objects" },
        };
        foreach (var argument in arguments)
        {
            start.ArgumentList.Add(argument);
        }

        using var git = Process.Start(start)!;
        var output = git.StandardOutput.ReadToEnd();
        git.WaitForExit();
        if (git.ExitCode != 0)
        {
            throw new InvalidOperationException($"git {arguments[0]} failed ({git.ExitCode}).");
        }

        return output;
    }
}
