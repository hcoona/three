using WorkflowDelivery.CI;

namespace WorkflowDelivery.Repository;

// Repository engineering inputs select actual supplied checks, never a native target roster.
internal static class PythonRepositoryInputs
{
    private static readonly string[] Shared = [
        ".github/workflows/ci.yml", "eng/scripts/Bootstrap-CiControl.ps1",
        "src/private/app/workflow-delivery/CI/Callers/PythonCiCaller.cs",
        "src/private/app/workflow-delivery/CI/Callers/CiCallerCli.cs",
        "src/private/app/workflow-delivery/CI/Callers/CiCallerTransfer.cs",
        "mise.toml", "mise.lock", "eng/scripts/locked_tool_versions.py",
        "eng/dotnet-frameworks/mise.toml", "eng/dotnet-frameworks/mise.lock"];
    private static readonly string[] Preparation = [
        "pyproject.toml", "uv.lock", "uv.toml", ".python-version", ".config/uv/uv.toml",
        "eng/scripts/sync_python_version.py"];
    private static readonly string[] Pytest = [
        "conftest.py", "pytest.ini", "eng/scripts/test-python.sh",
        "src/private/app/workflow-delivery/CI/Callers/LocalPythonCiCaller.cs"];
    // Read by the retired-Buddy guard in tests/eng/test_general_ci_workflow.py.
    internal static readonly string[] BuddyGuardInputs = [
        ".github/workflows/buddy.yml", ".github/workflows/buddy.yaml",
        ".github/workflows/release-buddy.yml", ".github/workflows/release-buddy.yaml",
        ".github/workflows/legacy-buddy.yml", ".github/workflows/legacy-buddy.yaml",
        ".github/workflows/workflow-delivery-v3-npm-release.yml"];
    // Executed by the Renovate setup contract in tests/eng/test_general_ci_workflow.py.
    internal const string RenovatePreviewWorkflow = ".github/workflows/renovate-preview.yml";
    internal const string RenovateCommandCheck = "eng/renovate/check-post-upgrade-commands.mjs";
    private static readonly string[] AzureRoots = [
        "src/private/app/azureauth-credprovider", "tests/private/app/azureauth-credprovider"];
    internal static PythonInputBinding[] Map(GitRevision revision,
        PythonProjectDependencies[] projects, PythonPytestTargetSet targets,
        ProjectFacts[] packages, VerificationInputs? verification = null) =>
        Map(revision, projects, targets, packages, verification,
            revision.Entries.Select(entry => entry.Path));

    internal static SelectionReason[] Pair(PythonFactsEndpoint basis,
        PythonFactsEndpoint candidate, string[] changedPaths)
    {
        if (changedPaths.Distinct(StringComparer.Ordinal).Count() != changedPaths.Length)
            throw new InvalidDataException("Duplicate paired Python repository input.");
        foreach (string path in changedPaths) ImpactPlanner.ValidatePath(path);
        PythonFactsEndpoint[] endpoints = [basis, candidate];
        PythonInputBinding[] bindings = endpoints.SelectMany(endpoint => Map(endpoint.Revision,
            endpoint.Projects, PythonPytestTargets.Bind(endpoint.Configuration,
                endpoint.Revision, endpoint.Projects), endpoint.Packages, endpoint.Verification,
            changedPaths))
            .ToArray();
        var reasons = new HashSet<SelectionReason>();
        foreach (string path in changedPaths)
        {
            GitRevision[] sources = endpoints.Select(endpoint => endpoint.Revision)
                .Where(revision => revision.Entries.Any(entry => entry.Path == path)).ToArray();
            if (sources.Length == 0)
                throw new InvalidDataException("Paired Python input is absent at both endpoints.");
            foreach (GitRevision source in sources)
            {
                GitEntry entry = source.Entries.Single(entry => entry.Path == path);
                if (entry.ObjectType != "blob" || entry.Mode is not ("100644" or "100755"))
                    throw new InvalidDataException("Paired Python inputs require regular files.");
                foreach (string owner in bindings.Where(binding => binding.Path == path)
                    .SelectMany(binding => binding.Owners))
                    reasons.Add(new(path, source.Commit, owner));
            }
        }
        return reasons.OrderBy(reason => reason.Path, StringComparer.Ordinal)
            .ThenBy(reason => reason.Revision, StringComparer.Ordinal)
            .ThenBy(reason => reason.Project, StringComparer.Ordinal).ToArray();
    }

