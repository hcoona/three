namespace WorkflowDelivery.CI;

internal static class CiPlanner
{
    internal static CiPlan Plan(PlanRequest request,
        IReadOnlyCollection<SelectionReason>? pairedReasons = null) =>
        PlanSelected(request, ImpactPlanner.SelectProjects(request, pairedReasons));

    internal static CiPlan PlanSelected(PlanRequest request,
        IReadOnlyDictionary<string, HashSet<SelectionReason>> reasons,
        IReadOnlyDictionary<string, HashSet<SelectionReason>>? allNativeReasons = null)
    {
        // Callers can partition native selections, but hydrated facts must remain complete.
        ImpactPlanner.SelectProjects(request with { ChangedPaths = [], Full = false });
        Dictionary<string, ProjectFacts> candidate = request.Candidate.Projects
            .ToDictionary(project => project.Id, StringComparer.Ordinal);

        var available = new Dictionary<CheckKey, CheckSpec>();
        foreach (ProjectFacts project in candidate.Values)
            foreach (CheckSpec check in project.Checks)
                AddCheck(available, check);
        VerificationUnit[] verification = request.Candidate.Verification ?? [];
        foreach (VerificationUnit unit in verification)
            AddCheck(available, unit.Work);
        ImpactPlanner.ValidatePrerequisites(available);

        var selected = new Dictionary<CheckKey, PlannedCheck>();
        foreach ((string id, HashSet<SelectionReason> why) in reasons)
        {
            if (!candidate.TryGetValue(id, out ProjectFacts? project))
                continue;
            ImpactPlanner.ValidateQualityOwner(project, request.Candidate.Verification);
            string[] presets = project.Origin == CheckOrigin.Preset
                ? [project.QualityPreset!] : [];
            foreach (CheckSpec check in project.Checks)
                SelectCheck(selected, check, presets, why, [project.Origin]);
        }
        SelectVerification(request, allNativeReasons ?? reasons, selected);

        var work = new Queue<CheckKey>(selected.Keys);
        while (work.TryDequeue(out CheckKey? key))
        {
            PlannedCheck owner = selected[key];
            foreach (CheckKey prerequisite in owner.Work.Prerequisites)
            {
                CheckSpec check = available[prerequisite] with { Required = owner.Work.Required };
                if (ClosePrerequisite(owner, check))
                    work.Enqueue(prerequisite);
            }
        }

        return new(
            request.Basis.Revision,
            request.Candidate.Revision,
            request.Candidate.Scope,
            selected.Values
                .OrderBy(x => x.Work.Key.Target, StringComparer.Ordinal)
                .ThenBy(x => x.Work.Key.Check, StringComparer.Ordinal)
                .ThenBy(x => x.Work.Key.Variant, StringComparer.Ordinal)
                .Select(x => x with
                {
                    QualityPresets = x.QualityPresets.Order(StringComparer.Ordinal).ToArray(),
                    Origins = x.Origins.Order().ToArray(),
                    Reasons = x.Reasons
                        .OrderBy(r => r.Path, StringComparer.Ordinal)
                        .ThenBy(r => r.Revision, StringComparer.Ordinal)
                        .ThenBy(r => r.Project, StringComparer.Ordinal)
                        .ToArray(),
                })
                .ToArray(),
            request.Full
        );

        bool ClosePrerequisite(PlannedCheck owner, CheckSpec check)
        {
            if (owner.Work.Verification is null)
                return SelectCheck(selected, check, owner.QualityPresets, owner.Reasons,
                    owner.Origins);

            // A verification dependency inherits selection reasons and required status.
            // Its declaration still determines the executor and preset.
            if (check.Verification is not null)
            {
                string preset = verification.Single(unit => unit.Work.Key == check.Key).Preset;
                return SelectCheck(selected, check, [preset], owner.Reasons, [CheckOrigin.Preset]);
            }

            bool changed = false;
            foreach (ProjectFacts project in candidate.Values.Where(project =>
                project.Checks.Any(item => item.Key == check.Key)))
            {
                ImpactPlanner.ValidateQualityOwner(project, request.Candidate.Verification);
                string[] presets = project.Origin == CheckOrigin.Preset
                    ? [project.QualityPreset!] : [];
                changed |= SelectCheck(selected, check, presets, owner.Reasons, [project.Origin]);
            }
            return changed;
        }
    }

