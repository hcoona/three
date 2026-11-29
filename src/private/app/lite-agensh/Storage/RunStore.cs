using System.Globalization;
using System.Text.Json.Nodes;
using Microsoft.Data.Sqlite;

namespace LiteAgensh;

internal sealed class RunStore(string directory, string runId)
{
    private readonly string path = Path.Combine(directory, "run.sqlite");

    internal void Create()
    {
        using var connection = Open(SqliteOpenMode.ReadWriteCreate);
        using var mode = connection.CreateCommand();
        mode.CommandText = "PRAGMA journal_mode=WAL";
        if (
            !string.Equals(
                mode.ExecuteScalar() as string,
                "wal",
                StringComparison.OrdinalIgnoreCase
            )
        )
            throw new RunError("storage", "WAL is unavailable.");
        using var transaction = connection.BeginTransaction();
        var db = new Db(connection, transaction);
        db.Execute(Schema);
        db.SetMeta("run_id", runId);
        transaction.Commit();
    }

    internal T Read<T>(Func<Db, T> operation) => Transact(SqliteOpenMode.ReadOnly, operation);

    internal T Write<T>(Func<Db, T> operation) => Transact(SqliteOpenMode.ReadWrite, operation);

    internal void Write(Action<Db> operation) =>
        Write(db =>
        {
            operation(db);
            return true;
        });

    private T Transact<T>(SqliteOpenMode mode, Func<Db, T> operation)
    {
        using var connection = Open(mode);
        using var transaction = connection.BeginTransaction(
            deferred: mode == SqliteOpenMode.ReadOnly
        );
        var db = new Db(connection, transaction);
        if (db.Meta("run_id") != runId)
            throw new RunError("ownership", "The state path now belongs to a different run.");
        var result = operation(db);
        transaction.Commit();
        return result;
    }

    private SqliteConnection Open(SqliteOpenMode mode)
    {
        var connection = new SqliteConnection(
            new SqliteConnectionStringBuilder
            {
                DataSource = path,
                Mode = mode,
                Pooling = false,
                ForeignKeys = true,
                DefaultTimeout = 3,
            }.ToString()
        );
        try
        {
            connection.Open();
            connection.CreateFunction<long, long>(
                "fence_channel",
                Transitions.Fence,
                isDeterministic: true
            );
            connection.CreateFunction<long, long, bool, long>(
                "delivered_through",
                Transitions.DeliveredThrough,
                isDeterministic: true
            );
            return connection;
        }
        catch
        {
            connection.Dispose();
            throw;
        }
    }