    private static PythonInputBinding[] Map(GitRevision revision,
        PythonProjectDependencies[] projects, PythonPytestTargetSet targets,
        ProjectFacts[] packages, VerificationInputs? verification, IEnumerable<string> paths)
    {
        if (targets.Revision != revision.Commit)
            throw new InvalidDataException("Foreign Python repository target revision.");
        // Reuse the accepted native-target binding rather than another coordinate validator.
        PythonPytestTargetSet bound = PythonPytestTargets.Bind(new(targets.ConfigurationFile,
            targets.Targets.Select(target => target.Target).ToArray(), []), revision, projects);
        foreach (PythonPytestTarget target in targets.Targets)
        {
            PythonPytestTarget actual = bound.Targets.Single(item => item.Target == target.Target);
            if (target.Member != actual.Member ||
                !target.Inputs.SequenceEqual(actual.Inputs, StringComparer.Ordinal))
                throw new InvalidDataException("Unresolved supplied Python repository target.");
        }
        var owners = targets.Targets.Select(target => "pytest:" + target.Target)
            .ToHashSet(StringComparer.Ordinal);
        foreach (ProjectFacts package in packages)
        {
            ImpactPlanner.RequireText(package.Id, "Python package owner");
            ImpactPlanner.ValidateQualityOwner(package);
            if (!owners.Add(package.Id) || !projects.Any(project =>
                    project.Directory == package.Directory) ||
                (package.Directory == "." && package.OwnedPaths is null))
                throw new InvalidDataException("Duplicate or foreign Python package owner.");
        }
        var entries = revision.Entries.ToDictionary(entry => entry.Path,
            StringComparer.Ordinal);
        var inputs = new Dictionary<string, HashSet<string>>(StringComparer.Ordinal);
        // A source-only member observed by an alignment check uses the same frozen
        // workspace and group caller as an ordinary Python target.
        if (verification is not null)
            owners.UnionWith(verification.Units.SelectMany(unit => unit.NativeProjects));
        foreach (string path in Shared.Concat(Preparation))
            foreach (string owner in owners) Add(path, owner);
        foreach (string path in Pytest)
            foreach (PythonPytestTarget target in targets.Targets)
                Add(path, "pytest:" + target.Target);
        // Retired lab scripts can still appear on the comparison basis but have no pytest owner.
        foreach (string path in paths.Where(path => ControlInputs.InertDocument(path) ||
            Under(path, "src/lab/qidian-novel-downloader"))) Add(path, null);
        foreach (PythonPytestTarget target in targets.Targets)
        {
            string owner = "pytest:" + target.Target;
            foreach (string path in DotNetInheritedInputs.Root)
                if (target.Target.StartsWith("src/public/lib/nbgv-python/",
                        StringComparison.Ordinal) ||
                    target.Target.StartsWith(AzureRoots[0] + "/", StringComparison.Ordinal))
                    Add(path, owner);
            foreach (string path in paths)
                if (Special(target.Target, path)) Add(path, owner);
        }
        return inputs.OrderBy(item => item.Key, StringComparer.Ordinal)
            .Select(item => new PythonInputBinding(item.Key, [],
                item.Value.Order(StringComparer.Ordinal).ToArray())).ToArray();

        void Add(string path, string? owner)
        {
            ImpactPlanner.ValidatePath(path);
            if (entries.TryGetValue(path, out GitEntry? entry) &&
                (entry.ObjectType != "blob" || entry.Mode is not ("100644" or "100755")))
                throw new InvalidDataException("Python repository inputs require regular files.");
            if (!inputs.TryGetValue(path, out HashSet<string>? consumers))
                inputs.Add(path, consumers = new(StringComparer.Ordinal));
            if (owner is not null) consumers.Add(owner);
        }
    }

