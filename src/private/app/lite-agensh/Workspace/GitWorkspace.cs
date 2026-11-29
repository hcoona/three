using System.ComponentModel;
using System.Diagnostics;
using System.Text;
using System.Text.Json.Nodes;

namespace LiteAgensh;

internal sealed class GitWorkspace(string repositoryPath)
{
    private static readonly TimeSpan GitTimeout = TimeSpan.FromSeconds(15);
    private static readonly StringComparison PathComparison = OperatingSystem.IsWindows()
        ? StringComparison.OrdinalIgnoreCase
        : StringComparison.Ordinal;

    private readonly string disabledHooks = Path.Combine(
        Path.GetTempPath(),
        $"lite-agensh-hooks-{Guid.NewGuid():N}"
    );

    public string InitializeBase(RunConfig config)
    {
        if (!Path.Exists(repositoryPath))
        {
            if (!config.CreateRepository)
            {
                throw new RunError("git", "The configured repository does not exist.");
            }

            var parent = Path.GetDirectoryName(Path.TrimEndingDirectorySeparator(repositoryPath))!;
            var staging = Path.Combine(parent, $".lite-agensh-init-{Guid.NewGuid():N}");
            Directory.CreateDirectory(staging);
            try
            {
                Require(Run(staging, "init"), "initialize the repository");
                Require(
                    Run(
                        staging,
                        "-c",
                        "commit.gpgSign=false",
                        "-c",
                        "user.name=LiteAgensh",
                        "-c",
                        "user.email=lite-agensh@localhost",
                        "commit",
                        "--allow-empty",
                        "-m",
                        "Initialize repository"
                    ),
                    "create the initial commit"
                );
                // Rename cannot seed a repository that appeared at the configured path.
                Directory.Move(staging, repositoryPath);
            }
            finally
            {
                if (Directory.Exists(staging))
                {
                    Directory.Delete(staging, recursive: true);
                }
            }
        }

        // A directory inside an unrelated checkout cannot act as the configured repository.
        var location = Run(repositoryPath, "rev-parse", "--show-toplevel");
        if (location.ExitCode == 0)
        {
            if (!SamePath(location.Output.TrimEnd('\r', '\n'), repositoryPath))
            {
                throw new RunError(
                    "git",
                    "The configured path is not the root of its Git checkout."
                );
            }
        }
        else if (
            Require(
                    Run(repositoryPath, "rev-parse", "--is-bare-repository"),
                    "identify the repository"
                )
                .Trim() != "true"
        )
        {
            throw new RunError("git", "The configured path is not a Git repository.");
        }

        return Resolve(config.BaseRevision);
    }

    public void Create(RunContext run, IEnumerable<string> peers)
    {
        var createdRefs = new List<string>();
        var createdTrees = new JsonArray();
        try
        {
            CreateRef(run.TargetRef, run.BaseCommit);
            createdRefs.Add(run.TargetRef);
            foreach (var peer in peers)
            {
                var branch = run.PeerBranch(peer);
                var reference = $"refs/heads/{branch}";
                CreateRef(reference, run.BaseCommit);
                createdRefs.Add(reference);
                AddWorktree(createdTrees, run.PeerPath(peer), reference, branch);
            }

            AddWorktree(createdTrees, run.CheckPath, null, run.BaseCommit);
            run.Store.Write(db => db.SetMeta("workspace_worktrees", createdTrees.ToJsonString()));
        }
        catch (Exception creationError)
        {
            var errors = new List<Exception> { creationError };
            foreach (JsonObject tree in createdTrees.Cast<JsonObject>().Reverse())
            {
                try
                {
                    RemoveWorktree(tree);
                }
                catch (Exception error) when (error is RunError or IOException)
                {
                    errors.Add(error);
                }
            }

            foreach (var reference in createdRefs.AsEnumerable().Reverse())
            {
                try
                {
                    DeleteRef(reference, run.BaseCommit);
                }
                catch (Exception error) when (error is RunError or IOException)
                {
                    errors.Add(error);
                }
            }

            if (errors.Count > 1)
            {
                throw new RunError(
                    "git",
                    string.Join(Environment.NewLine, errors.Select(error => error.Message))
                );
            }

            throw;
        }
    }

