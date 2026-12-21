namespace Eng;

internal sealed record ManualItem(string Owner, string Id, string Reason);

internal sealed record CompletionInfo(string Base, string Head, bool Dirty, int ChangedPaths, string State,
    string[] Steps, ReviewItem[] Affected, string[] Unknowns, ManualItem[] Manual, JobReference Job,
    ReviewReference Review);

internal static class AgentStatus
{
    internal const string Handoff = "ENG_AGENT_HANDOFF";

    internal static async Task<(string Root, GitChanges Git)> OpenAsync()
    {
        var checkout = await Checkout.OpenAsync(Environment.CurrentDirectory, ProcessRunner.RunAsync,
            new Disk(), rejectWarnings: true);
        return (checkout.Root, new GitChanges(checkout.Root, ProcessRunner.RunAsync));
    }

    private static Result Unavailable() =>
        Result.Error(new("completion-unavailable", "Cannot confirm a stable checkout and selected handoff."));

    internal static async Task<Result> RunAsync(string revision, string? handoff)
    {
        try
        {
            var (root, git) = await OpenAsync();
            var basis = await git.Pin(revision);
            var work = await git.ObserveAsync();
            var folder = handoff ?? Environment.GetEnvironmentVariable(Handoff);
            var result = await InspectAsync(root, git, basis, work, folder, AgentEvidence.Read(root, folder));
            return basis == await git.Pin(revision) ? result : Unavailable();
        }
        catch (Exception ex) when (AgentFiles.Unavailable(ex))
        {
            return Unavailable();
        }
    }

    // ENG-015. Reuse the full planning operation, never invoke the runner
    // or infer that a matching case list constitutes a passing decision.
    internal static async Task<Result> InspectAsync(string root, GitChanges git, string basis,
        WorkState work, string? folder, AgentEvidence? evidence)
    {
        var result = await Program.RunAsync(null, root, ProcessRunner.RunAsync, new Disk(),
            documents: TraceReader.ReadAsync, planning: new(basis, Full: true));
        if (result.Impact is not { } impact || result.Plan is not { } plan || result.Trace is not { } trace)
        {
            return new([.. result.Diagnostics, .. Unavailable().Diagnostics]);
        }
        var job = evidence == null ? new JobReference("missing")
            : await evidence.CorrelateAsync(git, basis, work, result);
        var review = evidence?.InspectReview(job) ?? new ReviewReference("unbound");
        var diagnostics = new List<Diagnostic>();
        var idle = work.Head == basis && !work.Dirty && impact.Changes.Length == 0
            && impact.Pending == null && evidence == null;
        if (!idle)
        {
            if (job.State != "matched")
            {
                diagnostics.Add(new("job-" + job.State,
                    "No matching publication. Check the selected attempt and final inputs or report the gap."));
            }
            else
            {
                if (job.Failures is { Length: > 0 })
                    diagnostics.Add(new("checks-failed", "The observed attempt has failures."));
                if (job.Gaps is { Length: > 0 })
                    diagnostics.Add(new("evidence-incomplete", "The observed attempt has gaps."));
            }
            if (review.State == "open")
                diagnostics.Add(new("review-open", "The supplied review reports outstanding concerns."));
            else if (review.State != "referenced")
                diagnostics.Add(new("review-incomplete", "No matching independent review reference."));
        }

        var manual = trace.Requirements.Select(r => r.Declaration).Where(r => r.Manual != null)
            .Select(r => new ManualItem(r.Owner, r.Id, r.Manual!));
        if (impact.Subject.Checkout != work.Head || work != await git.ObserveAsync()
            || evidence?.Key != AgentEvidence.Read(root, folder)?.Key)
        {
            return Unavailable();
        }
        var state = idle ? "idle" : diagnostics.Count == 0 ? "recorded" : "attention";
        var paths = impact.Changes.Select(c => c.Path).Union(impact.Pending ?? [], StringComparer.Ordinal).Count();
        return new([.. diagnostics], Completion: new(basis, work.Head, work.Dirty, paths,
            state, [.. plan.Steps.Keys], impact.Current.Requirements, impact.Unknowns, [.. manual], job, review));
    }
}
