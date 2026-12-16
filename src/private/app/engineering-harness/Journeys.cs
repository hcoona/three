namespace EngineeringHarness;

internal sealed record Input(string Role, string Path)
{
    internal string File => Path.Split('#', 2)[0];
}

internal sealed record Journey(
    string Id, string Question, string Limit, Input[] Inputs, string[][] Checks)
{
    internal bool HasInput(string selector) =>
        Inputs.Any(input => input.File == selector || input.Path == selector);
}

internal static class Journeys
{
    private const string Lite = "src/private/app/lite-agensh/";
    private const string Trace = Lite + "verification/workspace/";
    private const string Ring = "src/public/lib/CircularList/";
    private const string RingModel = Ring + "docs/models/CircularList";
    private const string RingTests = "tests/public/lib/CircularList.UnitTest/";
    private const string Nbgv = "src/public/lib/nbgv-python/";
    private const string Models = Nbgv + "docs/design/models/";
    private const string Oracle = Nbgv + "tests/projection_oracle.py";
    private const string Notifier = "src/public/app/coding-agent-notifier/";
    private const string Installation = Notifier + "docs/models/";
    private const string NotifierTests = "tests/public/app/coding-agent-notifier/";
    private const string NotifierProject =
        NotifierTests + "Hcoona.CodingAgentNotifier.Tests.csproj";
    private const string Options =
        "src/public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/";
    private const string History = Options + "docs/models/NotificationHistory";
    private const string Serial = Options + "docs/models/SerialOracle";
    private const string Subscriber = "src/private/app/engineering-harness/verification/options/";
    private const string SubscriberProject = Subscriber + "OptionsSubscriber.csproj";
    private const string SerialRows = TraceDirectory + "/SerialOracle.txt";

    internal const string TraceDirectory = "{traces}";
    internal const string Preset = "src/private/app/workflow-delivery/Repository/" +
        "verification-presets/dotnet/lite-agensh-verification-v1.json";

    internal static readonly string[] Shared =
    [
        "AGENTS.md",
        ".github/skills/engineering-guidance/SKILL.md",
        "docs/README.md",
        "docs/governance/governance-system.md",
        "docs/governance/record-system.md",
        "docs/delivery-wave.md",
        "docs/engineering/engineering-principles.md",
    ];