    public string Resolve(string revision) =>
        Require(
                Run(
                    repositoryPath,
                    "rev-parse",
                    "--verify",
                    "--end-of-options",
                    $"{revision}^{{commit}}"
                ),
                $"resolve commit {revision}"
            )
            .Trim();

    public string ResolveTarget(RunContext run) => ResolveRef(run.TargetRef);

    public string ResolvePeer(RunContext run, string peer) =>
        ResolveRef($"refs/heads/{run.PeerBranch(peer)}");

    public bool IsAncestor(string ancestor, string descendant)
    {
        var result = Run(repositoryPath, "merge-base", "--is-ancestor", ancestor, descendant);
        return result.ExitCode switch
        {
            0 => true,
            1 => false,
            _ => throw GitError("determine commit ancestry", result),
        };
    }

    public IDisposable Guard(params (string Ref, string Oid)[] refs) =>
        Prepare(refs.Select(item => $"verify {item.Ref} {item.Oid}"), refs);

    internal RefTransaction PrepareUpdate(string reference, string from, string to) =>
        Prepare([$"update {reference} {to} {from}"], [(reference, from)]);

    public JsonObject ProposalDiff(RunContext run, string head)
    {
        var target = ResolveTarget(run);
        var mergeBase = MergeBase(target, head);
        var patch = Require(
            Run(repositoryPath, "diff", "--no-ext-diff", "--no-textconv", mergeBase, head, "--"),
            "compute the proposal patch"
        );
        return new JsonObject
        {
            ["targetOid"] = target,
            ["baseOid"] = mergeBase,
            ["headOid"] = head,
            ["patch"] = patch,
        };
    }

    internal string MergeBase(string target, string head)
    {
        var result = Run(repositoryPath, "merge-base", "--all", target, head);
        if (
            result.ExitCode == 1
            || (
                result.ExitCode == 0
                && result
                    .Output.Split(
                        '\n',
                        StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries
                    )
                    .Length != 1
            )
        )
        {
            throw new RunError(
                "ambiguous_base",
                "The proposal and target must have exactly one merge base."
            );
        }

        return Require(result, "find all merge bases").Trim();
    }

    internal string PrepareCandidate(RunContext run, string target, string head)
    {
        var mergeBase = MergeBase(target, head);
        if (mergeBase == head)
        {
            throw new RunError(
                "already_landed",
                "The proposal head is already in the target history."
            );
        }

        if (mergeBase == target)
        {
            return head;
        }

        Checkout(run, target);
        var merge = Run(
            run.CheckPath,
            "-c",
            "user.name=LiteAgensh",
            "-c",
            "user.email=lite-agensh@localhost",
            "merge",
            "--no-ff",
            "--no-edit",
            "--no-gpg-sign",
            "--no-autostash",
            "--no-verify-signatures",
            head
        );
        if (merge.ExitCode != 0)
        {
            var conflicts = Require(
                Run(run.CheckPath, "ls-files", "--unmerged", "-z"),
                "inspect merge conflicts"
            );
            Require(
                Run(run.CheckPath, "reset", "--hard", target),
                "reset the check worktree after a failed merge"
            );
            if (conflicts.Length != 0)
            {
                throw new RunError("conflict", "The proposal conflicts with the target.");
            }

            throw GitError("prepare the integration merge", merge);
        }

        var parents = Require(
                Run(run.CheckPath, "rev-list", "--parents", "-n", "1", "HEAD"),
                "inspect the integration commit"
            )
            .Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);
        if (parents.Length != 3 || parents[1] != target || parents[2] != head)
        {
            throw new RunError("git", "The integration commit does not have the expected parents.");
        }

