using System.Text.Json.Nodes;

namespace LiteAgensh;

internal sealed class Proposals(RunContext run, GitWorkspace git)
{
    internal sealed record Snapshot(
        string? Head = null,
        JsonObject? Diff = null,
        IDisposable? Guard = null
    ) : IDisposable
    {
        public void Dispose() => Guard?.Dispose();
    }

    internal static bool RequiresCoordinator(string name, JsonObject input) =>
        name == "proposal_mutate"
        && (
            input.Str("action") is "open" or "request_integrate"
            || (input.Str("action") == "update" && input.ContainsKey("head"))
        );

    // All Git reads and ref preparation finish before the collaboration transaction.
    internal Snapshot Prepare(string actor, string name, JsonObject input)
    {
        if (name == "proposal_query" && input.Num("id") is { } id)
        {
            var head = run.Store.Read(db =>
                db.Text("SELECT head_oid FROM proposals WHERE id=$1", id)
            ) ?? throw new RunError("not_found", "Unknown proposal.");
            return new(head, git.ProposalDiff(run, head));
        }
        if (!RequiresCoordinator(name, input))
            return new();
        if (!run.Config.PeerIds.Contains(actor, StringComparer.Ordinal))
            throw new RunError("invalid", "A peer identity is required.");
        if (input.Str("action") == "request_integrate")
        {
            var head = input.Require("head");
            var observed = run.Store.Read(db =>
                db.Text("SELECT head_oid FROM proposals WHERE id=$1", input.Id())
            );
            if (observed != head)
                throw new RunError("stale", "The proposal head changed.");
            var target = git.ResolveTarget(run);
            if (git.IsAncestor(head, target))
                throw new RunError("already_landed", "The target already includes this head.");
            return new(head, Guard: git.Guard((run.TargetRef, target)));
        }
        var tip = git.ResolvePeer(run, actor);
        if (tip == run.BaseCommit || (input.Str("head") is { } supplied && supplied != tip))
            throw new RunError(
                "stale",
                "The observed head must name the current non-base peer commit."
            );
        return new(tip, Guard: git.Guard(($"refs/heads/{run.PeerBranch(actor)}", tip)));
    }

    private const string Fields =
        """
        id,author,branch,head_oid AS headOid,title,body,status,requested,
        approval_review_id AS approvalReviewId,last_outcome AS lastOutcome,updated_at AS updatedAt
        """;

    internal static JsonObject Query(Db db, JsonObject input, Snapshot snapshot)
    {
        if (input.Num("id") is { } id)
        {
            var row = Row(db, id);
            if (row.Str("headOid") != snapshot.Head)
                throw new RunError("stale", "The proposal changed during the diff.");
            row["diff"] = snapshot.Diff;
            row["comments"] = Wire.Array(
                db.Rows(
                    """
                    SELECT seq,author,summary AS body FROM causal_log WHERE kind='comment'
                    AND json_extract(meta_json,'$.proposalId')=$1 ORDER BY seq
                    """,
                    id
                )
            );
            row["reviews"] = Wire.Array(
                db.Rows(
                    """
                    SELECT id,reviewer,head_oid AS headOid,decision,body,created_at AS createdAt
                    FROM proposal_reviews WHERE proposal_id=$1 ORDER BY id
                    """,
                    id
                )
            );
            row["verificationRuns"] = Wire.Array(
                db.Rows(
                    """
                    SELECT attempt_id AS attemptId,stage,commit_oid AS commitOid,
                    tree_oid AS treeOid,status,exit_code AS exitCode,log_path AS logPath
                    FROM verification_runs WHERE proposal_id=$1 ORDER BY id
                    """,
                    id
                )
            );
            return row;
        }
        var status = input.Str("status");
        if (status != null && status is not ("open" or "committing" or "integrated"))
            throw new RunError("invalid", "Unknown proposal status.");
        int limit = input.Limit();
        return Arguments.Page(
            db.Rows(
                $"""
                SELECT {Fields} FROM proposals WHERE id>$1 AND ($2 IS NULL OR status=$2)
                ORDER BY id LIMIT $3
                """,
                input.Num("cursor") ?? 0,
                status,
                limit + 1
            ),
            limit,
            "id"
        );
    }

