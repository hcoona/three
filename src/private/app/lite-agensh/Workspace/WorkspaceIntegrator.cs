using System.Text.Json;
using System.Text.Json.Nodes;

namespace LiteAgensh;

internal interface IVerificationRunnerFactory
{
    Task<IVerificationRunner> StartAsync(
        long epoch,
        string workingDirectory,
        CancellationToken cancellationToken
    );
}

internal interface IVerificationRunner : IAsyncDisposable
{
    // A response confirms that the command and its descendants have exited.
    Task<VerificationResult> RunAsync(
        CheckSpec command,
        string logPath,
        CancellationToken cancellationToken
    );
}

internal sealed record VerificationResult(string Status, int? ExitCode);

internal sealed class WorkspaceIntegrator(
    RunContext run,
    GitWorkspace git,
    IVerificationRunnerFactory runners
)
{
    public Task EvaluateAsync(long epoch, long proposalId, CancellationToken cancellationToken)
    {
        // Capture admission before yielding to the controller. Draining can
        // continue this evaluation, but cannot admit the next request.
        var head = run.Store.Read(db =>
            db.Text(
                """
                SELECT head_oid FROM proposals
                WHERE id = $1 AND status = 'open' AND requested = 1
                  AND EXISTS (SELECT 1 FROM epochs WHERE epoch = $2 AND phase = 'Open'
                              AND (deadline_at IS NULL OR deadline_at > $3))
                  AND NOT EXISTS (SELECT 1 FROM control_signals WHERE epoch=$2
                  AND consumed_at IS NULL)
                """,
                proposalId,
                epoch,
                run.Now
            )
        );
        return head is null
            ? Task.CompletedTask
            : Task.Run(
                () => EvaluateAdmittedAsync(epoch, proposalId, head, cancellationToken),
                cancellationToken
            );
    }

    private async Task EvaluateAdmittedAsync(
        long epoch,
        long proposalId,
        string head,
        CancellationToken cancellationToken
    )
    {
        cancellationToken.ThrowIfCancellationRequested();
        var target = git.ResolveTarget(run);
        string candidate;
        try
        {
            candidate = git.PrepareCandidate(run, target, head);
        }
        catch (RunError error)
            when (error.Code is "already_landed" or "ambiguous_base" or "conflict")
        {
            Reject(proposalId, head, error.Code);
            return;
        }

        var requiresApproval =
            run.Config.RequirePeerReview
            || git.TouchesProtectedPath(target, candidate, run.Config.ProtectedPaths);
        if (requiresApproval && !run.Store.Read(db => Approved(db, proposalId, head)))
        {
            Reject(proposalId, head, "approval_required");
            return;
        }

        var attempt = Guid.NewGuid().ToString("N");
        var candidateStage = new CheckStage("candidate", head, run.Config.CandidateChecks);
        var integrationStage = new CheckStage(
            "integration",
            candidate,
            run.Config.IntegrationChecks
        );
        var failed = await RunChecksAsync(
                epoch,
                attempt,
                proposalId,
                cancellationToken,
                candidateStage,
                integrationStage
            )
            .ConfigureAwait(false);
        if (failed is not null)
        {
            Reject(proposalId, head, $"{failed}_check_failed");
            return;
        }

        cancellationToken.ThrowIfCancellationRequested();
        try
        {
            using var update = git.PrepareUpdate(run.TargetRef, target, candidate);
            var precommitted = run.Store.Write(db =>
            {
                bool requested = IsRequested(db, proposalId, head);
                bool accepts =
                    !cancellationToken.IsCancellationRequested
                    && db.Number(
                        """
                        SELECT COUNT(*) FROM epochs WHERE epoch=$1 AND phase IN ('Open','Draining')
                        """,
                        epoch
                    ) == 1;
                bool approved = Approved(db, proposalId, head);
                bool passed =
                    Passed(db, attempt, candidateStage) && Passed(db, attempt, integrationStage);
                bool stopped =
                    db.Text("SELECT state FROM effect_scopes WHERE scope_id='verify'") == "Stopped";
                if (
                    Transitions.CanPrecommit(
                        requested,
                        accepts,
                        requiresApproval,
                        approved,
                        passed,
                        stopped
                    )
                )
                {
                    return ChangeProposal(db, proposalId, head, "open", "committing", "committing");
                }
                if (requested && accepts && requiresApproval && !approved)
                {
                    ChangeProposal(db, proposalId, head, "open", "open", "approval_required");
                }
                else if (requested && accepts)
                    throw new RunError(
                        "verification",
                        "The verified integration attempt could not be established."
                    );
                return false;
            });

            if (!precommitted)
            {
                return;
            }

            // Once SQLite commits, even cancellation must allow this attempt
            // to reach reconciliation before the epoch closes.
            update.Commit();
        }
        catch (RunError error) when (error.Code == "stale")
        {
            Reject(proposalId, head, "stale_target");
            return;
        }

        Reconcile();
    }

    public void Reconcile()
    {
        var committing = run.Store.Read(db =>
            db.Rows("SELECT id, head_oid FROM proposals WHERE status = 'committing' ORDER BY id")
        );
        if (committing.Count == 0)
        {
            return;
        }

        var target = git.ResolveTarget(run);
        using var guard = git.Guard((run.TargetRef, target));
        foreach (var proposal in committing)
        {
            var id = proposal["id"]!.GetValue<long>();
            var head = proposal["head_oid"]!.GetValue<string>();
            var landed = git.IsAncestor(head, target);
            run.Store.Write(db =>
            {
                ChangeProposal(
                    db,
                    id,
                    head,
                    "committing",
                    landed ? "integrated" : "open",
                    landed ? "integrated" : "cas_not_applied"
                );
            });
        }
    }

    public async Task<JsonObject> FinalizeAsync(long epoch, CancellationToken cancellationToken)
    {
        var published = run.Store.Read(ReadFinalResult);
        if (published is not null)
        {
            return published;
        }

        Reconcile();
        run.Store.Read(db =>
        {
            RequireQuiescent(db, epoch);
            return true;
        });

        var target = git.ResolveTarget(run);
        var attempt = Guid.NewGuid().ToString("N");
        var stage = new CheckStage("final", target, run.Config.FinalChecks);
        var failed = await RunChecksAsync(epoch, attempt, null, cancellationToken, stage)
            .ConfigureAwait(false);
        cancellationToken.ThrowIfCancellationRequested();
        using var guard = git.Guard((run.TargetRef, target));
        return run.Store.Write(db =>
        {
            RequireQuiescent(db, epoch);
            var exact = long.TryParse(db.Meta("meter"), out var meter) && meter >= 0;
            var idle =
                db.Number("SELECT COUNT(*) FROM session_meters WHERE exec_state <> 'Idle'") == 0;
            var stop = db.Text("SELECT stop_reason FROM epochs WHERE epoch = $1", epoch);
            bool scopesStopped = AllScopesStopped(db);
            var verdict = Transitions.CanPublishSuccess(
                failed is null && Passed(db, attempt, stage),
                scopesStopped,
                idle,
                exact,
                stop is not null and not "FaultedClosed"
            )
                ? "Passed"
                : "Failed";
            db.SetMeta("final_verdict", verdict);
            db.SetMeta("final_attempt", attempt);
            db.SetMeta("final_oid", target);
            return FinalResult(verdict, attempt, target);
        });
    }

    private async Task<string?> RunChecksAsync(
        long epoch,
        string attempt,
        long? proposalId,
        CancellationToken cancellationToken,
        params CheckStage[] stages
    )
    {
        if (stages.All(stage => stage.Commands.Length == 0))
        {
            return null;
        }

        var logDirectory = Path.Combine(run.Config.StatePath, "verification", attempt);
        Directory.CreateDirectory(logDirectory);
        await using var runner = await runners
            .StartAsync(epoch, run.CheckPath, cancellationToken)
            .ConfigureAwait(false);
        foreach (var stage in stages)
        {
            if (stage.Commands.Length == 0)
            {
                continue;
            }

            cancellationToken.ThrowIfCancellationRequested();
            git.Checkout(run, stage.Commit);
            var tree = git.ResolveTree(stage.Commit);
            for (var index = 0; index < stage.Commands.Length; index++)
            {
                cancellationToken.ThrowIfCancellationRequested();
                var command = stage.Commands[index];
                var logPath = Path.Combine(logDirectory, $"{stage.Name}-{index + 1}.log");
                var id = run.Store.Write(db =>
                {
                    db.Execute(
                        """
                        INSERT INTO verification_runs
                        (attempt_id, proposal_id, stage, commit_oid, tree_oid, command_json, status,
                        log_path, created_at)
                        VALUES ($1, $2, $3, $4, $5, $6, 'Running', $7, $8)
                        """,
                        attempt,
                        proposalId,
                        stage.Name,
                        stage.Commit,
                        tree,
                        JsonSerializer.Serialize(
                            new
                            {
                                executable = command.Executable,
                                arguments = command.Arguments,
                                timeoutSeconds = command.TimeoutSeconds,
                            }
                        ),
                        logPath,
                        run.UtcNow.ToUnixTimeMilliseconds()
                    );
                    return db.Number("SELECT last_insert_rowid()");
                });

                var result = await runner
                    .RunAsync(command, logPath, cancellationToken)
                    .ConfigureAwait(false);
                var passed = result is { Status: "Passed", ExitCode: 0 };
                var status = passed || result.Status != "Passed" ? result.Status : "Failed";
                run.Store.Write(db =>
                {
                    db.Execute(
                        "UPDATE verification_runs SET status = $1, exit_code = $2 WHERE id = $3",
                        status,
                        result.ExitCode,
                        id
                    );
                });
                if (!passed)
                {
                    return stage.Name;
                }
            }
        }

        return null;
    }

    private static bool Passed(Db db, string attempt, CheckStage stage) =>
        db.Number(
            """
            SELECT COUNT(*) FROM verification_runs
            WHERE attempt_id = $1 AND stage = $2 AND commit_oid = $3 AND status = 'Passed'
            AND exit_code = 0
            """,
            attempt,
            stage.Name,
            stage.Commit
        ) == stage.Commands.Length;

    private static bool IsRequested(Db db, long id, string head) =>
        db.Number(
            """
            SELECT COUNT(*) FROM proposals WHERE id = $1 AND head_oid = $2 AND status = 'open'
            AND requested = 1
            """,
            id,
            head
        ) == 1;

    private static bool Approved(Db db, long id, string head) =>
        db.Number(
            """
            SELECT COUNT(*) FROM proposals AS p
            JOIN proposal_reviews AS r ON r.id = p.approval_review_id AND r.proposal_id = p.id
            JOIN peers ON peers.peer = r.reviewer
            WHERE p.id = $1 AND p.head_oid = $2 AND p.status = 'open'
              AND r.head_oid = $2 AND r.reviewer <> p.author AND r.decision = 'approve'
            """,
            id,
            head
        ) == 1;

    private void Reject(long id, string head, string reason)
    {
        run.Store.Write(db =>
        {
            ChangeProposal(db, id, head, "open", "open", reason);
        });
    }

    private bool ChangeProposal(
        Db db,
        long id,
        string head,
        string previous,
        string status,
        string outcome
    )
    {
        var now = run.UtcNow.ToUnixTimeMilliseconds();
        var changed = db.Execute(
            """
            UPDATE proposals
            SET status = $1, requested = CASE WHEN $1 = 'committing' THEN 1 ELSE 0 END,
                last_outcome = $2, updated_at = $3
            WHERE id = $4 AND head_oid = $5 AND status = $6 AND ($6 = 'committing' OR requested = 1)
            """,
            status,
            outcome,
            now,
            id,
            head,
            previous
        );
        if (changed == 0)
        {
            return false;
        }

        CausalLog.Append(
            db,
            "coordinator",
            "proposal",
            $"Proposal {id}: {outcome}",
            key: $"proposal:{id}",
            metadata: new JsonObject
            {
                ["proposalId"] = id,
                ["headOid"] = head,
                ["status"] = status,
                ["outcome"] = outcome,
            },
            createdAt: now
        );
        return true;
    }

    private static void RequireQuiescent(Db db, long epoch)
    {
        if (
            db.Text(
                """
                SELECT phase FROM epochs WHERE epoch = $1 AND epoch = (SELECT MAX(epoch)
                FROM epochs)
                """,
                epoch
            ) != "Quiescent"
            || !AllScopesStopped(db)
        )
        {
            throw new RunError(
                "phase",
                "Final verification requires a quiescent run with every scope stopped."
            );
        }

        if (!string.IsNullOrEmpty(db.Meta("cleanup_intent")))
        {
            throw new RunError("phase", "Cleanup has already started.");
        }
    }

    private static bool AllScopesStopped(Db db) =>
        db.Number("SELECT COUNT(*) FROM effect_scopes WHERE state <> 'Stopped'") == 0;

    private static JsonObject? ReadFinalResult(Db db)
    {
        var verdict = db.Meta("final_verdict");
        if (verdict is not ("Passed" or "Failed"))
        {
            return null;
        }

        var attempt = db.Meta("final_attempt")
            ?? throw new RunError("storage", "The final attempt is missing.");
        var target = db.Meta("final_oid")
            ?? throw new RunError("storage", "The final attempt target is missing.");
        return FinalResult(verdict, attempt, target);
    }

    private static JsonObject FinalResult(string verdict, string attempt, string target) =>
        new()
        {
            ["verdict"] = verdict,
            ["attemptId"] = attempt,
            ["targetOid"] = target,
        };

    private sealed record CheckStage(string Name, string Commit, CheckSpec[] Commands);
}