    private const string Schema = """
        CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE epochs(epoch INTEGER PRIMARY KEY, phase TEXT NOT NULL,
        stop_reason TEXT NOT NULL,
          started_at INTEGER, deadline_at INTEGER, drain_until INTEGER, ended_at INTEGER);
        CREATE TABLE effect_scopes(scope_id TEXT PRIMARY KEY, parent_id TEXT, kind TEXT NOT NULL,
          pid INTEGER, start_ticks INTEGER, boot_id TEXT,
          state TEXT NOT NULL CHECK(state IN ('Stopped','Active','Ambiguous')));
        CREATE TABLE peers(peer TEXT PRIMARY KEY, needs_bootstrap INTEGER NOT NULL DEFAULT 1,
          chan_token INTEGER NOT NULL DEFAULT 0, base_cursor INTEGER NOT NULL DEFAULT 0,
          imm_cursor INTEGER NOT NULL DEFAULT 0, turn_snap INTEGER NOT NULL DEFAULT -1,
          inflight_imm INTEGER NOT NULL DEFAULT 0, saved_session_id TEXT,
          CHECK(base_cursor >= 0 AND imm_cursor >= base_cursor));
        CREATE TABLE session_meters(session_id TEXT PRIMARY KEY,
        peer TEXT NOT NULL REFERENCES peers,
          sdk_identity TEXT NOT NULL, cumulative_nano_aiu INTEGER NOT NULL CHECK(cumulative_nano_aiu
          >= 0),
          exec_state TEXT NOT NULL CHECK(exec_state IN ('Idle','Running','Unmeasured')));
        CREATE TABLE control_signals(id INTEGER PRIMARY KEY,
        epoch INTEGER NOT NULL REFERENCES epochs,
          reason TEXT NOT NULL, created_at INTEGER NOT NULL, consumed_at INTEGER);
        CREATE UNIQUE INDEX pending_signal ON control_signals(epoch,reason)
        WHERE consumed_at IS NULL;
        CREATE TABLE causal_log(seq INTEGER PRIMARY KEY AUTOINCREMENT, author TEXT NOT NULL,
          target TEXT NOT NULL, immediate INTEGER NOT NULL, dedup_key TEXT, kind TEXT NOT NULL,
          summary TEXT NOT NULL, detail TEXT, meta_json TEXT NOT NULL, expires_at INTEGER,
          replaces_seq INTEGER UNIQUE REFERENCES causal_log(seq), created_at INTEGER NOT NULL);
        CREATE INDEX log_key ON causal_log(dedup_key,seq) WHERE dedup_key IS NOT NULL;
        CREATE INDEX log_topics ON causal_log(kind,seq);
        CREATE VIRTUAL TABLE context_fts USING fts5(summary,detail,content='causal_log',
        content_rowid='seq');
        CREATE TRIGGER index_context AFTER INSERT ON causal_log
          WHEN new.kind IN ('FACT','OBSERVED','FAIL','CLAIM','PATCH_SUMMARY') BEGIN
          INSERT INTO context_fts(rowid,summary,detail) VALUES(new.seq,new.summary,new.detail); END;
        CREATE TABLE tasks(id INTEGER PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL,
          state TEXT NOT NULL, author TEXT NOT NULL, closed_by TEXT, updated_at INTEGER NOT NULL);
        CREATE TABLE proposals(id INTEGER PRIMARY KEY, author TEXT NOT NULL, branch TEXT NOT NULL,
          head_oid TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL, status TEXT NOT NULL,
          requested INTEGER NOT NULL, approval_review_id INTEGER REFERENCES proposal_reviews(id),
          last_outcome TEXT, updated_at INTEGER NOT NULL);
        CREATE TABLE proposal_reviews(id INTEGER PRIMARY KEY,
        proposal_id INTEGER NOT NULL REFERENCES proposals,
          reviewer TEXT NOT NULL, head_oid TEXT NOT NULL, decision TEXT NOT NULL,
          body TEXT NOT NULL, created_at INTEGER NOT NULL);
        CREATE TABLE verification_runs(id INTEGER PRIMARY KEY, attempt_id TEXT NOT NULL,
          proposal_id INTEGER REFERENCES proposals, stage TEXT NOT NULL, commit_oid TEXT NOT NULL,
          tree_oid TEXT NOT NULL, command_json TEXT NOT NULL, status TEXT NOT NULL,
          exit_code INTEGER, log_path TEXT NOT NULL, created_at INTEGER NOT NULL);
        """;
}

internal sealed class Db(SqliteConnection connection, SqliteTransaction transaction)
{
    internal int Execute(string sql, params object?[] args)
    {
        using var command = Command(sql, args);
        return command.ExecuteNonQuery();
    }

    internal long Number(string sql, params object?[] args)
    {
        using var command = Command(sql, args);
        var value = command.ExecuteScalar();
        return value is null or DBNull ? 0 : Convert.ToInt64(value, CultureInfo.InvariantCulture);
    }

    internal string? Text(string sql, params object?[] args)
    {
        using var command = Command(sql, args);
        var value = command.ExecuteScalar();
        return value is null or DBNull
            ? null
            : Convert.ToString(value, CultureInfo.InvariantCulture);
    }

    internal List<JsonObject> Rows(string sql, params object?[] args)
    {
        using var command = Command(sql, args);
        using var reader = command.ExecuteReader();
        var rows = new List<JsonObject>();
        while (reader.Read())
        {
            var row = new JsonObject();
            for (int i = 0; i < reader.FieldCount; i++)
            {
                row[reader.GetName(i)] = reader.GetValue(i) switch
                {
                    DBNull => null,
                    long n => JsonValue.Create(n),
                    double d => JsonValue.Create(d),
                    string s => JsonValue.Create(s),
                    _ => throw new InvalidDataException("Unsupported state value."),
                };
            }
            rows.Add(row);
        }
        return rows;
    }

    internal string? Meta(string key) => Text("SELECT value FROM meta WHERE key=$1", key);

    internal void SetMeta(string key, string value) =>
        Execute(
            "INSERT INTO meta VALUES($1,$2) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            key,
            value
        );

    private SqliteCommand Command(string sql, object?[] args)
    {
        var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = sql;
        for (int i = 0; i < args.Length; i++)
            command.Parameters.AddWithValue(
                "$" + (i + 1).ToString(CultureInfo.InvariantCulture),
                args[i] ?? DBNull.Value
            );
        return command;
    }
}