    private static readonly Journey[] All =
    [
        new("recovery",
            "Does recovery settle from target ancestry without replaying the Git update?",
            "Linux fast-forward only; a missing recovery guard means incomplete evidence.",
            [
                new("contract", Lite + "docs/requirements.md" +
                    "#la-req-011-two-phase-cross-store-cas-and-emergent-peer-integration"),
                new("contract", Lite + "docs/implementation-contracts.md"),
                new("model", Lite + "specs/WorkspaceCas.tla"),
                new("model", Lite + "specs/AtomicOrganization.tla"),
                new("model", Lite + "specs/WorkspaceTrace.tla"),
                new("model", Trace + "WorkspaceTrace.cfg"),
                new("implementation", Lite + "Workspace/WorkspaceIntegrator.cs"),
                new("implementation", Lite + "Workspace/GitWorkspace.cs"),
                new("implementation", Lite + "Storage/RunStore.cs"),
                new("evidence", Lite + "docs/verification.md#workspace-trace-replay"),
                new("evidence", Trace + "Program.cs"),
                new("evidence", Trace + "capture.py"),
                new("evidence", Trace + "git_proxy.py"),
                new("evidence", Trace + "replay.py"),
                new("evidence", Trace + "check_suite.py"),
                new("control", Trace + "verify.sh"),
                new("control", Preset),
            ],
            [
                ["bash", Trace + "verify.sh", TraceDirectory],
            ]),
        new("overflow",
            "Does OnOverflow see the committed FIFO and receive the evicted item?",
            "Bounded single-threaded model and reentrant callback, not an arithmetic proof.",
            [
                new("contract", Ring + "README.md#main-api"),
                new("model", RingModel + ".tla"),
                new("model", RingModel + ".cfg"),
                new("implementation", Ring + "CircularList.cs"),
                new("evidence", Ring + "docs/validation.md"),
                new("evidence", RingTests + "TestCircularList.cs"),
                new("control", RingTests + "CircularList.UnitTest.csproj"),
            ],
            [
                ["python", "eng/scripts/tla.py", "tlc", "--timeout-seconds", "90",
                    "-workers", "1", "-config", RingModel + ".cfg", RingModel + ".tla"],
                ["dotnet", "test", "--project", RingTests + "CircularList.UnitTest.csproj",
                    "-c", "Release", "-p:RestoreLockedMode=true", "--filter",
                    "Name=Add_WhenOnOverflowMutatesOrThrows_CommitsTriggerStateBeforeCallback",
                    "--minimum-expected-tests", "1"],
            ]),
        new("projection",
            "Does SemVer2 projection preserve phase and reject ambiguous input such as 1.2.3-1?",
            "Finite default-profile string observations; no producer or publication claim.",
            [
                new("contract", Nbgv + "docs/design/version-3.md#a-version-projection-contract"),
                new("model", Models + "NbgvPep440Rules.tla"),
                new("model", Models + "VersionProjectionV3.tla"),
                new("model", Models + "VersionProjectionV3.cfg"),
                new("implementation", Nbgv + "src/nbgv_python/projection.py"),
                new("implementation", Nbgv + "src/nbgv_python/versioning.py"),
                new("evidence", Oracle),
                new("evidence", Nbgv + "tests/test_versioning.py"),
                new("evidence", Nbgv + "tests/test_projection.py"),
            ],
            [
                ["uv", "run", "--locked", "--package", "nbgv-python", "python", "-m", "pytest",
                    "-q", Oracle + "::test_default_projection_agrees_with_tlc",
                    Nbgv + "tests/test_versioning.py", Nbgv + "tests/test_projection.py"],
            ]),
        new("notifier",
            "Can a 1.0.0 upgrade retire Local without stranding hooks or losing queued events?",
            "Dedicated hook, two settings targets, one failure and retry, then full uninstall. " +
            "No editor activation or delivery claim. Mixed files and secrets use scenario tests.",
            [
                new("contract", Notifier + "README.md#migrating-from-local"),
                new("contract", Notifier +
                    "docs/h-010-human-confirmation-2026-12-15-local-retirement.md"),
                new("contract", Notifier + "docs/functional-requirements.md" +
                    "#fr-002-user-level-artifact-and-delivery-configuration-installation"),
                new("contract", Notifier + "docs/functional-requirements.md" +
                    "#fr-032-shared-copilot-extension"),
                new("model", Installation + "Installation.tla"),
                new("model", Installation + "Installation.cfg"),
                new("model", Installation + "InstallationReplay.tla"),
                new("model", Installation + "EarlyDeleteCounterexample.cfg"),
                new("model", Installation + "EarlyReplaceCounterexample.cfg"),
                new("model", Installation + "LostEditCounterexample.cfg"),
                new("model", Installation + "PurgedQueueCounterexample.cfg"),
                new("model", Installation + "PartialUninstallWitness.cfg"),
                new("model", Installation + "RetryUninstallWitness.cfg"),
                new("implementation", Notifier + "Commands/CliFactory.cs"),
                new("implementation", Notifier + "Commands/UserCommandService.cs"),
                new("implementation", Notifier + "AppPaths.cs"),
                new("implementation", Notifier + "Models/AppModels.cs"),
                new("implementation", Notifier + "AtomicTextFileWriter.cs"),
                new("implementation", Notifier + "VsCodeSettingsManager.cs"),
                new("implementation", Notifier + "UserHookConfigurationManager.cs"),
                new("implementation", Notifier + "CopilotCliExtensionManager.cs"),
                new("implementation", Notifier + "TelegramCredentialProvider.cs"),
                new("evidence", Notifier + "docs/harness-observations.md#local-retirement-plan"),
                new("evidence", Installation + "README.md#installation-and-local-retirement"),
                new("evidence", NotifierTests + "LegacyHookFiles.cs"),
                new("evidence", NotifierTests + "UserCommandServiceTests.cs"),
                new("evidence", NotifierTests + "UserHookConfigurationManagerTests.cs"),
                new("evidence", NotifierTests + "VsCodeSettingsManagerTests.cs"),
                new("control", NotifierProject),
            ],
            [
                ["python", "eng/scripts/tla.py", "tlc", "--timeout-seconds", "90",
                    "-workers", "1", "-fp", "0", "-config", Installation + "Installation.cfg",
                    Installation + "Installation.tla"],
                ["dotnet", "build", NotifierProject, "-c", "Release", "-t:VSTest",
                    "-p:RestoreLockedMode=true", NotifierTrace.Filter,
                    "-p:ThreeTestResultsDirectory=" + TraceDirectory],
                ["python", "eng/scripts/tla.py", "tlc", "--timeout-seconds", "90",
                    "-workers", "1", "-fp", "0", "-config", NotifierTrace.Config,
                    Installation + "InstallationReplay.tla"],
            ]),
        new("options",
            "Which changes reach a default or named subscriber, and in what order?",
            "Candidate histories only: one active subscription, up to three admissions. " +
            "No implementation comparison, file-write order or contract approval. " +
            "See options-serial for callback arguments.",
            [
                new("contract", Options + "README.md#3-subscribe-with-onchangededup"),
                new("model", History + ".tla"),
                new("model", History + ".cfg"),
                new("implementation", Options + "OptionsDedupChangeExtensions.cs"),
                new("control", "src/private/app/engineering-harness/OptionsWitness.cs"),
            ],
            [
                ["python", "eng/scripts/tla.py", "tlc", "--timeout-seconds", "90",
                    "-workers", "1", "-fp", "0", "-userFile", OptionsWitness.Report,
                    "-config", History + ".cfg", History + ".tla"],
            ]),
        new("options-serial",
            "Does each subscriber see the serial snapshot candidate's callbacks and arguments?",
            "Rebuilt caller with one or two subscribers to the same name, trusted example " +
            "values and the legacy formatter opt-in. No concurrency, binary compatibility " +
            "or contract approval.",
            [
                new("contract", Options + "README.md#3-subscribe-with-onchangededup"),
                new("model", History + ".tla"),
                new("model", Serial + ".tla"),
                new("model", Serial + ".cfg"),
                new("implementation", Options + "OptionsDedupChangeExtensions.cs"),
                new("evidence", Options + "docs/models/README.md"),
                new("evidence", Subscriber + "Program.cs"),
                new("control", SubscriberProject),
                new("control", Subscriber + "packages.lock.json"),
            ],
            [
                ["python", "eng/scripts/tla.py", "tlc", "--timeout-seconds", "90",
                    "-workers", "1", "-fp", "0", "-userFile", SerialRows,
                    "-config", Serial + ".cfg", Serial + ".tla"],
                ["dotnet", "run", "--project", SubscriberProject, "-c", "Release",
                    "--artifacts-path", TraceDirectory + "/build", "-p:RestoreLockedMode=true",
                    "-p:EnableUnsafeBinaryFormatterSerialization=true", "--", SerialRows],
            ]),
    ];