    internal JsonObject Mutate(Db db, string actor, JsonObject input, Snapshot snapshot)
    {
        var action = input.Require("action");
        var now = run.Now;
        long id;
        if (action == "open")
        {
            if (db.Number("SELECT count(*) FROM proposals WHERE head_oid=$1", snapshot.Head) > 0)
                throw new RunError("duplicate", "This head already has a proposal.");
            id = db.Number(
                """
                INSERT INTO proposals(author,branch,head_oid,title,body,status,requested,updated_at)
                VALUES($1,$2,$3,$4,$5,'open',0,$6) RETURNING id
                """,
                actor,
                run.PeerBranch(actor),
                snapshot.Head,
                input.Require("title"),
                input.Str("body") ?? "",
                now
            );
        }
        else
        {
            id = input.Id();
            var row = Row(db, id);
            var head = row.Require("headOid");
            if (action == "comment")
            {
                CausalLog.Append(
                    db,
                    actor,
                    "comment",
                    input.Require("body"),
                    metadata: new() { ["proposalId"] = id },
                    createdAt: now
                );
                return row;
            }
            if (row.Str("status") != "open")
                throw new RunError("stale", "Proposal status changed.");
            if (action is "review" or "request_integrate" && input.Require("head") != head)
                throw new RunError("stale", "Proposal head changed.");
            switch (action)
            {
                case "update" when row.Str("author") == actor:
                    bool changed = snapshot.Head != null && snapshot.Head != head;
                    db.Execute(
                        """
                        UPDATE proposals SET title=coalesce($2,title),body=coalesce($3,body),
                        head_oid=coalesce($4,head_oid),
                          requested=CASE WHEN $5 THEN 0 ELSE requested END,
                          approval_review_id=CASE WHEN $5 THEN NULL
                          ELSE approval_review_id END,updated_at=$6 WHERE id=$1
                        """,
                        id,
                        input.Str("title"),
                        input.Str("body"),
                        snapshot.Head,
                        changed,
                        now
                    );
                    break;
                case "review":
                    var decision = input.Require("decision");
                    if (decision is not ("approve" or "revoke") || actor == row.Str("author"))
                        throw new RunError(
                            "invalid",
                            "Expected an exact-head review from another participant."
                        );
                    var review = db.Number(
                        """
                        INSERT INTO proposal_reviews(proposal_id,reviewer,head_oid,decision,body,
                        created_at) VALUES($1,$2,$3,$4,$5,$6) RETURNING id
                        """,
                        id,
                        actor,
                        head,
                        decision,
                        input.Str("body") ?? "",
                        now
                    );
                    if (actor != "owner")
                        db.Execute(
                            "UPDATE proposals SET approval_review_id=$2,updated_at=$3 WHERE id=$1",
                            id,
                            decision == "approve" ? review : null,
                            now
                        );
                    break;
                case "request_integrate":
                    if (row.Num("requested") == 1)
                        return row;
                    db.Execute(
                        "UPDATE proposals SET requested=1,updated_at=$2 WHERE id=$1",
                        id,
                        now
                    );
                    break;
                default:
                    throw new RunError("invalid", "Unauthorized or unknown proposal action.");
            }
        }
        CausalLog.Append(
            db,
            actor,
            "proposal",
            $"Proposal {id} {action}",
            key: $"proposal:{id}",
            metadata: new() { ["proposalId"] = id },
            createdAt: now
        );
        return Row(db, id);
    }

    private static JsonObject Row(Db db, long id) =>
        db.Rows($"SELECT {Fields} FROM proposals WHERE id=$1", id).SingleOrDefault()
        ?? throw new RunError("not_found", "Unknown proposal.");
}