    private static void SelectVerification(PlanRequest request,
        IReadOnlyDictionary<string, HashSet<SelectionReason>> nativeReasons,
        Dictionary<CheckKey, PlannedCheck> selected)
    {
        if (request.Candidate.Verification is not { Length: > 0 } units) return;
        var changed = request.ChangedPaths.ToHashSet(StringComparer.Ordinal);
        var why = units.ToDictionary(unit => unit.Work.Key, _ => new HashSet<SelectionReason>());
        foreach (RepositoryFacts endpoint in new[] { request.Basis, request.Candidate })
        {
            foreach (SharedInput input in endpoint.SharedInputs.Where(input =>
                input.Checks is not null && changed.Contains(input.Path)))
                foreach (CheckKey key in input.Checks!)
                    if (why.TryGetValue(key, out var reasons))
                        reasons.Add(new(input.Path, endpoint.Revision, key.Target));

            // A removed native edge can still reach a surviving registration, and vice versa.
            foreach (VerificationUnit unit in endpoint.Verification ?? [])
                if (why.TryGetValue(unit.Work.Key, out var reasons))
                    foreach (string subject in unit.NativeProjects)
                        if (nativeReasons.TryGetValue(subject, out var native))
                            reasons.UnionWith(native);
        }
        foreach (VerificationUnit unit in units)
        {
            HashSet<SelectionReason> reasons = why[unit.Work.Key];
            if (request.Full)
                reasons.Add(new("<full>", request.Candidate.Revision, unit.Work.Key.Target));
            if (reasons.Count != 0)
                SelectCheck(selected, unit.Work, [unit.Preset], reasons, [CheckOrigin.Preset]);
        }
    }

    private static void AddCheck(Dictionary<CheckKey, CheckSpec> checks, CheckSpec check)
    {
        if (!checks.TryGetValue(check.Key, out CheckSpec? previous))
        {
            checks.Add(check.Key, check);
            return;
        }
        if (!previous.SameTarget(check) ||
            !previous.Prerequisites.ToHashSet().SetEquals(check.Prerequisites))
            throw new InvalidDataException($"Conflicting check definition: {check.Key}");
        checks[check.Key] = previous with { Required = previous.Required || check.Required };
    }

    private static bool SelectCheck(
        Dictionary<CheckKey, PlannedCheck> selected,
        CheckSpec check,
        IEnumerable<string> presets,
        IEnumerable<SelectionReason> reasons,
        IEnumerable<CheckOrigin> origins
    )
    {
        if (!selected.TryGetValue(check.Key, out PlannedCheck? old))
        {
            selected.Add(check.Key, new(check, presets.Distinct().ToArray(),
                reasons.Distinct().ToArray(), origins.Distinct().ToArray()));
            return true;
        }
        string[] mergedPresets = old.QualityPresets.Union(presets).ToArray();
        SelectionReason[] mergedReasons = old.Reasons.Union(reasons).ToArray();
        CheckOrigin[] mergedOrigins = old.Origins.Union(origins).ToArray();
        bool required = old.Work.Required || check.Required;
        bool changed = required != old.Work.Required
            || mergedPresets.Length != old.QualityPresets.Length
            || mergedOrigins.Length != old.Origins.Length
            || mergedReasons.Length != old.Reasons.Length;
        selected[check.Key] = new(old.Work with { Required = required }, mergedPresets,
            mergedReasons, mergedOrigins);
        return changed;
    }
}
