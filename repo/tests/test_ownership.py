"""Run TLC on each finite model and on each intentionally faulty variant."""

from pathlib import Path
from subprocess import CompletedProcess

import pytest

from repo.tests.tlc import expect_invariant, expect_states, run_tlc

ROOT = Path(__file__).resolve().parents[2]
ASSETS = {".": ROOT / "repo", "eng": ROOT / "scopes/eng"}
PROTOCOLS = {(".", "CheckCIProtocol"), ("eng", "CheckProtocol")}
PARALLEL_SEARCHES = PROTOCOLS | {("eng", "CheckDiscovery"), ("eng", "CheckExecution")}


def tlc_cases() -> list[tuple[str, str, str, int | str]]:
    return [
        (".", "CheckGroupOwnership", "CheckGroupOwnership", 8192),
        (".", "CheckGroupOwnership", "AllowTwoGroups", "DirectMembership"),
        (".", "CheckGroupOwnership", "MatchParticipants", "SharedRequirement"),
        (".", "CheckGroupOwnership", "OwnershipAsCoverage", "OwnershipAndCoverage"),
        (".", "CheckGroupOwnership", "FallBackToParent", "NestedScopes"),
        (".", "CheckCatalogReview", "CheckCatalogReview", 648),
        (".", "CheckCatalogReview", "CompareByPath", "RevisionComparison"),
        (".", "CheckCatalogReview", "AssumeEmpty", "RevisionComparison"),
        (".", "CheckCatalogReview", "DefaultPrivate", "PerUseAudience"),
        (".", "CheckOriginalInputs", "CheckOriginalInputs", 8108),
        (".", "CheckOriginalInputs", "AllowWrites", "AgentBoundary"),
        (".", "CheckOriginalInputs", "CheckFinalOnly", "AgentBoundary"),
        (".", "CheckOriginalInputs", "StageAll", "AgentBoundary"),
        (".", "CheckOriginalInputs", "TrustLength", "ExactChanges"),
        (".", "CheckOriginalInputs", "SelfReview", "ReviewOutcome"),
        (".", "CheckOriginalInputs", "SkipEdits", "ReviewOutcome"),
        (".", "CheckOriginalInputs", "IgnoreConcerns", "ReviewOutcome"),
        (".", "CheckOriginalInputs", "OnlyCandidate", "ReviewOutcome"),
        (".", "CheckOriginalInputs", "OnlyBase", "ReviewOutcome"),
        (".", "CheckOriginalInputs", "TrustClaim", "ReviewOutcome"),
        (".", "CheckInputMoves", "CheckInputMoves", 2304),
        (".", "CheckInputMoves", "SkipSourceDecision", "ReviewedMove"),
        (".", "CheckInputMoves", "AssumeReviewedTarget", "ReviewedMove"),
        (".", "CheckInputMoves", "PermitFanIn", "ReviewedMove"),
        (".", "CheckInputMoves", "PermitFanOut", "ReviewedMove"),
        (".", "CheckInputMoves", "IgnoreBytes", "ExactMove"),
        (".", "CheckInputMoves", "IgnoreMapping", "ReviewedMove"),
        (".", "CheckInputProtocol", "CheckInputProtocol", 620),
        (".", "CheckInputProtocol", "SkipOrdinary", "ScopedReview"),
        (".", "CheckInputProtocol", "IgnoreIndex", "ExactUse"),
        (".", "CheckInputProtocol", "IgnoreRound", "ExactUse"),
        (".", "CheckInputProtocol", "TrustPrepared", "ExactUse"),
        (".", "CheckInputProtocol", "TrustCandidate", "ScopedReview"),
        (".", "CheckInputProtocol", "IgnoreOmission", "ScopedReview"),
        (".", "CheckInputProtocol", "SkipCriteria", "ScopedReview"),
        (".", "CheckInputProtocol", "AllowStash", "SafePreparation"),
        (".", "CheckInputProtocol", "ReuseAnswer", "ExactUse"),
        (".", "CheckInputProtocol", "SkipRecheck", "Refines"),
        (".", "CheckInputProtocol", "StallInput", "Completion"),
        (".", "CheckCIEvidence", "CheckCIEvidence", 1083),
        (".", "CheckCIEvidence", "OmitMessages", "FullScope"),
        (".", "CheckCIEvidence", "UseHead", "CurrentEvidence"),
        (".", "CheckCIEvidence", "IgnoreCheck", "CurrentEvidence"),
        (".", "CheckCIEvidence", "IgnoreInputs", "CurrentEvidence"),
        (".", "CheckCIEvidence", "ReuseAttempt", "CurrentEvidence"),
        (".", "CheckCIEvidence", "UseUnknown", "CurrentEvidence"),
        (".", "CheckCIEvidence", "TrustSummary", "CurrentEvidence"),
        (".", "CheckCIEvidence", "TrustSubset", "CurrentEvidence"),
        (".", "CheckCIEvidence", "AcceptPartial", "Verdict"),
        (".", "CheckCIEvidence", "SkipIsPass", "Verdict"),
        (".", "CheckCIEvidence", "HideConflict", "Verdict"),
        (".", "CheckCIProtocol", "CheckCIProtocol", 5664),
        (".", "CheckCIProtocol", "CIAcceptAnyExit", "ExactResult"),
        (".", "CheckCIProtocol", "CIIgnoreUnexpected", "ExactResult"),
        (".", "CheckCIProtocol", "CICountResults", "ExactResult"),
        (".", "CheckCIProtocol", "CIAllowEmpty", "ExactResult"),
        (".", "CheckCIProtocol", "CIIgnoreExit", "ExactResult"),
        (".", "CheckCIProtocol", "CISameNumber", "ExactResult"),
        (".", "CheckCIProtocol", "CIIgnorePending", "WaitForReports"),
        (".", "CheckCIProtocol", "CIUseStale", "Refines"),
        (".", "CheckCIProtocol", "CIStall", "Completion"),
        ("eng", "CheckEvidence", "CheckEvidence", 288),
        ("eng", "CheckEvidence", "TrustSameContent", "ExactOrigin"),
        ("eng", "CheckEvidence", "IgnoreDrift", "ExactOrigin"),
        ("eng", "CheckEvidence", "TrustEmptyDigests", "ExactOrigin"),
        ("eng", "CheckEvidence", "TrustFixturePath", "FindingsMatchEvidence"),
        ("eng", "CheckEvidence", "TrustConfiguration", "FindingsMatchEvidence"),
        ("eng", "CheckEvidence", "TrustCopiedName", "FindingsMatchEvidence"),
        ("eng", "CheckEvidence", "GuessFromCatalog", "FindingsMatchEvidence"),
        ("eng", "CheckEvidence", "ReturnUnresolved", "LookupNeedsEvidence"),
        ("eng", "CheckEvidence", "SuppressMissing", "SeparateAbsence"),
        ("eng", "CheckDiscovery", "CheckDiscovery", 16384),
        ("eng", "CheckDiscovery", "IgnoreOwnerType", "ExactFindings"),
        ("eng", "CheckDiscovery", "TrustParent", "AllDeclarationsAccountedFor"),
        (
            "eng",
            "CheckDiscovery",
            "TreatTestsAsFixtures",
            "AllDeclarationsAccountedFor",
        ),
        (
            "eng",
            "CheckDiscovery",
            "RequireRegistrationForAll",
            "AllDeclarationsAccountedFor",
        ),
        ("eng", "CheckDiscovery", "AssumeMissing", "ExactFindings"),
        ("eng", "CheckDiscovery", "TrustParticipant", "ExactRegistration"),
        ("eng", "CheckDiscovery", "RequireCleanInventory", "LocalRegistration"),
        ("eng", "CheckDiscovery", "AllProjectsAsPrimary", "OnlyPrimaryProjects"),
        ("eng", "CheckJobTool", "CheckJobTool", 78),
        ("eng", "CheckJobTool", "TraceConsumers", 378),
        ("eng", "CheckJobTool", "PlanConsumers", 1878),
        ("eng", "CheckJobTool", "ExecutionConsumers", 46878),
        ("eng", "CheckJobTool", "NodeConsumers", 234378),
        ("eng", "CheckJobTool", "DotnetConsumers", 1171878),
        ("eng", "CheckJobTool", "RebuildForWorker", "OneBuild"),
        ("eng", "CheckJobTool", "TrustJobPath", "ExactHandoff"),
        ("eng", "CheckJobTool", "ForgetBuildExit", "ExactExit"),
        ("eng", "CheckExecution", "CheckExecution", 98304),
        ("eng", "CheckExecution", "RequireRevision", "ExactBuild"),
        ("eng", "CheckExecution", "RequireWorktree", "ExactBuild"),
        ("eng", "CheckExecution", "RequireLocal", "ExactBuild"),
        ("eng", "CheckExecution", "ReuseDirty", "ExactBuild"),
        ("eng", "CheckExecution", "IgnoreDependency", "ExactBuild"),
        ("eng", "CheckExecution", "TrustUnknown", "ExactBuild"),
        ("eng", "CheckExecution", "IgnoreWorktree", "OneCheckout"),
        ("eng", "CheckExecution", "IgnoreRevision", "OneCheckout"),
        ("eng", "CheckExecution", "FallBackToInstalled", "ExactBuild"),
        ("eng", "CheckExecution", "AssumeOutput", "ExactBuild"),
        ("eng", "CheckExecution", "MixCheckouts", "OneCheckout"),
        ("eng", "CheckExecution", "TrustPath", "OneCheckout"),
        ("eng", "CheckInventory", "CheckInventory", 60),
        ("eng", "CheckInventory", "SkipAdditions", "CurrentFile"),
        ("eng", "CheckInventory", "SkipIgnoredClaims", "CurrentFile"),
        ("eng", "CheckInventory", "TrustListing", "CurrentFile"),
        ("eng", "CheckInventory", "TrustExitCode", "ScanCoverage"),
        ("eng", "CheckInventory", "SkipUnseen", "ScanCoverage"),
        ("eng", "CheckInputs", "CheckInputs", 288),
        ("eng", "CheckInputs", "IgnoreEvaluatorFailure", "EmptyInventory"),
        ("eng", "CheckInputs", "IgnoreDocumentBoundary", "EmptyInventory"),
        ("eng", "CheckInputs", "TrustMalformedExport", "EmptyInventory"),
        ("eng", "CheckInputs", "AssumeNoIdentity", "LookupEvidence"),
        ("eng", "CheckInputs", "RequireEveryProject", "LookupEvidence"),
        ("eng", "CheckInputs", "TrustPartialScan", "VerificationEvidence"),
        ("eng", "CheckLocal", "CheckLocal", 176),
        ("eng", "CheckLocal", "AlwaysComponent", "ExactReply"),
        ("eng", "CheckLocal", "OnlyManifests", "ExactReply"),
        ("eng", "CheckLocal", "IgnoreReadError", "ExactReply"),
        ("eng", "CheckLocal", "SkipMissingSuite", "ExactReply"),
        ("eng", "CheckOwnership", "CheckOwnership", 6400),
        ("eng", "CheckOwnership", "IgnoreDiscovery", "VerificationMatchesRules"),
        ("eng", "CheckOwnership", "TrustPartialCatalog", "NoFalseOwner"),
        (
            "eng",
            "CheckOwnership",
            "AcceptUnreadableCatalog",
            "VerificationMatchesRules",
        ),
        ("eng", "CheckOwnership", "MatchPathAsId", "NoFalseOwner"),
        ("eng", "CheckOwnership", "PerRootConflicts", "VerificationMatchesRules"),
        ("eng", "CheckOwnership", "IgnoreMissingPrimary", "VerificationMatchesRules"),
        ("eng", "CheckOwnership", "RequireTests", "VerificationMatchesRules"),
        ("eng", "CheckOwnership", "HideTestRoots", "PairedLookups"),
        ("eng", "CheckOwnership", "RejectOnMissingPrimary", "PairedLookups"),
        ("eng", "CheckOwnership", "RequireCleanScan", "LocalAnswer"),
        ("eng", "CheckProtocol", "CheckProtocol", 9120),
        ("eng", "CheckProtocol", "TrustDocument", "NoEarlyResult"),
        ("eng", "CheckProtocol", "ScanDuringLookup", "ScopedWork"),
        ("eng", "CheckProtocol", "IgnorePlacement", "ExactReply"),
        ("eng", "CheckProtocol", "AcceptEnclosingOwner", "ExactReply"),
        ("eng", "CheckProtocol", "PromoteHelper", "ExactReply"),
        ("eng", "CheckProtocol", "RepeatOutput", "Refines"),
        ("eng", "CheckProtocol", "Stall", "Completion"),
        ("eng", "CheckResults", "CheckResults", 8000),
        ("eng", "CheckResults", "AcceptLinkedSuite", "WholeResult"),
        ("eng", "CheckResults", "AssumeGroupRoot", "WholeResult"),
        ("eng", "CheckResults", "HideDirectoryGap", "WholeResult"),
        ("eng", "CheckResults", "DropPartial", "LocalResult"),
        ("eng", "CheckResults", "HideGap", "LocalResult"),
        ("eng", "CheckResults", "DemandOwner", "LocalResult"),
        ("eng", "CheckResults", "GateLookup", "LocalResult"),
        ("eng", "CheckResults", "PreferDefect", "WholeResult"),
        ("eng", "CheckResults", "DiscardPartial", "RetainFindings"),
        ("eng", "CheckResults", "PassIncomplete", "ProcessExit"),
        ("eng", "CheckPaths", "CheckPaths", 3456),
        ("eng", "CheckPaths", "CheckLeafOnly", "BlockedPaths"),
        ("eng", "CheckPaths", "DropVisited", "BlockedPaths"),
        ("eng", "CheckPaths", "SkipInvalidChild", "NearestOwner"),
        ("eng", "CheckPaths", "ReverseGuidance", "InheritedGuidance"),
        ("eng", "CheckPaths", "AlwaysShowReadme", "InheritedGuidance"),
        ("eng", "CheckCollisions", "CheckCollisions", 18),
        ("eng", "CheckCollisions", "CompareRootSpelling", "UniqueClaims"),
        ("eng", "CheckCollisions", "CompareIdSpelling", "UniqueClaims"),
        ("eng", "CheckBoundaries", "CheckBoundaries", 84),
        ("eng", "CheckBoundaries", "AllowSuiteRoots", "CatalogAgreement"),
        ("eng", "CheckBoundaries", "AllowSuiteChildren", "CatalogAgreement"),
        ("eng", "CheckBoundaries", "IgnoreMembership", "CatalogAgreement"),
        ("eng", "CheckBoundaries", "AdvertiseClash", "SuiteRoundTrip"),
        ("eng", "CheckTestLocations", "CheckTestLocations", 180),
        ("eng", "CheckTestLocations", "EveryDirectory", "ExactLocations"),
        ("eng", "CheckTestLocations", "RequireRunner", "ExactLocations"),
        ("eng", "CheckTestLocations", "GuessFromName", "TestVerdict"),
        ("eng", "CheckTestLocations", "AcceptMisplaced", "ExactLocations"),
        ("eng", "CheckTestLocations", "HideSiblings", "OrdinaryPaths"),
    ]


