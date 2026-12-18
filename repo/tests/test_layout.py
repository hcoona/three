"""LAYOUT-001: enforce placement on the actual Git inputs, not only examples."""

import json
import subprocess
from pathlib import Path


def test_checkout_layout(eng_assembly: Path) -> None:
    root = Path(__file__).resolve().parents[2]

    def call(*args: str) -> dict:
        return json.loads(
            subprocess.check_output(["dotnet", eng_assembly, *args], cwd=root)
        )

    result = call("verify", "layout")
    assert result["status"] == "ok" and result["diagnostics"] == []
    assert result == call("verify", "catalog", "--include-scopes")
    rows = {r["owner"]["root"]: r for r in result["scopes"]}
    assert rows["."]["assetRoot"] == "repo"
    assert rows["."]["tests"] == "repo/tests"
    for item in (
        "repo/repoCatalog.pkl",
        "repo/tests",
        "repo/scripts/ci.py",
        "repo/docs/README.md",
        "repo/specs/PhysicalLayout.tla",
        "repo/verification/catalog/Catalog.pkl",
        "AGENTS.md",
        ".github/workflows/ci.yml",
    ):
        assert call("context", item)["context"]["owner"] == rows["."]["owner"]
    for row in rows.values():
        if row["owner"]["kind"] != "repository":
            assert row["assetRoot"] == row["owner"]["root"]
        if suite := row.get("tests"):
            assert call("context", suite)["context"]["owner"] == row["owner"]
