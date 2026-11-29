using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace LiteAgensh;

internal sealed record RunContext(
    RunConfig Config,
    RunStore Store,
    string Id,
    string Goal,
    string BaseCommit,
    TimeProvider Clock
)
{
    internal DateTimeOffset UtcNow => Clock.GetUtcNow();
    internal long Now => UtcNow.ToUnixTimeMilliseconds();
    internal string TargetRef => $"refs/lite-agensh/{Id}/main";

    internal string PeerBranch(string peer) => $"lite-agensh/{Id}/{peer}";

    internal string PeerPath(string peer) => Path.Combine(Config.StatePath, "worktrees", peer);

    internal string CheckPath => Path.Combine(Config.StatePath, "worktrees", "check");

    internal static RunContext Initialize(string file)
    {
        var (config, goal) = RunConfig.Load(file);
        var path = config.StatePath;
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        using var ownership = StatePaths.Lock(path);
        if (Path.Exists(path) || Path.Exists(StatePaths.Retired(path)))
            throw new RunError(
                "already_exists",
                "The state path is already in use or retirement is incomplete."
            );
        var id = Guid.NewGuid().ToString("N");
        var staging = path + ".initializing-" + id;
        Directory.CreateDirectory(staging);
        try
        {
            File.WriteAllText(Path.Combine(staging, StatePaths.Marker), id);
            Directory.Move(staging, path);
        }
        finally
        {
            if (Directory.Exists(staging))
                Directory.Delete(staging, true);
        }
        var git = new GitWorkspace(config.RepositoryPath);
        var store = new RunStore(path, id);
        bool worktreesReady = false;
        RunContext? run = null;
        try
        {
            var oid = git.InitializeBase(config);
            run = new(config, store, id, goal, oid, TimeProvider.System);
            store.Create();
            store.Write(db =>
            {
                db.SetMeta("schema_version", "2");
                db.SetMeta("init_state", "initializing");
                db.SetMeta("configuration_json", JsonSerializer.Serialize(config, Wire.Json));
                db.SetMeta("goal", goal);
                db.SetMeta("base_commit", oid);
                db.SetMeta("final_verdict", "Unverified");
                db.SetMeta("cleanup_intent", "");
            });
            git.Create(run, config.PeerIds);
            worktreesReady = true;
            store.Write(db =>
            {
                foreach (var peer in config.PeerIds)
                    db.Execute("INSERT INTO peers(peer) VALUES($1)", peer);
                db.Execute(
                    """
                    INSERT INTO effect_scopes(scope_id,kind,state)
                    VALUES('runtime','runtime','Stopped'),('verify','verify','Stopped')
                    """
                );
                db.Execute("INSERT INTO epochs(epoch,phase,stop_reason) VALUES(0,'Idle','None')");
                db.Execute(
                    """
                    INSERT INTO tasks(id,title,body,state,author,updated_at)
                    VALUES(1,'Goal',$1,'open','owner',$2)
                    """,
                    goal,
                    run.Now
                );
                CausalLog.Append(
                    db,
                    "owner",
                    "task",
                    "Goal opened",
                    key: "task:1",
                    metadata: new() { ["taskId"] = 1 },
                    createdAt: run.Now
                );
                db.SetMeta("meter", "0");
                db.SetMeta("init_state", "ready");
            });
            return run;
        }
        catch
        {
            if (worktreesReady && run is not null)
                git.Cleanup(run, git.CaptureCleanup(run, config.PeerIds, run.BaseCommit));
            // A failed Git cleanup leaves the registered worktree and its identifying state for
            // inspection.
            if (
                !Directory.Exists(Path.Combine(path, "worktrees"))
                || !Directory.EnumerateFileSystemEntries(Path.Combine(path, "worktrees")).Any()
            )
                StatePaths.RemoveOwnedDirectory(path, id);
            throw;
        }
    }

    internal static RunContext Open(string statePath, TimeProvider? clock = null)
    {
        var path = StatePaths.Canonical(statePath);
        if (
            !File.Exists(Path.Combine(path, StatePaths.Marker))
            || !File.Exists(Path.Combine(path, "run.sqlite"))
        )
            throw new RunError("incomplete", "No initialized run at the state path.");
        var marker = File.ReadAllText(Path.Combine(path, StatePaths.Marker));
        var store = new RunStore(path, marker);
        return store.Read(db =>
        {
            if (
                db.Meta("schema_version") != "2"
                || db.Meta("init_state") != "ready"
                || db.Meta("run_id") != marker
                || !Guid.TryParseExact(marker, "N", out _)
            )
                throw new RunError("incomplete", "Unknown or incomplete run state.");
            var config = JsonSerializer.Deserialize<RunConfig>(
                db.Meta("configuration_json")!,
                Wire.Json
            )!;
            if (!StatePaths.Same(path, config.StatePath))
                throw new RunError("ownership", "Run state has moved.");
            return new RunContext(
                config,
                store,
                marker,
                db.Meta("goal")!,
                db.Meta("base_commit")!,
                clock ?? TimeProvider.System
            );
        });
    }

    internal FileStream AcquireController()
    {
        var ownership = StatePaths.Lock(Config.StatePath);
        try
        {
            if (!string.IsNullOrEmpty(Store.Read(db => db.Meta("cleanup_intent"))))
                throw new RunError("unavailable", "Run cleanup has started.");
            return ownership;
        }
        catch
        {
            ownership.Dispose();
            throw;
        }
    }

    internal JsonObject Status()
    {
        var result = Store.Read(db =>
        {
            var status = db.Rows(
                """
                SELECT epoch,phase,stop_reason AS stopReason,deadline_at AS deadlineAt FROM epochs
                ORDER BY epoch DESC LIMIT 1
                """
            )[0];
            status["meter"] = long.Parse(db.Meta("meter")!, CultureInfo.InvariantCulture);
            status["verdict"] = db.Meta("final_verdict");
            status["peers"] = Wire.Array(db.Rows("SELECT * FROM peers ORDER BY peer"));
            status["effectScopes"] = Wire.Array(
                db.Rows("SELECT * FROM effect_scopes ORDER BY scope_id")
            );
            return status;
        });
        result["targetRef"] = TargetRef;
        result["targetOid"] = new GitWorkspace(Config.RepositoryPath).ResolveTarget(this);
        return result;
    }

    internal void Cleanup(FileStream ownership)
    {
        var git = new GitWorkspace(Config.RepositoryPath);
        var state = Store.Read(db =>
            (
                Intent: db.Meta("cleanup_intent"),
                Final: db.Meta("final_oid"),
                Ready: db.Text("SELECT phase FROM epochs ORDER BY epoch DESC LIMIT 1")
                    == "Quiescent"
                    && db.Meta("final_verdict") is "Passed" or "Failed"
                    && db.Number("SELECT count(*) FROM effect_scopes WHERE state != 'Stopped'") == 0
            )
        );
        if (!state.Ready || string.IsNullOrEmpty(state.Final))
            throw new RunError("unavailable", "Cleanup requires a settled, finalized run.");
        var intent = string.IsNullOrEmpty(state.Intent)
            ? git.CaptureCleanup(this, Config.PeerIds, state.Final)
            : JsonNode.Parse(state.Intent)!.AsObject();
        Store.Write(db => db.SetMeta("cleanup_intent", intent.ToJsonString()));
        git.Cleanup(this, intent);
        StatePaths.SaveRetirement(ownership, Id);
        var retired = StatePaths.Retired(Config.StatePath);
        Directory.Move(Config.StatePath, retired);
        StatePaths.FinishRetirement(Config.StatePath, ownership);
    }
}