@pytest.mark.tlc
def test_tlc_records_a_fresh_oracle(tmp_path: Path) -> None:
    """Check PrintT output separately from successful state exploration."""
    owner = tmp_path / "Example"
    (owner / "specs").mkdir(parents=True)
    (owner / "verification").mkdir()
    (owner / "specs/Example.tla").write_text(
        "---- MODULE Example ----\nEXTENDS Naturals, TLC\nVARIABLE x\n"
        "Init == x = 1\nNext == x' = 3 - x\nEmit == PrintT(x)\n====\n"
    )
    (owner / "verification/Example.cfg").write_text(
        "INIT Init\nNEXT Next\nINVARIANT Emit\n"
    )
    trace = tmp_path / "expected.txt"
    result = run_tlc(owner, tmp_path, "Example", "Example", trace=trace)
    expect_states(result, 2)
    assert sorted(trace.read_text().splitlines()) == ["1", "2"]
    with pytest.raises(ValueError, match="fresh"):
        run_tlc(owner, tmp_path, "Example", "Example", trace=trace)


@pytest.mark.tlc
def test_combined_model_uses_participant_specs(tmp_path: Path) -> None:
    """GROUP-002: a shared model reads both contracts at their owners."""
    owner = tmp_path / "Checkout"
    orders, billing = owner / "Orders", owner / "Billing"
    for scope in (owner, orders, billing):
        (scope / "specs").mkdir(parents=True)
    (owner / "verification").mkdir()
    (orders / "specs/Orders.tla").write_text(
        '---- MODULE Orders ----\nPaid(s) == s = "paid"\n====\n'
    )
    charge = billing / "specs/Billing.tla"
    charge.write_text('---- MODULE Billing ----\nCharged(s) == s = "paid"\n====\n')
    (owner / "specs/Checkout.tla").write_text(
        "---- MODULE Checkout ----\nEXTENDS Orders, Billing\nVARIABLE step\n"
        'Init == step = "open"\nNext == step\' = "paid"\n'
        "Confirmed == Paid(step) => Charged(step)\n====\n"
    )
    (owner / "verification/Checkout.cfg").write_text(
        "INIT Init\nNEXT Next\nINVARIANT Confirmed\n"
    )

    def explore(case: str, *members: Path) -> CompletedProcess[str]:
        work = tmp_path / case
        work.mkdir()
        return run_tlc(owner, work, "Checkout", "Checkout", participants=members)

    missing = explore("missing", orders)
    assert missing.returncode != 0
    assert "Cannot find source file for module Billing" in missing.stdout

    expect_states(explore("normal", orders, billing), 2)
    charge.write_text("---- MODULE Billing ----\nCharged(s) == FALSE\n====\n")
    expect_invariant(explore("adverse", orders, billing), "Confirmed")

    # The first directory in the search path could otherwise hide the fault.
    (orders / "specs/Billing.tla").write_text(
        "---- MODULE Billing ----\nCharged(s) == TRUE\n====\n"
    )
    with pytest.raises(ValueError, match="Ambiguous TLC module Billing.tla"):
        explore("ambiguous", orders, billing)


