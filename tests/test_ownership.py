"""Run TLC on each finite model and on each intentionally faulty variant."""

import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def tla_jar() -> Path:
    location = subprocess.check_output(
        ["mise", "where", "github:tlaplus/tlaplus"], cwd=ROOT, text=True
    ).strip()
    return Path(location) / "tla2tools.jar"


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


def test_model_inventory() -> None:
    cases = tlc_cases()
    selected = [(scope, config) for scope, _, config, _ in cases]
    assert len(selected) == len(set(selected))
    assert set(selected) == {
        (scope, path.stem)
        for scope in (".", "eng")
        for path in (ROOT / scope / "verification").glob("*.cfg")
    }
    ordinary = {
        (scope, model)
        for scope, model, config, result in cases
        if isinstance(result, int) and config == model
    }
    assert ordinary == {
        (scope, path.stem)
        for scope in (".", "eng")
        for path in (ROOT / scope / "verification").glob("Check*.tla")
    }
    assert {(scope, model) for scope, model, _, _ in cases} == ordinary


@pytest.mark.tlc
@pytest.mark.parametrize(("scope", "model", "config", "expected"), tlc_cases())
def test_tlc(
    scope: str,
    model: str,
    config: str,
    expected: int | str,
    tla_jar: Path,
    tmp_path: Path,
) -> None:
    result = subprocess.run(
        [
            "java",
            "-XX:+UseParallelGC",
            # TLA+ Tools 1.7.4 shares module files outside -metadir (tlaplus/tlaplus#378).
            f"-Djava.io.tmpdir={tmp_path}",
            "-DTLA-Library=../specs",
            "-cp",
            str(tla_jar),
            "tlc2.TLC",
            "-metadir",
            str(tmp_path / "states"),
            "-config",
            f"{config}.cfg",
            f"{model}.tla",
        ],
        cwd=ROOT / scope / "verification",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    if isinstance(expected, int):
        assert result.returncode == 0, result.stdout
        assert (
            f", {expected} distinct states found, 0 states left on queue."
            in result.stdout
        )
    elif expected == "Refines":
        assert result.returncode == 13, result.stdout
        assert f"Action property {expected} is violated." in result.stdout
    elif expected == "Completion":
        assert result.returncode == 13, result.stdout
        assert "Temporal properties were violated" in result.stdout
        assert "Stuttering" in result.stdout
    else:
        assert result.returncode == 12, result.stdout
        suffix = " by the initial state:" if config == "FallBackToParent" else "."
        assert f"Invariant {expected} is violated{suffix}" in result.stdout
