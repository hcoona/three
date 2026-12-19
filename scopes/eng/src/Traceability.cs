using System.Text.Json;

namespace Eng;

// A declaration is not a verdict. Retain all original fields for comparison
// with the caller's expected selection, including review-only obligations.
internal sealed record Route(string Owner, string Id, string Kind, string Basis, string Requirement,
    string Acceptance, string Implementation, string Symbol, string Refinement, string? Predicate = null,
    string? Spec = null, string? Operator = null, string? Config = null, string? Property = null,
    string? Manual = null, string? Test = null, string? Witness = null)
{
    public IEnumerable<string> Paths()
    {
        yield return Requirement.Split('#')[0];
        yield return Acceptance.Split('#')[0];
        yield return Implementation;
        if (Test != null) yield return Test;
        if (Spec != null) yield return Spec;
        if (Config != null) yield return Config;
    }
}

internal sealed record RecordLink(string Owner, string Id, string Title, string Record, string Status,
    string? Label = null, string? Rule = null, string? Harness = null, string? Mode = null, string? Example = null);

internal sealed record Guide(OwnerInfo Owner, string Index, string? ParentRoot);
internal sealed record Constraint(RecordLink Declaration, string RuleOwner, string HarnessOwner, string RequirementId);
internal sealed record Obligation(Route Declaration, string[] Bases, string ImplementationOwner, string? TestOwner,
    string[]? References = null, string[]? Reasons = null)
{
    public IEnumerable<string> Files() => Declaration.Paths()
        .Concat(Bases.Where(b => !b.StartsWith("https://", StringComparison.Ordinal)).Select(b => b.Split('#')[0]))
        .Concat(References ?? []);
}
internal sealed record TraceObservations(ScopeInfo[] Scopes, IReadOnlyDictionary<string, string> Files);
internal sealed record TraceInfo(Guide[] Guides, Constraint[] Decisions, Obligation[] Requirements,
    TraceObservations? Observations = null);

internal sealed class Traceability(ScopeInfo[] scopes, IReadOnlySet<RepoPath> files, Func<string, string> ownerAt)
{
    internal static string[] Kinds(ScopeInfo scope) =>
        scope.Contracts is { Count: > 0 } contracts ? [.. contracts.Keys.Order(StringComparer.Ordinal)] : [scope.Owner.Kind];

    private readonly Dictionary<string, ScopeInfo> byRoot = scopes.ToDictionary(s => s.Owner.Root);

    private static string Docs(ScopeInfo scope) => $"{scope.AssetRoot}/docs";
    private static Guide Index(ScopeInfo scope) => new(scope.Owner, $"{Docs(scope)}/README.md", scope.ParentRoot);
    private static bool Blank(string? value) => string.IsNullOrWhiteSpace(value);

    // Reconcile the two independent heading inventories with the index.
    // Missing, duplicated or foreign observations cannot narrow a response.
    private IEnumerable<Obligation> Obligations(OwnerDocuments[] documents)
    {
        var remaining = byRoot.Keys.ToHashSet();
        foreach (var doc in documents)
        {
            if (doc == null || !remaining.Remove(doc.Owner))
            {
                throw new JsonException("Unexpected or duplicate document owner.");
            }
            var scope = byRoot[doc.Owner];
            var ids = new HashSet<string>();
            var kinds = new HashSet<string>();
            if (ownerAt(Index(scope).Index) != doc.Owner)
            {
                throw new JsonException($"Misattributed index for {doc.Owner}.");
            }
            foreach (var route in doc.Routes)
            {
                if (route == null || route.Owner != doc.Owner || Blank(route.Id) || !ids.Add(route.Id))
                {
                    throw new JsonException($"Missing, duplicate or foreign route under {doc.Owner}.");
                }
                kinds.Add(route.Kind);
                CheckFields(scope, doc, route);
                string? testOwner = null;
                if (route.Test is { } path)
                {
                    testOwner = ownerAt(path);
                    if (byRoot[testOwner].Tests is not { } suite || !scope.EligibleTests.Contains(suite)
                        || !path.StartsWith(suite + "/", StringComparison.Ordinal))
                    {
                        throw new InvalidDataException($"{route.Owner} {route.Id}: ineligible test '{path}' from {testOwner}.");
                    }
                }
                if (!doc.Bases.TryGetValue(route.Requirement, out var sources) || sources == null
                    || sources.Length == 0 || sources[0] != route.Basis || sources.Any(Blank))
                {
                    throw new JsonException($"Missing or inconsistent sources for {doc.Owner} {route.Id}.");
                }
                if (!doc.References.TryGetValue(route.Id, out var related) || related == null
                    || related.Any(p => Blank(p) || !files.Contains(new(p))))
                {
                    throw new JsonException($"Invalid refinement references for {doc.Owner} {route.Id}.");
                }
                yield return new(route, sources, ownerAt(route.Implementation), testOwner,
                    related.Length == 0 ? null : related);
            }
            if (doc.Bases.Count != ids.Count || doc.References.Count != ids.Count
                || !ids.SetEquals(doc.Requirements.Keys) || !ids.SetEquals(doc.Criteria.Keys)
                || !kinds.SetEquals(Kinds(scope)))
            {
                throw new JsonException($"Incomplete or inconsistent declarations under {doc.Owner}.");
            }
        }
        if (remaining.Count != 0)
        {
            throw new JsonException($"Missing document owners: {string.Join(", ", remaining)}.");
        }
    }