def test_model_inventory() -> None:
    cases = tlc_cases()
    selected = [(scope, config) for scope, _, config, _ in cases]
    # ENG-001 consumes its own fresh TLC rows in test_eng_cli.py, not here.
    selected.append(("eng", "GuidanceOracle"))
    selected.extend(
        ("eng", name)
        for name in ("ScopeViewOracle", "PublishPartial", "TrustDirectory")
    )
    selected.extend(
        ("eng", name)
        for name in ("ScopeTreeOracle", "FlattenMembers", "CountDescendants")
    )
    selected.extend(
        (".", name)
        for name in (
            "LayoutOracle",
            "TrustMappedPaths",
            "SkipLooseFiles",
            "SkipRegistered",
            "LiteralSlotOnly",
        )
    )
    selected.extend(
        (".", name)
        for name in (
            "WindowOracle",
            "ResendBatch",
            "ForgetDrain",
            "RaceIsolation",
            "LoseFallback",
            "ForceWindow",
            "HideLooseNode",
            "OmitRuby",
        )
    )
    # ENG-016 compares sealed selection with actual example attendance.
    selected.extend(
        ("eng", name)
        for name in (
            "RubyOracle",
            "TrustRSpecRows",
            "RepeatRSpecCase",
            "ReopenRubySlot",
            "LoseRubyFailure",
        )
    )
    # The completion checks replay the CLI and host observations separately.
    selected.extend(
        ("eng", name)
        for name in (
            "CompletionOracle",
            "AdoptRetry",
            "TrustSource",
            "TrustJobExit",
            "BorrowReview",
        )
    )
    selected.extend(
        (".", name)
        for name in (
            "FeedbackOracle",
            "RebaseOnResume",
            "RepeatContinuation",
            "RepeatNotice",
            "IgnoreTurn",
            "IgnoreWork",
        )
    )
    # ENG-017 keeps the original three-slot controls as well.
    selected.extend(
        ("eng", name)
        for name in (
            "CompanionOracle",
            "ForgetWave",
            "RaceCompanion",
            "CloseBeforeDrain",
            "PublishWithoutPeer",
            "CompanionVerdict",
            "LoseCompanionExit",
        )
    )
    # ENG-014 checks admission before the existing worker protocol.
    selected.extend(
        ("eng", name)
        for name in (
            "EnrollmentOracle",
            "TrustNewFamily",
            "AnyApproved",
            "StaleEnrollment",
            "ChangePartition",
        )
    )
    # ENG-013 / PLATFORM-009 compare the decision and its actual use.
    selected.extend(
        ("eng", name)
        for name in (
            "AssessmentOracle",
            "AssumeScope",
            "ForgetPartial",
            "MissExit",
            "TrustExtras",
            "LateAttempt",
        )
    )
    selected.extend(
        (".", name)
        for name in (
            "HandoffOracle",
            "StaleDecision",
            "ReplyAlone",
            "SkipPublication",
            "ResendOrder",
        )
    )
    # ENG-012 / PLATFORM-008 exercise physical and logical target binding.
    selected.extend(
        ("eng", name)
        for name in ("DotnetOracle", "IgnoreTarget", "ReuseResult", "CloseOnExit")
    )
    selected.extend(
        (".", name)
        for name in (
            "DotnetDeliveryOracle",
            "RetryTarget",
            "TrustTargetExit",
            "TrustTrxRows",
            "StopAfterFailure",
        )
    )
    # ENG-011 / PLATFORM-006 replay native step and delivery boundaries.
    selected.extend(
        ("eng", name)
        for name in (
            "NodeOracle",
            "TrustRuntime",
            "TrustNodeList",
            "ExitFirst",
            "AnyOutput",
        )
    )
    selected.extend(
        (".", name)
        for name in (
            "NodeDeliveryOracle",
            "RetryStep",
            "TrustNodeSubject",
            "IgnoreNodeBytes",
            "StopOnFailure",
        )
    )
    selected.extend(
        (".", name)
        for name in ("HintOracle", "EarlyHint", "RepeatHint", "SwapHint", "TrustHint")
    )
    # ENG-010 and PLATFORM-005 compare physical and logical observations.
    selected.extend(
        ("eng", name)
        for name in (
            "WorkerOracle",
            "IgnoreInvocation",
            "SkipFinish",
            "PublishFirstWorker",
            "RaceConsumers",
            "RaceIndependent",
        )
    )
    selected.extend(
        (".", name)
        for name in (
            "ReceiptOracle",
            "AcceptPreviousBatch",
            "UseExitAlone",
            "TrustWorkerCount",
            "AllowDiagnostic",
        )
    )
    # ENG-009 and PLATFORM-004 replay CLI and attempt observations.
    selected.extend(
        ("eng", name)
        for name in ("ImpactOracle", "SkipRelations", "TrustPrior", "OnlyAffected")
    )
    selected.extend(
        (".", name)
        for name in (
            "PlanOracle",
            "StartBeforeSeal",
            "CountDispatch",
            "UseStalePlan",
            "IgnoreExtraExit",
        )
    )
    # Both trace oracles replay fresh observations through their consumers.
    selected.extend(
        ("eng", name)
        for name in (
            "TraceOracle",
            "UnqualifiedId",
            "AcceptProposal",
            "BorrowPeer",
            "InheritParticipants",
            "DropReverse",
        )
    )
    selected.extend(
        (".", name)
        for name in (
            "TraceEvidenceOracle",
            "OnlyTests",
            "SameSet",
            "TrustDocument",
            "AnyKnownOwner",
            "TrustWitnessOwner",
        )
    )
    # PLATFORM-002 uses the eng execution contract in test_bootstrap.py.
    selected.extend(
        (".", name)
        for name in (
            "BootstrapOracle",
            "AlwaysCompile",
            "TrustCacheEntry",
            "PublishFailedBuild",
            "TryPath",
        )
    )
    # JOINT-001 compares the model with both real commands in test_eng_cli.py.
    selected.extend(
        (".", name)
        for name in (
            "JointContractOracle",
            "AllowContractMembers",
            "TrustParticipantNames",
        )
    )
    # RELOAD-001 imports the two participants explicitly in test_reload.py.
    selected.extend(
        (".", name)
        for name in (
            "ConfigReload",
            "ReloadEdges",
            "ReloadProtocol",
            "LocalReload",
            "StaleOpen",
            "LateWatch",
            "ReloadOracle",
        )
    )
    assert len(selected) == len(set(selected))
    assert set(selected) == {
        (scope, path.stem)
        for scope in (".", "eng")
        for path in (ASSETS[scope] / "verification").glob("*.cfg")
    }
    ordinary = {
        (scope, model)
        for scope, model, config, result in cases
        if isinstance(result, int) and config == model
    }
    assert ordinary == {
        (scope, path.stem)
        for scope in (".", "eng")
        for path in (ASSETS[scope] / "verification").glob("Check*.tla")
    }
    assert {(scope, model) for scope, model, _, _ in cases} == ordinary