    private static bool Special(string target, string path) =>
        (path == "tests/eng/ci_workflow_shell.py" && target is
            "tests/eng/test_browser_store_release_caller.py" or
            "tests/eng/test_check_python_types.py" or
            "tests/eng/test_general_ci_workflow.py" or
            "tests/eng/test_node_release_schedule.py" or
            "tests/eng/test_official_anchor_gate.py" or
            "tests/eng/test_python_release_caller.py" or
            "tests/eng/test_python_runtime.py" or
            "tests/eng/test_release_batch_dispatch.py" or
            "tests/eng/test_supply_chain_policy.py" or
            "tests/eng/test_workflow_delivery_v3_hk.py") ||
        (target == "tests/eng/test_python_runtime.py" && (path is "renovate.json" or
            "global.json" || IsWorkflow(path))) ||
        (target == "tests/private/app/workflow-delivery/Native/Python" &&
            (Under(path, "src/private/app/workflow-delivery/Native/Python") ||
             Under(path, "src/public/lib/nbgv-python") ||
             Under(path,
                 "tests/private/app/workflow-delivery/fixtures/products/" +
                 "hcoona-release-smoke-python"))) ||
        (target.StartsWith(AzureRoots[0] + "/", StringComparison.Ordinal) && Azure(path)) ||
        (target == "tests/eng/test_general_ci_workflow.py" &&
            (path is ".github/workflows/workflow-delivery-v3-nuget-reproducibility.yml" or
                ".github/workflows/renovate.yml" or RenovatePreviewWorkflow or
                ".github/actions/setup-renovate/action.yml" or "eng/renovate/.npmrc" or
                RenovateCommandCheck ||
             BuddyGuardInputs.Contains(path, StringComparer.Ordinal))) ||
        (target == "tests/eng/test_check_python_types.py" &&
            path == "eng/scripts/check_python_types.py") ||
        (target == "tests/eng/test_cf_ddns_apt_packaging.py" &&
            (Under(path, "src/public/app/cf-ddns-updater/packaging/deb") ||
                Under(path, "src/public/app/cf-ddns-updater/docs/systemd"))) ||
        (target == "tests/eng/test_z3_proofs.py" && path is
            "eng/scripts/z3_proofs.py" or "eng/scripts/locked_tool_versions.py") ||
        (target == "tests/eng/test_typos_config.py" && path == ".typos.toml") ||
        (target == "tests/eng/test_node_release_schedule.py" &&
            path is "renovate.json" or ".github/renovate/global.cjs" or
                "eng/node-release-schedule.json") ||
        (target == "tests/eng/test_python_release_caller.py" &&
            path is ".github/workflows/workflow-delivery-v3-python-release.yml" or
                "global.json") ||
        (target == "tests/eng/test_browser_store_release_caller.py" &&
            path is ".github/workflows/workflow-delivery-v3-browser-store-release.yml" or
                "global.json") ||
        (target == "tests/eng/test_official_anchor_gate.py" &&
            (path == ".github/workflows/workflow-delivery-v3-anchor-gate.yml" ||
             IsReleaseCallerWorkflow(path))) ||
        (target == "tests/eng/test_release_batch_dispatch.py" &&
            (path == "eng/scripts/release_batch_dispatch.py" || IsReleaseCallerWorkflow(path) ||
             IsReleaseUnitDeclaration(path))) ||
        (target == "tests/eng/test_svgedit_renovate.py" &&
            path is "renovate.json" or ".github/renovate/global.cjs" or
                "src/public/app/ImageOcclusionEditor/ImageOcclusionEditorWinUI3/" +
                "Update-LocalSvgEditor.ps1") ||
        (target == "tests/eng/test_tla_tools.py" &&
            path is "eng/scripts/tla.py" or "eng/linter/TlaSanyCheck.java" or
                "renovate.json") ||
        // A comparison retiring the runner still binds it to the basis pytest target.
        (target == "tests/eng/test_check_workflow_delivery_models.py" &&
            path == "eng/scripts/check_workflow_delivery_models.py") ||
        (target == "tests/eng/test_alloy_tools.py" && path == "eng/scripts/alloy.py") ||
        (target == "tests/eng/test_release_triage.py" &&
            (path is "eng/scripts/release_triage.py" or ".github/workflows/release-triage.yml" or
                "version.json" || IsPublicInventoryInput(path))) ||
        (target == "tests/eng/test_lfs_pointers.py" &&
            path == "eng/scripts/check_lfs_pointers.py") ||
        (target == "tests/eng/test_supply_chain_policy.py" && IsSupplyChainPolicyInput(path)) ||
        // Retired HK wrapper scripts; a comparison deleting them still needs an owner.
        (target == "tests/eng/test_workflow_delivery_v3_hk.py" &&
            path is "eng/scripts/hk_exec.py" or "eng/scripts/hk_actionlint.py" or
                "eng/scripts/hk_pkl_eval.py" or "eng/scripts/hk_file_operands.py") ||
        (target.StartsWith("tests/eng/", StringComparison.Ordinal) &&
            path is "eng/scripts/sync_python_version.py" or
                "eng/scripts/workflow_delivery_v3_hk.py" or
                "eng/scripts/hk_scope_drift.py" or
                "eng/scripts/check_supply_chain_policy.py" or
                "eng/scripts/update_node_release_schedule.py" or
                // Retired guard script; a comparison deleting it still needs an owner.
                "eng/scripts/update_node_mise_lock.py");