        return parents[0];
    }

    internal bool TouchesProtectedPath(string target, string candidate, string[] patterns)
    {
        if (patterns.Length == 0)
        {
            return false;
        }

        var pathspecs = patterns.Select(pattern => $":(top,glob){pattern}");
        return Require(
                Run(
                    repositoryPath,
                    [
                        "diff",
                        "--no-ext-diff",
                        "--no-textconv",
                        "--no-renames",
                        "--name-only",
                        "-z",
                        target,
                        candidate,
                        "--",
                        .. pathspecs,
                    ]
                ),
                "inspect the protected net diff"
            ).Length != 0;
    }

    internal string ResolveTree(string commit) =>
        Require(
                Run(repositoryPath, "rev-parse", "--verify", $"{commit}^{{tree}}"),
                "resolve the check input tree"
            )
            .Trim();

    internal void Checkout(RunContext run, string commit)
    {
        var path = run.CheckPath;
        var tree = OwnedWorktrees(run)
            .OfType<JsonObject>()
            .SingleOrDefault(item =>
                item["ref"] is null && SamePath(item["path"]!.GetValue<string>(), path)
            );
        if (tree is null)
        {
            throw new RunError("git", "The run does not own its configured check worktree.");
        }

        ValidateWorktree(tree, ReadWorktrees(), allowMissing: false);
        Require(
            Run(path, "checkout", "--force", "--detach", "--no-recurse-submodules", commit),
            "detach the check worktree"
        );
        Require(
            Run(path, "reset", "--hard", "--no-recurse-submodules", commit),
            "reset the check worktree"
        );
        Require(Run(path, "clean", "-ffdx"), "clean generated check files");
    }

    public void ValidateWorkspace(RunContext run)
    {
        ResolveTarget(run);
        foreach (var peer in run.Config.PeerIds)
            ResolvePeer(run, peer);
        ValidateOwnedWorktrees(run);
    }

    private JsonArray ValidateOwnedWorktrees(RunContext run)
    {
        var trees = OwnedWorktrees(run);
        var registered = ReadWorktrees();
        foreach (JsonObject tree in trees.Cast<JsonObject>())
            ValidateWorktree(tree, registered, allowMissing: false);
        return trees;
    }

    public JsonObject CaptureCleanup(RunContext run, IEnumerable<string> peers, string finalOid)
    {
        var trees = ValidateOwnedWorktrees(run);
        var target = ResolveTarget(run);
        if (target != finalOid)
        {
            throw new RunError("stale", "The target has moved since final verification.");
        }

        var refs = new JsonObject { [run.TargetRef] = target };
        foreach (var peer in peers)
        {
            refs[$"refs/heads/{run.PeerBranch(peer)}"] = ResolvePeer(run, peer);
        }

        return new JsonObject { ["refs"] = refs, ["worktrees"] = trees };
    }

    public void Cleanup(RunContext run, JsonObject intent)
    {
        var refs = intent["refs"]!.AsObject();
        var worktrees = intent["worktrees"]!.AsArray();
        if (!refs.ContainsKey(run.TargetRef))
        {
            throw new RunError("git", "The cleanup intent does not name the run target.");
        }

        foreach (var (reference, oid) in refs)
        {
            var current = TryResolveRef(reference);
            if (current is not null && current != oid!.GetValue<string>())
            {
                throw new RunError("stale", $"The cleanup ref {reference} has changed.");
            }
        }

        var registered = ReadWorktrees();
        foreach (JsonObject tree in worktrees.Cast<JsonObject>())
        {
            ValidateWorktree(tree, registered, allowMissing: true);
        }

        foreach (JsonObject tree in worktrees.Cast<JsonObject>())
        {
            RemoveWorktree(tree);
        }

        // Delete the target last. An interrupted cleanup can distinguish an absent
        // ref from a new or changed ref without consulting the current worktree.
        foreach (var (reference, oid) in refs.OrderBy(item => item.Key == run.TargetRef))
        {
            DeleteRef(reference, oid!.GetValue<string>());
        }
    }

    private static JsonArray OwnedWorktrees(RunContext run) =>
        run.Store.Read(db => JsonNode.Parse(db.Meta("workspace_worktrees") ?? "null") as JsonArray)
        ?? throw new RunError("git", "The initialized worktree ownership record is missing.");

    private void CreateRef(string reference, string oid) =>
        Require(
            Run(
                repositoryPath,
                "update-ref",
                "--no-deref",
                reference,
                oid,
                new string('0', oid.Length)
            ),
            $"create {reference}"
        );

    private void DeleteRef(string reference, string expected)
    {
        if (TryResolveRef(reference) is null)
        {
            return;
        }

        using var deletion = Prepare([$"delete {reference} {expected}"], [(reference, expected)]);
        deletion.Commit();
    }

    private void AddWorktree(JsonArray created, string path, string? reference, string start)
    {
        if (Path.Exists(path))
        {
            throw new RunError("git", $"The worktree path already exists: {path}");
        }

        Require(
            reference is null
                ? Run(repositoryPath, "worktree", "add", "--detach", "--", path, start)
                : Run(repositoryPath, "worktree", "add", "--", path, start),
            $"create worktree {path}"
        );

        var worktree = new JsonObject { ["path"] = path, ["ref"] = reference };
        created.Add(worktree);
        var gitDir = AbsoluteGitDir(path);
        worktree["gitDir"] = gitDir;
        var token = Guid.NewGuid().ToString("N");
        using (
            var marker = new StreamWriter(
                new FileStream(Path.Combine(gitDir, "lite-agensh-owner"), FileMode.CreateNew)
            )
        )
        {
            marker.Write(token);
        }

        worktree["token"] = token;
    }

    private void RemoveWorktree(JsonObject tree)
    {
        if (ValidateWorktree(tree, ReadWorktrees(), allowMissing: true))
        {
            var path = tree["path"]!.GetValue<string>();
            Require(
                Run(repositoryPath, "worktree", "remove", "--force", "--", path),
                $"remove worktree {path}"
            );
        }
    }

    private bool ValidateWorktree(JsonObject tree, List<Worktree> registered, bool allowMissing)
    {
        var path = tree["path"]!.GetValue<string>();
        var reference = tree["ref"]?.GetValue<string>();
        var worktree = registered.FirstOrDefault(item => SamePath(item.Path, path));
        if (worktree is null || (!allowMissing && !Directory.Exists(path)))
        {
            if (allowMissing && !Path.Exists(path))
            {
                return false;
            }

            throw new RunError("git", $"The registered run worktree is missing: {path}");
        }

        var gitDir = tree["gitDir"]?.GetValue<string>();
        if (
            worktree.Bare
            || worktree.Reference != reference
            || (
                gitDir is not null
                && Directory.Exists(path)
                && !SamePath(AbsoluteGitDir(path), gitDir)
            )
            || (
                tree["token"] is JsonNode token
                && !OwnsAdministrativeDirectory(gitDir!, token.GetValue<string>())
            )
            || (
                reference is not null
                && registered.Any(item => item.Reference == reference && !SamePath(item.Path, path))
            )
        )
        {
            throw new RunError("git", $"The worktree ownership has changed: {path}");
        }

        return true;
    }

    private static bool OwnsAdministrativeDirectory(string gitDir, string token)
    {
        var marker = Path.Combine(gitDir, "lite-agensh-owner");
        return File.Exists(marker) && File.ReadAllText(marker) == token;
    }

    private string AbsoluteGitDir(string path) =>
        Require(Run(path, "rev-parse", "--absolute-git-dir"), "identify the worktree")
            .TrimEnd('\r', '\n');

    private List<Worktree> ReadWorktrees()
    {
        var result = new List<Worktree>();
        var output = Require(
            Run(repositoryPath, "worktree", "list", "--porcelain", "-z"),
            "list registered worktrees"
        );
        foreach (var entry in output.Split("\0\0", StringSplitOptions.RemoveEmptyEntries))
        {
            var fields = entry.Split('\0', StringSplitOptions.RemoveEmptyEntries);
            if (fields.Length == 0 || !fields[0].StartsWith("worktree ", StringComparison.Ordinal))
            {
                throw new RunError("git", "Git returned an invalid worktree registration.");
            }

            var branch = fields.FirstOrDefault(field =>
                field.StartsWith("branch ", StringComparison.Ordinal)
            );
            result.Add(
                new Worktree(
                    fields[0]["worktree ".Length..],
                    branch?["branch ".Length..],
                    fields.Contains("bare")
                )
            );
        }

        return result;
    }

    private string ResolveRef(string reference) =>
        TryResolveRef(reference)
        ?? throw new RunError("git", $"The run ref does not exist: {reference}");

    private string? TryResolveRef(string reference)
    {
        RequireDirectRef(reference);
        var result = Run(repositoryPath, "show-ref", "--verify", "--", reference);
        if (
            result.ExitCode == 128
            && result.Error.Contains("not a valid ref", StringComparison.Ordinal)
        )
        {
            // The verify form also uses this diagnostic for a broken ref.
            var exists = Run(repositoryPath, "show-ref", "--exists", reference);
            if (exists.ExitCode == 2)
            {
                return null;
            }

            throw GitError($"read {reference}", result);
        }

        var raw = Require(result, $"read {reference}").Split(' ', 2)[0];
        var commit = Resolve(raw);
        return raw == commit
            ? commit
            : throw new RunError("git", $"The run ref is not a commit: {reference}");
    }

    private void RequireDirectRef(string reference)
    {
        var symbolic = Run(repositoryPath, "symbolic-ref", "--quiet", reference);
        if (symbolic.ExitCode == 0)
        {
            throw new RunError("git", $"The run ref is symbolic: {reference}");
        }

        if (symbolic.ExitCode != 1)
        {
            throw GitError($"inspect {reference}", symbolic);
        }
    }

    private RefTransaction Prepare(
        IEnumerable<string> commands,
        (string Ref, string Oid)[] expected
    )
    {
        foreach (var (reference, _) in expected)
        {
            Require(Run(repositoryPath, "check-ref-format", reference), "validate the run ref");
        }

        var transaction = new RefTransaction(
            Start(repositoryPath, redirectInput: true, "update-ref", "--no-deref", "--stdin")
        );
        try
        {
            transaction.Prepare(commands);
            foreach (var (reference, _) in expected)
            {
                // --no-deref locks the actual ref, but Git compares a symbolic
                // ref using its resolved OID. Reject that alias under the lock.
                RequireDirectRef(reference);
            }

            return transaction;
        }
        catch (RunError error)
        {
            transaction.Dispose();
            foreach (var (reference, oid) in expected)
            {
                if (TryResolveRef(reference) != oid)
                {
                    throw new RunError(
                        "stale",
                        $"The run ref moved before it could be guarded: {reference}"
                    );
                }
            }

            throw new RunError("git", error.Message);
        }
        catch
        {
            transaction.Dispose();
            throw;
        }
    }

    private static bool SamePath(string left, string right) =>
        string.Equals(
            Path.TrimEndingDirectorySeparator(Path.GetFullPath(left)),
            Path.TrimEndingDirectorySeparator(Path.GetFullPath(right)),
            PathComparison
        );

    internal static void ClearRepositoryOverrides(ProcessStartInfo start)
    {
        // Git honors the caller's repository and index even with an explicit working directory.
        foreach (
            var variable in new[]
            {
                "GIT_DIR",
                "GIT_WORK_TREE",
                "GIT_COMMON_DIR",
                "GIT_INDEX_FILE",
                "GIT_OBJECT_DIRECTORY",
                "GIT_ALTERNATE_OBJECT_DIRECTORIES",
                "GIT_NAMESPACE",
                "GIT_PREFIX",
                "GIT_LITERAL_PATHSPECS",
                "GIT_GLOB_PATHSPECS",
                "GIT_NOGLOB_PATHSPECS",
                "GIT_ICASE_PATHSPECS",
            }
        )
        {
            start.Environment.Remove(variable);
        }
    }

    private Process Start(string directory, bool redirectInput, params string[] arguments)
    {
        var info = new ProcessStartInfo("git")
        {
            WorkingDirectory = directory,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            RedirectStandardInput = redirectInput,
            UseShellExecute = false,
            StandardOutputEncoding = Encoding.UTF8,
            StandardErrorEncoding = Encoding.UTF8,
            CreateNoWindow = true,
        };
        if (redirectInput)
        {
            info.StandardInputEncoding = new UTF8Encoding(false);
        }

        ClearRepositoryOverrides(info);
        info.Environment["LC_ALL"] = "C";
        info.Environment["GIT_TERMINAL_PROMPT"] = "0";
        info.Environment["GIT_NO_REPLACE_OBJECTS"] = "1";
        info.ArgumentList.Add("-c");
        info.ArgumentList.Add($"core.hooksPath={disabledHooks}");
        foreach (var argument in arguments)
        {
            info.ArgumentList.Add(argument);
        }

        try
        {
            return Process.Start(info) ?? throw new RunError("git", "Could not start Git.");
        }
        catch (Win32Exception error)
        {
            throw new RunError("git", $"Could not start Git: {error.Message}");
        }
    }

    private GitResult Run(string directory, params string[] arguments)
    {
        using var process = Start(directory, redirectInput: false, arguments);
        var output = process.StandardOutput.ReadToEndAsync();
        var error = process.StandardError.ReadToEndAsync();
        try
        {
            Task.WhenAll(output, error, process.WaitForExitAsync())
                .WaitAsync(GitTimeout)
                .GetAwaiter()
                .GetResult();
        }
        catch (TimeoutException)
        {
            if (!process.HasExited)
            {
                process.Kill(entireProcessTree: true);
            }

            throw new RunError("git", $"Git {arguments[0]} timed out.");
        }

        return new GitResult(process.ExitCode, output.Result, error.Result);
    }

    private static string Require(GitResult result, string operation) =>
        result.ExitCode == 0 ? result.Output : throw GitError(operation, result);

    private static RunError GitError(string operation, GitResult result) =>
        new("git", $"Could not {operation} (Git exit {result.ExitCode}): {result.Error.Trim()}");

    private sealed record GitResult(int ExitCode, string Output, string Error);

    private sealed record Worktree(string Path, string? Reference, bool Bare);

    internal sealed class RefTransaction(Process process) : IDisposable
    {
        private readonly Task<string> errorOutput = process.StandardError.ReadToEndAsync();
        private bool disposed;

        public void Prepare(IEnumerable<string> commands)
        {
            // Git's update-ref protocol uses LF on every operating system.
            process.StandardInput.NewLine = "\n";
            Send("start", "start: ok");
            foreach (var command in commands)
            {
                process.StandardInput.WriteLine(command);
            }

            Send("prepare", "prepare: ok");
        }

        public void Commit()
        {
            Send("commit", "commit: ok");
            CloseAndWait();
            if (process.ExitCode != 0)
            {
                throw Failure("commit");
            }
        }

        public void Dispose()
        {
            if (disposed)
            {
                return;
            }

            try
            {
                // EOF aborts an explicit transaction unless commit was already sent.
                // Closing this sole writer also releases the ref on coordinator loss.
                CloseAndWait();
            }
            finally
            {
                disposed = true;
                process.Dispose();
            }
        }

        private void Send(string command, string expected)
        {
            try
            {
                process.StandardInput.WriteLine(command);
                process.StandardInput.Flush();
                var response = process
                    .StandardOutput.ReadLineAsync()
                    .WaitAsync(GitTimeout)
                    .GetAwaiter()
                    .GetResult();
                if (response != expected)
                {
                    throw Failure(command);
                }
            }
            catch (Exception error) when (error is IOException or TimeoutException)
            {
                throw new RunError(
                    "git",
                    $"Git ref transaction did not acknowledge {command}: {error.Message}"
                );
            }
        }

        private RunError Failure(string command)
        {
            var detail = errorOutput.IsCompletedSuccessfully ? errorOutput.Result.Trim() : "";
            return new RunError(
                "git",
                $"Git ref transaction failed during {command}. {detail}".TrimEnd()
            );
        }

        private void CloseAndWait()
        {
            try
            {
                process.StandardInput.Close();
            }
            catch (IOException)
            {
                // Git may have already exited after rejecting the command.
            }

            if (!process.WaitForExit((int)GitTimeout.TotalMilliseconds))
            {
                // Do not kill update-ref mid-transaction. EOF allows it to release
                // its own locks, including after an ambiguous commit response.
                throw new RunError("git", "Git did not exit after its transaction input closed.");
            }
        }
    }
}