    private void CheckFields(ScopeInfo scope, OwnerDocuments doc, Route route)
    {
        var fragment = "#" + route.Id.ToLowerInvariant();
        bool Declared(Dictionary<string, string> declarations, string section, string link) =>
            declarations.TryGetValue(route.Id, out var file) && !Blank(file)
            && file + fragment == link && new RepoPath(file).Parent.Value == $"{Docs(scope)}/{section}"
            && ownerAt(file) == route.Owner;

        bool ModelFile(string? file, string directory) => !Blank(file)
            && new RepoPath(file!).Parent.Value == $"{scope.AssetRoot}/{directory}" && ownerAt(file!) == route.Owner;

        var model = route.Predicate == null
            ? ModelFile(route.Spec, "specs") && ModelFile(route.Config, "verification")
                && !Blank(route.Operator) && !Blank(route.Property)
            : !Blank(route.Predicate) && route is { Spec: null, Operator: null, Config: null, Property: null };
        var witness = route.Manual == null ? !Blank(route.Test) && !Blank(route.Witness)
            : !Blank(route.Manual) && route is { Test: null, Witness: null };

        if (!model || !witness || Blank(route.Basis) || Blank(route.Symbol) || Blank(route.Refinement)
            || !Declared(doc.Requirements, "03-requirements", route.Requirement)
            || !Declared(doc.Criteria, "06-acceptance", route.Acceptance))
        {
            throw new JsonException($"Invalid declaration for {route.Owner} {route.Id}.");
        }
    }

    private IEnumerable<Constraint> Constraints(RecordLink[] records, Dictionary<string, Route> criteria)
    {
        var directories = scopes.ToDictionary(s => $"{Docs(s)}/02-architecture/adr", s => s.Owner.Root);
        var remaining = files.Where(p => directories.ContainsKey(p.Parent.Value)
            && p.Name.EndsWith(".md", StringComparison.Ordinal) && p.Name is not ("README.md" or "0000-template.md"))
            .ToHashSet();
        var ids = new HashSet<(string, string)>();
        foreach (var record in records)
        {
            if (record == null || !remaining.Remove(new(record.Record)) || !ids.Add((record.Owner, record.Id))
                || ownerAt(record.Record) != record.Owner || Blank(record.Title)
                || record.Id.Length != 8 || !record.Id.StartsWith("ADR-", StringComparison.Ordinal)
                || !new RepoPath(record.Record).Name.StartsWith(record.Id[4..] + "-", StringComparison.Ordinal))
            {
                throw new JsonException("Invalid, duplicate or foreign ADR observation.");
            }
            if (record.Status != "Accepted")
            {
                if (record.Status is not ("Proposed" or "Rejected" or "Deprecated" or "Superseded")
                    || record is not { Rule: null, Harness: null, Mode: null, Label: null, Example: null })
                {
                    throw new JsonException($"Invalid status or links for {record.Record}.");
                }
                continue;
            }
            if (record.Mode is not ("Test" or "Review") || Blank(record.Example) || Blank(record.Label)
                || record.Rule == null || record.Harness == null)
            {
                throw new JsonException($"Missing constraints for {record.Record}.");
            }
            var rule = record.Rule.Split('#');
            if (rule.Length != 2 || Blank(rule[1]))
            {
                throw new JsonException($"Expected a rule heading for {record.Record}.");
            }
            var ruleOwner = ownerAt(rule[0]);
            var docs = Docs(byRoot[ruleOwner]);
            if (!rule[0].StartsWith(docs + "/", StringComparison.Ordinal)
                || rule[0].StartsWith(docs + "/00-human-input/", StringComparison.Ordinal)
                || (directories.ContainsKey(new RepoPath(rule[0]).Parent.Value)
                    && rule[0] != $"{docs}/02-architecture/adr/README.md"))
            {
                throw new InvalidDataException($"{record.Record}: expected a current rule, not '{record.Rule}'.");
            }
            if (!criteria.TryGetValue(record.Harness, out var target)
                || (record.Mode == "Test" && target.Manual != null))
            {
                throw new InvalidDataException($"{record.Record}: invalid {record.Mode} target '{record.Harness}'.");
            }
            yield return new(record, ruleOwner, target.Owner, target.Id);
        }
        if (remaining.Count != 0)
        {
            throw new JsonException($"Missing ADR observations, including {remaining.First().Value}.");
        }
    }

    public TraceInfo Resolve(DocumentFacts facts, ContextInfo? focus)
    {
        var obligations = Obligations(facts.Documents).ToArray();
        var criteria = obligations.ToDictionary(r => r.Declaration.Acceptance, r => r.Declaration);
        var decisions = Constraints(facts.Records, criteria).ToArray();
        if (focus?.Owner == null)
        {
            return new(scopes.Select(Index).ToArray(), decisions, obligations);
        }

        // Filter only after the entire graph has passed. Explicit references
        // can add obligations, never inherited guides or decisions.
        var chain = new List<Guide>();
        for (var owner = focus.Owner.Root; owner != null; owner = byRoot[owner].ParentRoot)
        {
            chain.Add(Index(byRoot[owner]));
        }
        chain.Reverse();
        var roots = chain.Select(g => g.Owner.Root).ToHashSet();
        var active = decisions.Where(d => roots.Contains(d.Declaration.Owner)).ToArray();
        var targets = active.Select(d => (d.HarnessOwner, d.RequirementId)).ToHashSet();
        var selected = new List<Obligation>();
        foreach (var item in obligations)
        {
            var r = item.Declaration;
            var reasons = new List<string>();
            if (r.Owner == focus.Owner.Root) reasons.Add("local");
            if (targets.Contains((r.Owner, r.Id))) reasons.Add("harness");
            if (item.Files().Contains(focus.Path)) reasons.Add("reference");
            if (reasons.Count != 0)
            {
                selected.Add(item with { Reasons = reasons.ToArray() });
            }
        }
        return new(chain.ToArray(), active, selected.ToArray());
    }
}
