using System.Text.Json.Nodes;
using Microsoft.Data.Sqlite;

namespace LiteAgensh;

internal sealed class TeamBoard(RunContext run)
{
    private const string ContextKinds = "('FACT','OBSERVED','FAIL','CLAIM','PATCH_SUMMARY')";
    private const string Current =
        "NOT EXISTS (SELECT 1 FROM causal_log newer WHERE newer.replaces_seq=l.seq)";
    private const string ContextFields = """
        l.seq,l.author,l.kind AS type,l.summary,json_extract(l.meta_json,
        '$.workLabel') AS workLabel,
        l.expires_at AS expiresAt,l.replaces_seq AS replacesSeq,l.created_at AS createdAt
        """;
    private const string TaskFields =
        "id,title,body,state,author,closed_by AS closedBy,updated_at AS updatedAt";

    internal JsonObject Organization(Db db) =>
        new()
        {
            ["goal"] = run.Goal,
            ["baseCommit"] = run.BaseCommit,
            ["targetRef"] = run.TargetRef,
            ["phase"] = db.Text("SELECT phase FROM epochs ORDER BY epoch DESC LIMIT 1"),
            ["members"] = Wire.Array(
                db.Rows(
                    """
                    SELECT peer,needs_bootstrap AS needsBootstrap,base_cursor AS baseCursor
                    FROM peers ORDER BY peer
                    """
                )
            ),
            ["activeClaims"] = Wire.Array(Claims(db, null)),
        };

    private List<JsonObject> Claims(Db db, string? label) =>
        db.Rows(
            $"""
            SELECT {ContextFields} FROM causal_log l WHERE kind='CLAIM' AND {Current}
              AND expires_at>$1 AND ($2 IS NULL OR json_extract(meta_json,'$.workLabel')=$2)
              ORDER BY seq
            """,
            run.Now,
            label
        );

    internal JsonObject TaskQuery(Db db, JsonObject args)
    {
        if (args.Num("id") is { } id)
            return TaskDetail(db, id);
        var state = args.Str("state");
        if (state != null && state is not ("open" or "closed"))
            throw new RunError("invalid", "Unknown task state.");
        var limit = args.Limit();
        return Arguments.Page(
            db.Rows(
                $"""
                SELECT {TaskFields} FROM tasks WHERE id>$1 AND ($2 IS NULL OR state=$2)
                  AND instr(lower(title || ' ' || body),lower($3))>0 ORDER BY id LIMIT $4
                """,
                args.Num("cursor") ?? 0,
                state,
                args.Str("query") ?? "",
                limit + 1
            ),
            limit,
            "id"
        );
    }

    private JsonObject TaskDetail(Db db, long id)
    {
        var row = db.Rows($"SELECT {TaskFields} FROM tasks WHERE id=$1", id).SingleOrDefault()
            ?? throw new RunError("not_found", "Unknown task.");
        row["comments"] = Wire.Array(
            db.Rows(
                """
                SELECT seq,author,summary AS body,created_at AS createdAt FROM causal_log
                WHERE kind='comment' AND json_extract(meta_json,'$.taskId')=$1 ORDER BY seq
                """,
                id
            )
        );
        row["claimants"] = Wire.Array(Claims(db, $"task:{id}"));
        return row;
    }

