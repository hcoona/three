using System.Diagnostics;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace LiteAgensh.Tests;

internal sealed class V2RunFixture : IDisposable
{
    private readonly string _root = Directory.CreateTempSubdirectory("lite-agensh-v2-").FullName;

    public string Repository => Path.Combine(_root, "repo");

    public string State => Path.Combine(_root, "state");

    public string Configuration => Path.Combine(_root, "run.yaml");

    public string Goal => Path.Combine(_root, "goal.md");

    public async Task PrepareAsync(string additionalYaml = "", bool autoCrlf = false)
    {
        Directory.CreateDirectory(Repository);
        await GitAsync("init", "--initial-branch=main").ConfigureAwait(false);
        // The host and the fixture must interpret files in this repository the same way.
        await GitAsync("config", "--local", "core.autocrlf", autoCrlf ? "true" : "false")
            .ConfigureAwait(false);
        await GitAsync("config", "user.name", "LiteAgensh Tests").ConfigureAwait(false);
        await GitAsync("config", "user.email", "tests@example.invalid").ConfigureAwait(false);
        await File.WriteAllTextAsync(Path.Combine(Repository, "seed.txt"), "original\n")
            .ConfigureAwait(false);
        await GitAsync("add", "seed.txt").ConfigureAwait(false);
        await GitAsync("commit", "-m", "Seed").ConfigureAwait(false);

        await File.WriteAllTextAsync(Goal, "# Test goal\n\nPreserve the operator checkout.\n")
            .ConfigureAwait(false);
        await File.WriteAllTextAsync(
                Configuration,
                "repositoryPath: repo\nstatePath: state\ngoalFile: goal.md\n" + additionalYaml
            )
            .ConfigureAwait(false);
    }

    public Task<Reply> InitAsync() => Application.ExecuteAsync(["init", "--config", Configuration]);

    public Task<Reply> CommandAsync(string verb) =>
        Application.ExecuteAsync([verb, "--state", State]);

    public Task<Reply> ToolAsync(string name, object arguments) =>
        Application.ExecuteAsync([
            "tool",
            "--state",
            State,
            "--name",
            name,
            "--json",
            JsonSerializer.Serialize(arguments),
        ]);

    public Task<string> GitAsync(params string[] arguments) => GitInAsync(Repository, arguments);

    public async Task<string> GitInAsync(string workingDirectory, params string[] arguments)
    {
        var start = new ProcessStartInfo("git")
        {
            WorkingDirectory = workingDirectory,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            UseShellExecute = false,
        };
        GitWorkspace.ClearRepositoryOverrides(start);
        start.Environment["GIT_CONFIG_NOSYSTEM"] = "1";
        start.Environment["GIT_CONFIG_GLOBAL"] = Path.Combine(_root, "gitconfig");
        start.Environment["GIT_TERMINAL_PROMPT"] = "0";
        foreach (var argument in arguments)
        {
            start.ArgumentList.Add(argument);
        }

        using var git = Process.Start(start)
            ?? throw new InvalidOperationException("Could not start Git.");
        var output = git.StandardOutput.ReadToEndAsync();
        var error = git.StandardError.ReadToEndAsync();
        await git.WaitForExitAsync().ConfigureAwait(false);
        var diagnostic = await error.ConfigureAwait(false);
        if (git.ExitCode != 0)
        {
            throw new InvalidOperationException(
                $"Git {arguments[0]} failed with exit code {git.ExitCode}: {diagnostic}"
            );
        }

        return (await output.ConfigureAwait(false)).Trim();
    }

    public SqliteConnection OpenDatabase(SqliteOpenMode mode = SqliteOpenMode.ReadOnly)
    {
        var connection = new SqliteConnection(
            new SqliteConnectionStringBuilder
            {
                DataSource = Path.Combine(State, "run.sqlite"),
                Mode = mode,
                Pooling = false,
                DefaultTimeout = 5,
            }.ToString()
        );
        connection.Open();
        return connection;
    }

    public object? Scalar(string sql)
    {
        using var connection = OpenDatabase();
        using var command = connection.CreateCommand();
        command.CommandText = sql;
        return command.ExecuteScalar();
    }

    public void Dispose()
    {
        if (OperatingSystem.IsWindows())
        {
            // Git for Windows marks loose objects read-only.
            var options = new EnumerationOptions
            {
                RecurseSubdirectories = true,
                AttributesToSkip = FileAttributes.ReparsePoint,
            };
            foreach (var file in new DirectoryInfo(_root).EnumerateFiles("*", options))
            {
                if (file.IsReadOnly)
                    file.IsReadOnly = false;
            }
        }
        Directory.Delete(_root, recursive: true);
    }
}
