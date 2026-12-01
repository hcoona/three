using WorkflowDelivery.CI;

namespace WorkflowDelivery.Repository;

internal sealed record PythonPytestOperation(string Runner, string Variant,
    Dictionary<string, string> Dimensions);
internal sealed record PythonFactsEndpoint(GitRevision Revision,
    PythonProjectDependencies[] Projects, PythonPytestConfiguration Configuration,
    PythonPytestOperation Operation, ProjectFacts[] Packages, PythonInputBinding[] Inputs,
    VerificationInputs? Verification = null);
internal sealed record PythonFactAssembly(PlanRequest Request, SelectionReason[] PairedReasons);

// Compose supplied native answers and actual checks; the shared core plans execution.
internal static class PythonFactsAssembler
{
    internal const string Scope = "python/native-paired-facts-v1";

    internal static PythonFactAssembly Assemble(PythonFactsEndpoint basis,
        PythonFactsEndpoint candidate, string[] changedPaths, bool full,
        SelectionReason[]? pairedReasons = null)
    {
        var before = Endpoint(basis);
        var after = Endpoint(candidate);
        PythonOwnerImpact[] impacts = PythonOwnerProjection.Project(before.Owners,
            after.Owners, changedPaths, pairedReasons);
        var reasons = impacts.SelectMany(impact => impact.Owners.Select(owner =>
            new SelectionReason(impact.Path, impact.Revision, owner))).Distinct().ToArray();
        string[] unaffected = impacts.GroupBy(impact => impact.Path, StringComparer.Ordinal)
            .Where(group => group.All(impact => impact.Owners.Length == 0))
            .Select(group => group.Key).Order(StringComparer.Ordinal).ToArray();
        return new(new(before.Facts with { UnaffectedPaths = Present(basis, unaffected) },
            after.Facts with { UnaffectedPaths = Present(candidate, unaffected) },
            changedPaths, full), reasons);
    }

    private static (RepositoryFacts Facts, PythonOwnerEndpoint Owners) Endpoint(
        PythonFactsEndpoint endpoint)
    {
        PythonPytestTargetSet targets = PythonPytestTargets.Bind(endpoint.Configuration,
            endpoint.Revision, endpoint.Projects);
        CheckSpec[] checks = PythonPytestChecks.Expand(endpoint.Configuration, targets,
            endpoint.Operation);
        var owners = new List<ProjectFacts>();
        var quality = new List<PythonQualityBinding>();
        var inputs = new List<PythonInputBinding>(endpoint.Inputs);
        string[] directories = endpoint.Projects.Select(project => project.Directory).ToArray();
        foreach ((PythonPytestTarget target, CheckSpec check) in targets.Targets.Zip(checks))
        {
            string id = "pytest:" + target.Target;
            owners.Add(new(id, target.Member ?? ".", [], [], null, null, [check],
                target.Inputs, CheckOrigin.NativeRetained));
            quality.Add(new(id, target.Member, target.Inputs));
        }
        foreach (ProjectFacts package in endpoint.Packages)
        {
            if (!endpoint.Projects.Any(project => project.Directory == package.Directory) ||
                (package.Directory == "." && package.OwnedPaths is null))
                throw new InvalidDataException("Python package has no exact native member scope.");
            if (package.OwnedPaths is { } explicitPaths &&
                explicitPaths.Distinct(StringComparer.Ordinal).Count() != explicitPaths.Length)
                throw new InvalidDataException("Duplicate supplied Python package input.");
            foreach (string path in package.OwnedPaths ?? [])
            {
                ImpactPlanner.ValidatePath(path);
                inputs.Add(new(path, [], [package.Id]));
            }
            // Resolve over all native members, including nested input-only producers.
            string[] paths = endpoint.Revision.Entries.Select(entry => entry.Path)
                .Where(path => package.Directory != "." &&
                    GitPathOwnership.NearestDirectory(path, directories) == package.Directory)
                .Concat(package.OwnedPaths ?? []).Distinct(StringComparer.Ordinal)
                .Order(StringComparer.Ordinal).ToArray();
            string[] committed = Present(endpoint, paths);
            owners.Add(package with { OwnedPaths = committed });
            quality.Add(new(package.Id, package.Directory, committed));
        }
        if (endpoint.Verification is { } adopted)
        {
            foreach (VerificationUnit proof in adopted.Units.Where(unit =>
                unit.Work.Verification?.Kind == VerificationKind.Z3Proof))
            {
                string id = proof.Work.Key.Target;
                string directory = NodePackageChecks.Parent(proof.Work.Verification!.Module!);
                owners.Add(new(id, directory, [], [], null, null, [], [],
                    CheckOrigin.NativeRetained));
                quality.Add(new(id, null, []));
            }
            foreach (ProjectFacts member in adopted.InputOnlyProjects(directories.Select(
                directory => (directory, directory)), owners))
            {
                owners.Add(member);
                quality.Add(new(member.Id, member.Directory, []));
            }
        }
        foreach (ProjectFacts owner in owners)
            ImpactPlanner.ValidateQualityOwner(owner, endpoint.Verification?.Units);
        inputs.Add(new(targets.ConfigurationFile, [], targets.Targets.Select(target =>
            "pytest:" + target.Target).ToArray()));
        var present = endpoint.Revision.Entries.Select(entry => entry.Path)
            .ToHashSet(StringComparer.Ordinal);
        var facts = new RepositoryFacts(endpoint.Revision.Commit, Scope, owners.ToArray(),
            inputs.Where(input => input.Owners.Length != 0 && present.Contains(input.Path))
                .Select(input => new SharedInput(input.Path, input.Owners)).ToArray(), [], []);
        if (endpoint.Verification is { } verification)
        {
            facts = verification.Attach(facts);
            // Known check-only paths need no synthetic native owner in the paired UV closure.
            inputs.AddRange(verification.Inputs.Select(input =>
                new PythonInputBinding(input.Path, [], input.Consumers)));
        }
        // Empty selection validates all available checks/relations and prerequisites.
        // Its result is not imported as selection; paired closure still runs below.
        CiPlanner.Plan(new(facts, facts, [], false));
        return (facts, new(endpoint.Revision, endpoint.Projects, quality.ToArray(),
            inputs.ToArray()));
    }

    private static string[] Present(PythonFactsEndpoint endpoint, string[] paths)
    {
        var committed = endpoint.Revision.Entries.Select(entry => entry.Path)
            .ToHashSet(StringComparer.Ordinal);
        return paths.Where(committed.Contains).ToArray();
    }
}