    internal JsonObject MutateTask(Db db, string actor, JsonObject input)
    {
        var action = input.Require("action");
        var now = run.Now;
        long id;
        if (action == "create")
            id = db.Number(
                """
                INSERT INTO tasks(title,body,state,author,updated_at) VALUES($1,$2,'open',$3,$4)
                RETURNING id
                """,
                input.Require("title"),
                input.Str("body") ?? "",
                actor,
                now
            );
        else
        {
            id = input.Id();
            var state = db.Text("SELECT state FROM tasks WHERE id=$1", id)
                ?? throw new RunError("not_found", "Unknown task.");
            switch (action)
            {
                case "comment":
                    CausalLog.Append(
                        db,
                        actor,
                        "comment",
                        input.Require("body"),
                        metadata: new() { ["taskId"] = id },
                        createdAt: now
                    );
                    return TaskDetail(db, id);
                case "close" when state == "closed":
                    return TaskDetail(db, id);
                case "close":
                    db.Execute(
                        "UPDATE tasks SET state='closed',closed_by=$2,updated_at=$3 WHERE id=$1",
                        id,
                        actor,
                        now
                    );
                    if (id == 1)
                        EpochState.Signal(db, "GoalConverged", now);
                    break;
                case "update" when state == "open":
                    db.Execute(
                        """
                        UPDATE tasks SET title=coalesce($2,title),body=coalesce($3,body),
                        updated_at=$4 WHERE id=$1
                        """,
                        id,
                        input.Str("title"),
                        input.Str("body"),
                        now
                    );
                    break;
                default:
                    throw new RunError("invalid", "Task action is unavailable.");
            }
        }
        CausalLog.Append(
            db,
            actor,
            "task",
            $"Task {id} {action}",
            key: $"task:{id}",
            metadata: new() { ["taskId"] = id },
            createdAt: now
        );
        return TaskDetail(db, id);
    }

    internal JsonObject Post(Db db, string actor, JsonObject input)
    {
        var to = input.Require("to");
        if (
            to == actor
            || (
                to is not ("owner" or "team")
                && db.Number("SELECT count(*) FROM peers WHERE peer=$1", to) == 0
            )
        )
            throw new RunError("invalid", "Unknown or self-addressed recipient.");
        long? thread = null;
        if (input.Num("replyTo") is { } reply)
            thread = db.Rows(
                    """
                    SELECT coalesce(json_extract(meta_json,'$.threadSeq'),seq) AS root
                    FROM causal_log
                    WHERE seq=$1 AND kind='message' AND ((target='team' AND $2='team')
                      OR (target=$2 AND author=$3) OR (author=$2 AND target=$3))
                    """,
                    reply,
                    to,
                    actor
                )
                .SingleOrDefault()
                ?.Num("root")
                ?? throw new RunError("invalid", "Reply must belong to this conversation.");
        bool urgent = (bool?)input["urgent"] == true;
        var seq = CausalLog.Append(
            db,
            actor,
            "message",
            input.Require("body"),
            to,
            urgent && to != "team",
            metadata: new() { ["threadSeq"] = thread, ["urgent"] = urgent },
            createdAt: run.Now
        );
        var message = db.Rows(
            """
            SELECT seq,author,target AS [to],summary AS body,coalesce(json_extract(meta_json,
            '$.threadSeq'),seq) AS threadSeq,created_at AS createdAt FROM causal_log WHERE seq=$1
            """,
            seq
        )[0];
        message["urgent"] = urgent;
        return message;
    }

    internal static JsonObject Messages(Db db, string actor, JsonObject input)
    {
        var limit = input.Limit();
        return Arguments.Page(
            db.Rows(
                """
                SELECT seq,author,target AS [to],summary AS body,created_at AS createdAt,
                coalesce(json_extract(meta_json,'$.threadSeq'),seq) AS threadSeq,
                json_extract(meta_json,'$.urgent') AS urgent
                FROM causal_log WHERE kind='message' AND (target IN ('team',$1) OR author=$1)
                  AND ($2 IS NULL OR ($2='team' AND target='team') OR (target=$2 AND author=$1)
                  OR (author=$2 AND target=$1))
                  AND ($3 IS NULL OR threadSeq=$3) AND ($4 IS NULL OR seq<$4)
                  AND instr(lower(summary),lower($5))>0
                ORDER BY seq DESC LIMIT $6
                """,
                actor,
                input.Str("channel"),
                input.Num("threadSeq"),
                input.Num("cursor"),
                input.Str("query") ?? "",
                limit + 1
            ),
            limit,
            "seq"
        );
    }

