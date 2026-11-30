using System.Globalization;
using System.Text.Json.Nodes;

namespace LiteAgensh;

internal sealed class EpochState(RunContext run)
{
    internal record Observation(
        long Epoch,
        string Phase,
        string Reason,
        long Deadline,
        long DrainUntil
    );

    internal record Saved(string? Id, string? Identity, string? Execution);

    internal record Turn(string Session, long Channel, string Prompt);

    internal static Observation Current(Db db)
    {
        var row = db.Rows(
            """
            SELECT epoch,phase,stop_reason,deadline_at,drain_until FROM epochs
            ORDER BY epoch DESC LIMIT 1
            """
        )[0];
        return new(
            row.Num("epoch")!.Value,
            row.Require("phase"),
            row.Require("stop_reason"),
            row.Num("deadline_at") ?? 0,
            row.Num("drain_until") ?? 0
        );
    }

    internal long Activate() =>
        run.Store.Write(db =>
        {
            var previous = Current(db);
            RequireUsable(db);
            if (
                db.Meta("final_verdict") != "Unverified"
                || previous.Phase == "Quiescent" && previous.Reason != "Paused"
                || ReadMeter(db) < 0
                || ReadMeter(db) >= run.Config.AllowanceNano
            )
                throw new RunError("unavailable", "This run cannot start another epoch.");
            long epoch = checked(previous.Epoch + 1);
            var deadline =
                previous.Deadline != 0
                    ? previous.Deadline
                    : run.Now + (long)run.Config.DurationSeconds * 1000;
            if (previous.Phase == "Quiescent")
                db.Execute("UPDATE peers SET needs_bootstrap=1");
            CausalLog.FenceAll(db);
            db.Execute(
                "UPDATE session_meters SET exec_state='Unmeasured' WHERE exec_state='Running'"
            );
            var phase = previous.Phase is "Draining" or "Settling" ? previous.Phase : "Open";
            db.Execute(
                """
                INSERT INTO epochs(epoch,phase,stop_reason,started_at,deadline_at,drain_until)
                VALUES($1,$2,$3,$4,$5,$6)
                """,
                epoch,
                phase,
                phase == "Open" ? "None" : previous.Reason,
                run.Now,
                deadline,
                previous.DrainUntil == 0 ? null : previous.DrainUntil
            );
            db.Execute(
                "UPDATE control_signals SET epoch=$1 WHERE epoch=$2 AND consumed_at IS NULL",
                epoch,
                previous.Epoch
            );
            return epoch;
        });

    internal static void RequireUsable(Db db)
    {
        if (
            !string.IsNullOrEmpty(db.Meta("cleanup_intent"))
            || db.Number("SELECT count(*) FROM effect_scopes WHERE state<>'Stopped'") != 0
        )
            throw new RunError(
                "unavailable",
                "Cleanup or an unsettled effect scope prevents the operation."
            );
    }

    internal static void Signal(Db db, string reason, long now)
    {
        var current = Current(db);
        if (current.Phase is not ("Open" or "Draining"))
            throw new RunError("unavailable", "No active epoch accepts this signal.");
        db.Execute(
            "INSERT OR IGNORE INTO control_signals(epoch,reason,created_at) VALUES($1,$2,$3)",
            current.Epoch,
            reason,
            now
        );
    }

    private static bool HasPendingSignal(Db db, long epoch) =>
        db.Number(
            "SELECT EXISTS(SELECT 1 FROM control_signals WHERE epoch=$1 AND consumed_at IS NULL)",
            epoch
        ) != 0;

    internal Observation Observe(bool busy, bool cancelled)
    {
        var observed = run.Store.Read(db =>
        {
            var state = Current(db);
            bool change =
                cancelled
                || HasPendingSignal(db, state.Epoch)
                || state.Phase == "Open" && run.Now >= state.Deadline
                || state.Phase == "Draining" && (!busy || run.Now >= state.DrainUntil);
            return (state, change);
        });
        if (observed.state.Phase == "Settling" || !observed.change)
            return observed.state;
        return AdvanceClockOrSignal(busy, cancelled);
    }

    private Observation AdvanceClockOrSignal(bool busy, bool cancelled) =>
        run.Store.Write(db =>
        {
            var state = Current(db);
            if (state.Phase == "Settling")
                return state;
            var signal = db.Rows(
                    """
                    SELECT id,reason FROM control_signals WHERE epoch=$1 AND consumed_at IS NULL
                    ORDER BY id LIMIT 1
                    """,
                    state.Epoch
                )
                .SingleOrDefault();
            if (signal != null)
            {
                db.Execute(
                    "UPDATE control_signals SET consumed_at=$1 WHERE id=$2",
                    run.Now,
                    signal.Num("id")
                );
                Stop(db, signal.Require("reason"));
            }
            else if (cancelled)
                Stop(db, "Paused");
            else
            {
                if (state.Phase == "Open" && run.Now >= state.Deadline)
                    db.Execute(
                        """
                        UPDATE epochs SET phase='Draining',stop_reason='TimeLimit',drain_until=$1
                        WHERE epoch=$2
                        """,
                        state.Deadline + (long)run.Config.DrainSeconds * 1000,
                        state.Epoch
                    );
                state = Current(db);
                if (state.Phase == "Draining" && (!busy || run.Now >= state.DrainUntil))
                    Stop(db, "TimeLimit");
            }
            return Current(db);
        });

