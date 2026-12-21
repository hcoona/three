namespace Eng;

internal sealed record Site(string Role, string? Owner, string[] Guidance);
internal sealed record Revision(string Commit, Dictionary<string, Site> Files, TraceInfo Trace)
{
    [System.Text.Json.Serialization.JsonIgnore]
    public ScopeInfo[] Scopes => Trace.Observations!.Scopes;
}

internal sealed record RegistrationChange(ScopeInfo? Before, ScopeInfo? After);
internal sealed record Comparison(string[] Added, string[] Removed, RegistrationChange[] Registrations);
internal sealed record Relation(string Root, string Reason, string? From = null);
internal sealed record ReviewItem(string Owner, string Id, string[] Reasons, string[] References);
internal sealed record ReviewView(ScopeInfo[] Scopes, Relation[] Reasons, Guide[] Guides,
    Constraint[] Decisions, ReviewItem[] Requirements);
internal sealed record ImpactInfo(PlanSubject Subject, Change[] Changes, string[] Unknowns, ReviewView Current,
    ReviewView? Prior, Comparison? Comparison, string[]? Pending);

internal static class Impact
{
    // A component's path or direct group can change without removing its ID.
    private static Comparison Compare(ScopeInfo[] previous, ScopeInfo[] current)
    {
        static (string, string) Key(ScopeInfo s) => (s.Owner.Kind, s.Owner.Id ?? s.Owner.Root);
        static IEnumerable<string> Ids(ScopeInfo[] scopes) =>
            scopes.Select(s => s.Owner.Id).OfType<string>();
        static bool Same(ScopeInfo a, ScopeInfo b) =>
            a.Owner.Root == b.Owner.Root && a.Owner.PrimaryProject == b.Owner.PrimaryProject &&
            a.ParentRoot == b.ParentRoot && a.DirectGroup == b.DirectGroup &&
            a.Projects.ToHashSet().SetEquals(b.Projects) &&
            (a.Owner.Participants ?? []).ToHashSet().SetEquals(b.Owner.Participants ?? []) &&
            (a.Contracts ?? new Dictionary<string, string>()).ToHashSet()
                .SetEquals(b.Contracts ?? new Dictionary<string, string>());

        var old = previous.ToDictionary(Key);
        var next = current.ToDictionary(Key);
        var changes = new List<RegistrationChange>();
        foreach (var key in old.Keys.Union(next.Keys).OrderBy(k => k.Item1, StringComparer.Ordinal)
            .ThenBy(k => k.Item2, StringComparer.Ordinal))
        {
            var a = old.GetValueOrDefault(key);
            var b = next.GetValueOrDefault(key);
            if (a == null || b == null || !Same(a, b)) changes.Add(new(a, b));
        }

        return new([.. Ids(current).Except(Ids(previous)).Order(StringComparer.Ordinal)],
            [.. Ids(previous).Except(Ids(current)).Order(StringComparer.Ordinal)], changes.ToArray());
    }

    public static ImpactInfo Analyze(ChangeSet diff, Revision current, Revision? prior)
    {
        var comparison = prior == null ? null : Compare(prior.Scopes, current.Scopes);
        var changes = diff.Changes.Select(c => new Change(c.Status, c.Path,
            c.Status is "A" or "?" ? null : prior?.Files[c.Path],
            c.Status == "D" ? null : current.Files[c.Path])).ToArray();
        var unknowns = new List<string> { "native-dependencies" };
        if (prior == null) unknowns.Add("prior-inventory");
        if (diff.Pending.Any(p => !current.Files.ContainsKey(p))) unknowns.Add("pending-without-site");
        if (changes.Any(c => c.Before is { Owner: null } || c.After is { Owner: null })
            || diff.Pending.Any(p => current.Files.GetValueOrDefault(p) is { Owner: null }))
        {
            unknowns.Add("non-owner-input");
        }
        var after = changes.Where(c => c.After != null).Select(c => c.Path).ToHashSet();
        var before = changes.Where(c => c.Before != null).Select(c => c.Path).ToHashSet();
        after.UnionWith(diff.Pending.Where(current.Files.ContainsKey));
        // A checkout-local import can change a commitment without touching
        // the catalog entry point. A removed module has no current site.
        var catalog = prior == null && changes.Select(c => c.Path).Concat(diff.Pending).Any(p =>
            p.EndsWith(".pkl", StringComparison.OrdinalIgnoreCase) ||
            p.StartsWith("repo/verification/catalog/", StringComparison.Ordinal));
        var currentView = Review(current, after, comparison?.Registrations.Select(c => c.After), catalog);
        var priorView = prior == null ? null : Review(prior, before, comparison!.Registrations.Select(c => c.Before));
        return new(diff.Subject, changes, unknowns.ToArray(), currentView, priorView, comparison,
            diff.Pending.Length == 0 ? null : diff.Pending);
    }