    internal JsonObject Publish(Db db, string actor, JsonObject input)
    {
        var type = input.Require("type");
        if (type is not ("FACT" or "OBSERVED" or "FAIL" or "CLAIM" or "PATCH_SUMMARY"))
            throw new RunError("invalid", "Unknown context type.");
        var now = run.Now;
        long? expiry = null;
        if (type == "CLAIM")
        {
            _ = input.Require("workLabel");
            var ttl = input.Num("ttlSeconds") ?? run.Config.IdleWakeSeconds;
            if (ttl < 1)
                throw new RunError("invalid", "Claim TTL must be positive.");
            expiry = checked(now + ttl * 1000);
        }
        var previous = input.Num("replacesSeq");
        if (
            previous.HasValue
            && db.Number(
                $"""
                SELECT count(*) FROM causal_log l WHERE l.seq=$1 AND l.author=$2 AND l.kind=$3
                AND {Current} AND (l.expires_at IS NULL OR l.expires_at>$4)
                """,
                previous,
                actor,
                type,
                now
            ) == 0
        )
            throw new RunError(
                "invalid",
                "Only a current entry of the same type and author may be replaced."
            );
        var seq = CausalLog.Append(
            db,
            actor,
            type,
            input.Require("summary"),
            immediate: true,
            detail: input.Str("detail"),
            metadata: new() { ["workLabel"] = input.Str("workLabel") },
            expiresAt: expiry,
            replaces: previous,
            createdAt: now
        );
        return db.Rows($"SELECT {ContextFields} FROM causal_log l WHERE seq=$1", seq)[0];
    }

    internal JsonObject Context(Db db, JsonObject input)
    {
        var mode = input.Require("mode");
        var limit = input.Limit();
        if (mode == "expand")
        {
            var requested =
                input["seqs"] as JsonArray
                ?? throw new RunError("invalid", "Expected exact entry sequences.");
            return new()
            {
                ["items"] = Wire.Array(
                    db.Rows(
                        $"""
                        SELECT {ContextFields},l.detail, EXISTS(SELECT 1 FROM causal_log n
                        WHERE n.replaces_seq=l.seq) AS replaced,
                          (l.expires_at IS NOT NULL AND l.expires_at<=$2) AS expired
                        FROM json_each($1) AS wanted JOIN causal_log l ON l.seq=wanted.value
                        WHERE l.kind IN {ContextKinds} ORDER BY CAST(wanted.key AS INTEGER)
                        """,
                        requested.ToJsonString(),
                        run.Now
                    )
                ),
            };
        }
        var cursor = input.Num("cursor");
        if (mode == "recent")
            return Arguments.Page(
                db.Rows(
                    $"""
                    SELECT * FROM (SELECT {ContextFields} FROM causal_log l
                    WHERE l.kind IN {ContextKinds}
                      AND {Current} AND (l.expires_at IS NULL OR l.expires_at>$1)
                      ORDER BY l.seq DESC LIMIT 100)
                    WHERE ($2 IS NULL OR seq<$2) ORDER BY seq DESC LIMIT $3
                    """,
                    run.Now,
                    cursor,
                    limit + 1
                ),
                limit,
                "seq"
            );
        if (mode != "search")
            throw new RunError("invalid", "Unknown context query mode.");
        try
        {
            return Arguments.Page(
                db.Rows(
                    $"""
                    SELECT {ContextFields} FROM causal_log l
                    JOIN context_fts ON context_fts.rowid=l.seq
                      WHERE context_fts MATCH $1 AND ($2 IS NULL OR l.seq<$2)
                      ORDER BY l.seq DESC LIMIT $3
                    """,
                    input.Require("query"),
                    cursor,
                    limit + 1
                ),
                limit,
                "seq"
            );
        }
        catch (SqliteException ex) when (ex.SqliteErrorCode == 1)
        {
            throw new RunError("invalid", "Invalid FTS5 search expression.");
        }
    }
}