    internal static void Stop(Db db, string reason)
    {
        var state = Current(db);
        if (state.Phase == "Quiescent" || state.Phase == "Settling" && reason != "FaultedClosed")
            return;
        db.Execute(
            "UPDATE epochs SET phase='Settling',stop_reason=$1 WHERE epoch=$2",
            reason,
            state.Epoch
        );
        CausalLog.FenceAll(db);
    }

    internal Saved Previous(string peer) =>
        run.Store.Read(db =>
        {
            var r = db.Rows(
                    """
                    SELECT saved_session_id,sdk_identity,exec_state FROM peers LEFT
                    JOIN session_meters
                    ON session_id=saved_session_id AND session_meters.peer=peers.peer
                    WHERE peers.peer=$1
                    """,
                    peer
                )
                .Single();
            return new Saved(r.Str("saved_session_id"), r.Str("sdk_identity"), r.Str("exec_state"));
        });

    internal long? Reserve(
        string peer,
        string id,
        string identity,
        Saved saved,
        long? reading,
        bool fresh
    ) =>
        run.Store.Write<long?>(db =>
        {
            var current = Current(db);
            bool canAttach =
                current.Phase == "Open"
                && run.Now < current.Deadline
                && !HasPendingSignal(db, current.Epoch);
            if (fresh && !canAttach)
                return null;
            if (fresh)
            {
                db.Execute(
                    "INSERT INTO session_meters VALUES($1,$2,$3,0,'Idle')",
                    id,
                    peer,
                    identity
                );
                db.Execute(
                    "UPDATE peers SET saved_session_id=$1,needs_bootstrap=1 WHERE peer=$2",
                    id,
                    peer
                );
            }
            else if (saved.Execution == "Unmeasured")
                Charge(db, id, reading);
            if (!canAttach || Current(db).Phase != "Open")
                return null;
            var meter = ReadMeter(db);
            if (meter < 0 || meter >= run.Config.AllowanceNano)
            {
                Stop(db, meter < 0 ? "FaultedClosed" : "SoftCostLimit");
                return null;
            }
            var old = db.Number("SELECT chan_token FROM peers WHERE peer=$1", peer);
            if (old > 0 || old <= -long.MaxValue)
                throw new RunError("fault", "Channel cannot be reserved.");
            var channel = Transitions.Reserve(old);
            db.Execute("UPDATE peers SET chan_token=$1 WHERE peer=$2", channel, peer);
            return channel;
        });

    internal Turn? Begin(string peer, string session, long channel, bool idleWake) =>
        run.Store.Write<Turn?>(db =>
        {
            var state = Current(db);
            if (HasPendingSignal(db, state.Epoch))
                return null;
            bool channelReady =
                db.Number(
                    "SELECT count(*) FROM effect_scopes WHERE scope_id=$1 AND state='Active'",
                    "channel:" + peer
                ) == 1;
            bool costsKnown =
                db.Number("SELECT count(*) FROM session_meters WHERE exec_state='Unmeasured'") == 0;
            var meter = ReadMeter(db);
            if (
                state.Phase != "Open"
                || run.Now >= state.Deadline
                || !channelReady
                || !costsKnown
                || meter < 0
                || meter >= run.Config.AllowanceNano
            )
                return null;
            var high = db.Number("SELECT MAX(seq) FROM causal_log");
            var p = db.Rows(
                    """
                    SELECT needs_bootstrap FROM peers WHERE peer=$1 AND saved_session_id=$2
                    AND chan_token=$3 AND turn_snap=-1
                    """,
                    peer,
                    session,
                    channel
                )
                .SingleOrDefault();
            if (p == null)
                return null;
            var unread = CausalLog.Unread(db, peer, high);
            bool bootstrap = p.Num("needs_bootstrap") == 1;
            if (!bootstrap && !idleWake && unread.Count == 0)
                return null;
            var board = new TeamBoard(run);
            var summary = bootstrap
                ? new JsonObject
                {
                    ["organization"] = board.Organization(db),
                    ["tasks"] = Wire.Array(db.Rows("SELECT id,title,state FROM tasks ORDER BY id")),
                    ["proposals"] = Wire.Array(
                        db.Rows(
                            "SELECT id,title,status,head_oid AS headOid FROM proposals ORDER BY id"
                        )
                    ),
                }
                : null;
            if (
                db.Execute(
                    """
                    UPDATE session_meters SET exec_state='Running' WHERE session_id=$1 AND peer=$2
                    AND exec_state='Idle'
                    """,
                    session,
                    peer
                ) != 1
            )
                throw new RunError("fault", "Session is already executing.");
            db.Execute("DELETE FROM meta WHERE key=$1", "native_dispatch:" + session);
            db.Execute("UPDATE peers SET turn_snap=$1,inflight_imm=$1 WHERE peer=$2", high, peer);
            var prompt = $"""
                You are {peer}, an equal member of a self-organizing coding team. Gather team
                context, claim useful work, act in your own worktree, verify it, and cooperate on
                integration. Use the LiteAgensh collaboration tools to communicate. Preserve the
                operator checkout. Honor its AGENTS.md. Close the root task only when the goal is
                satisfied.
                Goal: {run.Goal}
                Worktree: {run.PeerPath(peer)}
                Integration ref: {run.TargetRef}
                {summary?.ToJsonString()}
                New events: {unread.ToJsonString()}
                """;
            return new Turn(session, channel, prompt);
        });