    // The committed tool-version guard reads every workflow definition.
    internal static bool IsWorkflow(string path) =>
        path.StartsWith(".github/workflows/", StringComparison.Ordinal) &&
        path.IndexOf('/', ".github/workflows/".Length) < 0 &&
        (path.EndsWith(".yml", StringComparison.Ordinal) ||
         path.EndsWith(".yaml", StringComparison.Ordinal));

    private static bool IsReleaseCallerWorkflow(string path) =>
        IsWorkflow(path) &&
        path.StartsWith(".github/workflows/workflow-delivery-v3-", StringComparison.Ordinal) &&
        path.EndsWith("-release.yml", StringComparison.Ordinal);

    private static bool IsReleaseUnitDeclaration(string path) =>
        (Under(path, "src/public") ||
         Under(path, "tests/private/app/workflow-delivery/fixtures/products")) &&
        path.EndsWith("/workflow-delivery.release-unit.yml", StringComparison.Ordinal);

    private static bool IsPublicInventoryInput(string path) =>
        Under(path, "src/public") &&
        (path.EndsWith("/workflow-delivery.release-unit.yml", StringComparison.Ordinal) ||
         path.EndsWith("/version.json", StringComparison.Ordinal) ||
         path.EndsWith("/package.json", StringComparison.Ordinal) ||
         path.EndsWith("/pyproject.toml", StringComparison.Ordinal) ||
         path.EndsWith(".csproj", StringComparison.Ordinal) ||
         path.EndsWith(".gemspec", StringComparison.Ordinal));

    internal static bool IsSupplyChainPolicyInput(string path) =>
        path is ".config/dotnet-tools.json" or "Directory.Build.props" or "pnpm-lock.yaml" or
            "eng/scripts/check_supply_chain_policy.py" or "mise.toml" or "renovate.json" or
            "eng/renovate/.npmrc" or "pyproject.toml" or "uv.lock" or
            "src/public/lib/Directory.Packages.props" ||
        (!Under(path, "tests") &&
            (path == "pnpm-workspace.yaml" ||
             path.EndsWith("/pnpm-workspace.yaml", StringComparison.Ordinal))) ||
        (!Under(path, "tests/private/app/workflow-delivery/Native/Ruby/contexts") &&
            (path == "Gemfile" || path.EndsWith("/Gemfile", StringComparison.Ordinal) ||
             path == "Gemfile.lock" || path.EndsWith("/Gemfile.lock", StringComparison.Ordinal) ||
             path == ".bundle/config" ||
             path.EndsWith("/.bundle/config", StringComparison.Ordinal))) ||
        (Under(path, "src/public/lib") &&
            (path.EndsWith("/package.json", StringComparison.Ordinal) ||
             path.EndsWith("/pyproject.toml", StringComparison.Ordinal) ||
             path.EndsWith(".csproj", StringComparison.Ordinal) ||
             path.EndsWith(".gemspec", StringComparison.Ordinal)));

    private static bool Azure(string path) =>
        DotNetInheritedInputs.Consumes(path, AzureRoots) ||
        Under(path, "eng/scripts/azureauth-credprovider") ||
        Under(path, "src/public/lib/nbgv-python");

    private static bool Under(string path, string root) =>
        !(root == "src/private/app/workflow-delivery" && ControlInputs.InertDocument(path)) &&
        (path == root || path.StartsWith(root + "/", StringComparison.Ordinal));
}
