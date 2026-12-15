using System.Diagnostics;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace EngineeringHarness.Tests;

// Impact launches Git itself, so isolate its environment as well as the fixture's.
// Only use in non-parallel tests.
internal sealed class IsolatedGit : IDisposable
{
    private readonly string root;
    private readonly Dictionary<string, string?> saved = Environment.GetEnvironmentVariables()
        .Keys.Cast<string>()
        .Where(key => key.StartsWith("GIT_", StringComparison.OrdinalIgnoreCase))
        .Union(["GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "GIT_ATTR_NOSYSTEM", "XDG_CONFIG_HOME"],
            StringComparer.Ordinal)
        .ToDictionary(key => key, Environment.GetEnvironmentVariable, StringComparer.Ordinal);

    internal IsolatedGit(string root)
    {
        this.root = root;
        foreach (var key in saved.Keys)
            Environment.SetEnvironmentVariable(key, null);
        // Keep user-level ignore and attribute files out of the working-tree comparison.
        Environment.SetEnvironmentVariable("XDG_CONFIG_HOME", root);
        Environment.SetEnvironmentVariable("GIT_ATTR_NOSYSTEM", "1");
        Environment.SetEnvironmentVariable("GIT_CONFIG_NOSYSTEM", "1");
        Environment.SetEnvironmentVariable("GIT_CONFIG_GLOBAL", Path.Join(root, ".git", "unused"));
    }

    internal string Run(params string[] arguments)
    {
        var start = new ProcessStartInfo("git")
        {
            WorkingDirectory = root,
            UseShellExecute = false,
            RedirectStandardOutput = true,
            ArgumentList =
            {
                "--no-pager",
                "-c", "user.name=Harness Tests",
                "-c", "user.email=fixture@example.invalid",
            },
        };
        foreach (var argument in arguments)
            start.ArgumentList.Add(argument);
        using var git = Process.Start(start)!;
        var output = git.StandardOutput.ReadToEnd();
        git.WaitForExit();
        Assert.AreEqual(0, git.ExitCode, $"git {arguments[0]} failed.");
        return output.Trim();
    }

    public void Dispose()
    {
        foreach (var (key, value) in saved)
            Environment.SetEnvironmentVariable(key, value);
    }
}
