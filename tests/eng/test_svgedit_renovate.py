"""Contracts for Renovate's bundled svgedit update."""

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
APP = "src/public/app/ImageOcclusionEditor"
SCRIPT = f"{APP}/ImageOcclusionEditorWinUI3/Update-LocalSvgEditor.ps1"
NOTICE_GENERATOR = f"{APP}/script/New-ThirdPartyNotices.ps1"
NOTICE = f"{APP}/THIRD-PARTY-NOTICES.TXT"


def _renovate() -> dict[str, Any]:
    return json.loads((ROOT / "renovate.json").read_text(encoding="utf-8"))


def test_manager_captures_only_the_pinned_version() -> None:
    """Track exactly one pinned npm version in the updater."""
    (manager,) = [
        manager
        for manager in _renovate()["customManagers"]
        if manager.get("depNameTemplate") == "svgedit"
    ]
    assert manager["customType"] == "regex"
    assert manager["managerFilePatterns"] == [SCRIPT]
    assert manager["datasourceTemplate"] == "npm"
    assert manager["versioningTemplate"] == "npm"
    (pattern,) = manager["matchStrings"]
    text = (ROOT / SCRIPT).read_text(encoding="utf-8")
    (match,) = re.finditer(pattern.replace("(?<", "(?P<"), text)
    assert match[0] == f'$PinnedVersion = "{match["currentValue"]}"'


def test_upgrade_refreshes_integrity_and_notice_for_manual_review() -> None:
    """Run the scoped and allowlisted commands in dependency order."""
    (rule,) = [
        rule
        for rule in _renovate()["packageRules"]
        if "svgedit" in rule.get("matchDepNames", [])
    ]
    assert rule["matchManagers"] == ["custom.regex"]
    assert rule["matchFileNames"] == [SCRIPT]
    assert rule["automerge"] is False
    tasks = rule["postUpgradeTasks"]
    assert tasks["fileFilters"] == [SCRIPT, NOTICE]
    assert tasks["executionMode"] == "branch"
    prefix = "pwsh -NoLogo -NoProfile -NonInteractive -File"
    assert tasks["commands"] == [
        f"{prefix} {SCRIPT} -RefreshPinnedIntegrity",
        f"{prefix} {NOTICE_GENERATOR} -SvgEditOnly",
    ]
    config = (ROOT / ".github/renovate/global.cjs").read_text(encoding="utf-8")
    allowlist = config.partition("allowedCommands: [")[2].partition("],")[0]
    allowed = re.findall(r"String\.raw`([^`]*)`", allowlist)
    for command in tasks["commands"]:
        assert any(re.search(pattern, command) for pattern in allowed)
        assert not any(
            re.search(pattern, f"{command} -Force") for pattern in allowed
        )


def test_override_requires_explicit_integrity() -> None:
    """Reject an unpinned version before entering the download path."""
    pwsh = shutil.which("pwsh")
    if pwsh is None:
        pytest.skip("PowerShell is not installed")
    result = subprocess.run(  # noqa: S603 - Fixed local script and arguments.
        [
            pwsh,
            "-NoLogo",
            "-NoProfile",
            "-NonInteractive",
            "-File",
            str(ROOT / SCRIPT),
            "-Version",
            "0.0.0",
            "-WhatIf",
        ],
        capture_output=True,
        check=False,
        text=True,
        timeout=30,
    )
    assert result.returncode != 0
    assert "No integrity pinned for svgedit 0.0.0" in result.stderr