    internal static Journey? Resolve(string selector)
    {
        var key = selector == "LA-REQ-011" ? "recovery" : selector;
        return All.FirstOrDefault(journey => journey.Id == key || journey.HasInput(key));
    }

    internal static string[]? AdditionalJourneys(string selector, string? primary)
    {
        if (primary == null)
            return null;

        var ids = All.Where(journey => journey.Id != primary && journey.HasInput(selector))
            .Select(journey => journey.Id).ToArray();
        return ids.Length == 0 ? null : ids;
    }

    internal static (string? Journey, string Role) Classify(string path)
    {
        foreach (var journey in All)
        {
            var input = journey.Inputs.FirstOrDefault(input => input.File == path);
            if (input != null)
            {
                return (journey.Id, input.Role);
            }
        }

        var control = Shared.Contains(path) || path is "CONTRIBUTING.md" or "hk.pkl" or
            ".github/pull_request_template.md" or ".github/workflows/ci.yml" or
            "eng/scripts/tla.py" or "mise.toml" or "mise.lock" ||
            path.StartsWith("src/private/app/engineering-harness/", StringComparison.Ordinal) ||
            path.StartsWith("tests/private/app/engineering-harness/", StringComparison.Ordinal);
        return (null, control ? "control" : "unmapped");
    }
}