    internal void Complete(
        string peer,
        Turn turn,
        long? reading,
        bool acknowledged,
        string? fault = null
    ) =>
        run.Store.Write(db =>
        {
            var state = Current(db);
            if (
                db.Number(
                    """
                    SELECT count(*) FROM session_meters WHERE session_id=$1 AND peer=$2
                    AND exec_state='Running'
                    """,
                    turn.Session,
                    peer
                ) != 1
            )
                return;
            if (acknowledged && reading.HasValue && state.Phase is "Open" or "Draining")
            {
                if (
                    db.Number(
                        """
                        SELECT count(*) FROM peers WHERE peer=$1 AND saved_session_id=$2
                        AND turn_snap>=0 AND chan_token=$3
                        """,
                        peer,
                        turn.Session,
                        turn.Channel
                    ) != 1
                )
                    throw new RunError("stale", "Outstanding turn lost its identity.");
                if (Charge(db, turn.Session, reading))
                    db.Execute(
                        """
                        UPDATE peers SET
                            base_cursor=CASE WHEN base_cursor>=0 AND turn_snap>=base_cursor
                                             THEN turn_snap ELSE -1 END,
                            imm_cursor=CASE WHEN imm_cursor>=0 AND inflight_imm>=imm_cursor
                                            THEN inflight_imm ELSE -1 END,
                            turn_snap=-1,needs_bootstrap=0 WHERE peer=$1
                        """,
                        peer
                    );
            }
            else
                Charge(db, turn.Session, reading);
            var meter = ReadMeter(db);
            if (fault != null)
                db.SetMeta("last_fault", fault);
            if (meter < 0 || fault != null)
                Stop(db, "FaultedClosed");
            else if (state.Phase == "Open" && meter >= run.Config.AllowanceNano)
                Stop(db, "SoftCostLimit");
            else if (!acknowledged && state.Phase != "Settling")
                Stop(db, state.Phase == "Draining" ? "TimeLimit" : "Paused");
        });

    private static long ReadMeter(Db db) =>
        long.Parse(db.Meta("meter")!, CultureInfo.InvariantCulture);

    private static bool Charge(Db db, string session, long? reading)
    {
        var baseline = db.Number(
            "SELECT cumulative_nano_aiu FROM session_meters WHERE session_id=$1",
            session
        );
        var total = ReadMeter(db);
        var updated = Transitions.Account(total, baseline, reading ?? -1);
        db.SetMeta("meter", updated.ToString(CultureInfo.InvariantCulture));
        bool qualified = reading >= baseline;
        if (qualified)
            db.Execute(
                """
                UPDATE session_meters SET exec_state='Idle',cumulative_nano_aiu=$2
                WHERE session_id=$1
                """,
                session,
                reading
            );
        else
            db.Execute(
                "UPDATE session_meters SET exec_state='Unmeasured' WHERE session_id=$1",
                session
            );
        if (updated < 0)
            Stop(db, "FaultedClosed");
        return qualified && updated >= 0;
    }

    internal void Settle(bool forceFault = false) =>
        run.Store.Write(db =>
        {
            if (
                db.Number("SELECT count(*) FROM effect_scopes WHERE state!='Stopped'") != 0
                || db.Number("SELECT count(*) FROM proposals WHERE status='committing'") != 0
            )
                throw new RunError("ownership", "Run still owns an unsettled effect.");
            db.Execute(
                "UPDATE session_meters SET exec_state='Unmeasured' WHERE exec_state='Running'"
            );
            bool unknown =
                db.Number("SELECT count(*) FROM session_meters WHERE exec_state!='Idle'") > 0;
            if (unknown)
                db.SetMeta("meter", "-1");
            if (forceFault || unknown || ReadMeter(db) < 0)
                Stop(db, "FaultedClosed");
            var current = Current(db);
            if (current.Phase != "Settling")
                throw new RunError("fault", "Expected a settling epoch.");
            db.Execute(
                "UPDATE epochs SET phase='Quiescent',ended_at=$1 WHERE epoch=$2",
                run.Now,
                current.Epoch
            );
        });
}