@pytest.mark.tlc
@pytest.mark.parametrize(("scope", "model", "config", "expected"), tlc_cases())
def test_tlc(
    scope: str,
    model: str,
    config: str,
    expected: int | str,
    tmp_path: Path,
) -> None:
    # Only ordinary searches opt in. Keep each counterexample single-threaded.
    ordinary = isinstance(expected, int) and config == model
    workers = 4 if ordinary and (scope, model) in PARALLEL_SEARCHES else 1
    result = run_tlc(ASSETS[scope], tmp_path, model, config, workers=workers)
    if isinstance(expected, int):
        temporal = PROTOCOLS | {(".", "CheckInputProtocol"), ("eng", "CheckLocal")}
        expect_states(
            result,
            expected,
            branches=1 if ordinary and (scope, model) in temporal else 0,
        )
        if ordinary and (scope, model) in PROTOCOLS:
            # Dropping Completion leaves the same reachable states.
            complete = (
                "Checking temporal properties for the complete state space "
                f"with {expected} total distinct states"
            )
            tail = result.stdout.partition(complete)[2]
            assert "Finished checking temporal properties" in tail, result.stdout
    elif expected == "Refines":
        assert result.returncode == 13, result.stdout
        assert f"Action property {expected} is violated." in result.stdout
    elif expected == "Completion":
        assert result.returncode == 13, result.stdout
        assert "Temporal properties were violated" in result.stdout
        assert "Stuttering" in result.stdout
    else:
        expect_invariant(result, expected, initial=config == "FallBackToParent")
