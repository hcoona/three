using System.Text.Json.Nodes;

namespace LiteAgensh;

internal static class CausalLog
{
    internal static long Append(
        Db db,
        string author,
        string kind,
        string summary,
        string target = "team",
        bool immediate = false,
        string? key = null,
        string? detail = null,
        JsonObject? metadata = null,
        long? expiresAt = null,
        long? replaces = null,
        long? createdAt = null
    ) =>
        db.Number(
            """
            INSERT INTO causal_log(author,target,immediate,dedup_key,kind,summary,detail,meta_json,
            expires_at,replaces_seq,created_at)
            VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11) RETURNING seq
            """,
            author,
            target,
            immediate,
            key,
            kind,
            summary,
            detail,
            metadata?.ToJsonString() ?? "{}",
            expiresAt,
            replaces,
            createdAt ?? DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()
        );

    private const string Projection =
        "seq,author,target,kind,summary,detail,meta_json AS metadata,created_at AS createdAt";

    internal static JsonArray Unread(Db db, string peer, long high) =>
        Wire.Array(
            db.Rows(
                $"""
                SELECT {Projection} FROM causal_log AS l,peers AS p
                WHERE p.peer=$1 AND l.seq>p.base_cursor AND l.seq<=$2 AND l.author!=p.peer
                  AND l.target IN ('team',p.peer) AND (l.seq>p.imm_cursor OR l.immediate=0)
                  AND (l.dedup_key IS NULL OR NOT EXISTS (
                    SELECT 1 FROM causal_log n WHERE n.dedup_key=l.dedup_key AND n.seq>l.seq
                    AND n.seq<=$2
                      AND n.target IN ('team',p.peer) AND n.author!=p.peer))
                ORDER BY l.seq
                """,
                peer,
                high
            )
        );

    internal static JsonArray Immediate(Db db, string peer)
    {
        var high = db.Number("SELECT MAX(seq) FROM causal_log");
        var result = Wire.Array(
            db.Rows(
                $"""
                SELECT {Projection} FROM causal_log,peers
                WHERE peer=$1 AND seq>inflight_imm AND seq<=$2 AND author!=peer
                  AND target IN ('team',peer) AND immediate=1 ORDER BY seq
                """,
                peer,
                high
            )
        );
        if (result.Count > 0)
            db.Execute("UPDATE peers SET inflight_imm=$2 WHERE peer=$1", peer, high);
        return result;
    }

    internal static void FenceAll(Db db) =>
        db.Execute(
            """
            UPDATE peers SET chan_token=CASE WHEN chan_token>0 THEN -chan_token ELSE chan_token END,
                turn_snap=-1, inflight_imm=CASE WHEN imm_cursor>=0 THEN imm_cursor ELSE -1 END
            """
        );
}