    private static ReviewView Review(Revision revision, HashSet<string> paths, IEnumerable<ScopeInfo?>? deltas,
        bool catalog = false)
    {
        var scopes = revision.Scopes.ToDictionary(s => s.Owner.Root);
        var ids = revision.Scopes.Where(s => s.Owner.Id != null).ToDictionary(s => s.Owner.Id!, s => s.Owner.Root);
        var neighbors = scopes.Keys.ToDictionary(root => root, _ => new List<Relation>());
        foreach (var scope in scopes.Values)
        {
            var root = scope.Owner.Root;
            if (scope.DirectGroup is { } group)
            {
                neighbors[group].Add(new(root, "member", group));
                neighbors[root].Add(new(group, "direct-group", root));
            }
            foreach (var participant in scope.Owner.Participants ?? [])
            {
                var peer = ids[participant];
                neighbors[root].Add(new(peer, "participant", root));
                neighbors[peer].Add(new(root, "joint-contract", peer));
            }
        }

        var reached = new HashSet<string>();
        var reasons = new HashSet<Relation>();
        var pending = new Queue<string>();
        void Add(Relation reason)
        {
            reasons.Add(reason);
            if (reached.Add(reason.Root)) pending.Enqueue(reason.Root);
        }
        foreach (var file in paths)
        {
            if (revision.Files[file].Owner is { } owner) Add(new(owner, "changed-file"));
        }
        if (deltas != null)
        {
            foreach (var changed in deltas.OfType<ScopeInfo>()) Add(new(changed.Owner.Root, "registration"));
        }
        else if (catalog)
        {
            foreach (var root in scopes.Keys) Add(new(root, "catalog"));
        }
        while (pending.TryDequeue(out var source))
        {
            foreach (var edge in neighbors[source]) Add(edge);
        }

        // Enclosure supplies guidance, not more expansion edges. References
        // and harness targets can add promises but not inherited decisions.
        var chain = new HashSet<string>();
        foreach (var root in reached)
        {
            for (var p = root; p != null && chain.Add(p); p = scopes[p].ParentRoot) { }
        }
        var trace = revision.Trace;
        var decisions = trace.Decisions.Where(d =>
            chain.Contains(d.Declaration.Owner) || paths.Contains(d.Declaration.Record)
            || paths.Contains(d.Declaration.Rule!.Split('#')[0])
            || paths.Contains(d.Declaration.Harness!.Split('#')[0])).ToArray();
        var targets = decisions.Select(d => (d.HarnessOwner, d.RequirementId)).ToHashSet();
        var items = new List<ReviewItem>();
        foreach (var row in trace.Requirements)
        {
            var r = row.Declaration;
            var matched = row.Files().Intersect(paths).Order(StringComparer.Ordinal).ToArray();
            var why = new List<string>();
            if (reached.Contains(r.Owner)) why.Add("scope");
            if (matched.Length > 0) why.Add("reference");
            if (targets.Contains((r.Owner, r.Id))) why.Add("harness");
            if (why.Count > 0) items.Add(new(r.Owner, r.Id, why.ToArray(), matched));
        }
        return new(revision.Scopes.Where(s => reached.Contains(s.Owner.Root)).ToArray(),
            [.. reasons.OrderBy(r => r.Root, StringComparer.Ordinal).ThenBy(r => r.Reason, StringComparer.Ordinal)
                .ThenBy(r => r.From, StringComparer.Ordinal)],
            trace.Guides.Where(g => chain.Contains(g.Owner.Root)).ToArray(), decisions, items.ToArray());
    }
}