internal static class StatePaths
{
    internal const string Marker = ".lite-agensh-run";

    internal static string Canonical(string path)
    {
        var dir = new DirectoryInfo(Path.GetFullPath(path));
        if (dir.Parent is null)
            return dir.FullName;
        var parent = Canonical(dir.Parent.FullName);
        var item = new DirectoryInfo(Path.Combine(parent, dir.Name));
        return item.LinkTarget is null ? item.FullName : item.ResolveLinkTarget(true)!.FullName;
    }

    internal static bool Same(string x, string y) =>
        string.Equals(
            x,
            y,
            OperatingSystem.IsWindows()
                ? StringComparison.OrdinalIgnoreCase
                : StringComparison.Ordinal
        );

    internal static bool Contains(string parent, string child)
    {
        var rel = Path.GetRelativePath(parent, child);
        return !Path.IsPathRooted(rel)
            && rel != ".."
            && !rel.StartsWith(".." + Path.DirectorySeparatorChar, StringComparison.Ordinal);
    }

    private static string Prefix(string path)
    {
        var directory = Path.GetDirectoryName(path)
            ?? throw new RunError("invalid", "A filesystem root cannot hold a run.");
        var canonical = OperatingSystem.IsWindows() ? path.ToUpperInvariant() : path;
        return Path.Combine(
            directory,
            ".lite-agensh-"
                + Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(canonical)))
        );
    }

    internal static string Retired(string path) => Prefix(path) + ".retired";

    internal static FileStream Lock(string path)
    {
        try
        {
            return new FileStream(
                Prefix(path) + ".lock",
                FileMode.OpenOrCreate,
                FileAccess.ReadWrite,
                FileShare.None
            );
        }
        catch (IOException ex)
        {
            throw new RunError("busy", $"Could not acquire the coordinator lock. {ex.Message}");
        }
    }

    internal static void SaveRetirement(FileStream ownership, string id)
    {
        ownership.Position = 0;
        ownership.SetLength(0);
        ownership.Write(Encoding.ASCII.GetBytes(id));
        ownership.Flush(true);
    }

    internal static bool FinishRetirement(string path, FileStream ownership)
    {
        var dir = Retired(path);
        if (!Directory.Exists(dir))
            return false;
        ownership.Position = 0;
        using var reader = new StreamReader(ownership, Encoding.ASCII, leaveOpen: true);
        var id = reader.ReadToEnd();
        if (!Guid.TryParseExact(id, "N", out _))
            throw new RunError("ownership", "Unrecognized retirement directory.");
        if (File.Exists(Path.Combine(dir, Marker)))
            RemoveOwnedDirectory(dir, id);
        else
            Directory.Delete(dir, false);
        return true;
    }

    internal static void RemoveOwnedDirectory(string dir, string id)
    {
        var marker = Path.Combine(dir, Marker);
        if (new DirectoryInfo(dir).LinkTarget != null || File.ReadAllText(marker) != id)
            throw new RunError("ownership", "Run ownership changed.");
        foreach (var entry in new DirectoryInfo(dir).EnumerateFileSystemInfos())
        {
            if (entry.Name == Marker)
                continue;
            if (entry is DirectoryInfo child && child.LinkTarget is null)
                child.Delete(true);
            else
                entry.Delete();
        }
        File.Delete(marker);
        Directory.Delete(dir);
    }
}
