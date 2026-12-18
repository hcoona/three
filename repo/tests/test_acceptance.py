"""CI-001: a real owner needs its own route to an acceptance case."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from repo.scripts import acceptance
from repo.tests.worktrees import copy_catalog_modules

ROOT = Path(__file__).resolve().parents[2]


def test_workspace_routes(eng_assembly: Path) -> None:
    result = subprocess.check_output(
        [sys.executable, "-m", "repo.scripts", "check-acceptance", "--json"], cwd=ROOT
    )
    routes = json.loads(result)
    assert any(
        r["owner"] == "scopes/eng"
        and r["id"] == "ENG-001"
        and r["operator"] == "Lookup"
        for r in routes
    )
    assert len(routes) == len({(r["owner"], r["id"]) for r in routes})

    # PLATFORM-001: compare declared links with the verified CLI result.
    # A directory or passing pytest case alone cannot establish a suite.
    report = json.loads(
        subprocess.check_output(
            ["dotnet", eng_assembly, "verify", "catalog", "--include-scopes"], cwd=ROOT
        )
    )
    assert report["status"] == "ok" and report["diagnostics"] == []
    scopes = {row["owner"]["root"]: row for row in report["scopes"]}
    assert len(scopes) == len(report["scopes"])
    assert set(scopes) == {route["owner"] for route in routes}
    for root, row in scopes.items():
        kinds = set(row.get("contracts", {})) or {row["owner"]["kind"]}
        assert kinds == {route["kind"] for route in routes if route["owner"] == root}
    for route in routes:
        if "test" in route:
            eligible = scopes[route["owner"]]["eligibleTests"]
            assert any(
                Path(route["test"]).is_relative_to(suite) for suite in eligible
            ), (
                route["id"],
                route["test"],
                eligible,
            )


def document(docs: Path, key: str) -> None:
    """Populate the two independently inventoried sides of an obligation."""
    source = docs / "03-requirements"
    source.mkdir(parents=True, exist_ok=True)
    target = docs / "06-acceptance"
    target.mkdir(exist_ok=True)
    (docs.parent / "decision.md").write_text("# Decision\n")
    (docs.parent / "quote.py").write_text("def price(): pass\n")
    requirement = source / "rules.md"
    if not requirement.is_file():
        requirement.write_text("Basis: [Decision](../../decision.md)\n")
    with requirement.open("a") as stream:
        stream.write(f"## {key}\nReturn one quote.\n")
    with (target / "rules.md").open("a", encoding="utf-8") as stream:
        stream.write(
            f"## {key}\n\n"
            f"Refines [{key}](../03-requirements/rules.md#{key.lower()}) "
            "via [price](../../quote.py): return the quoted amount.\n"
            "Predicate: compare the returned amount; no shared state.\n"
        )


def test_only_scopes_can_lend_suites(git_worktree: Path) -> None:
    """DEV-001: keep test bytes fixed, change only the declared boundary."""
    root = git_worktree
    copy_catalog_modules(root)
    catalog = root / "repo/repoCatalog.pkl"
    start = 'amends "verification/catalog/Catalog.pkl"\n'
    member = '{ primaryProject = "App.csproj" }'
    catalog.write_text(start + f'components {{ ["Area/App"] {member} }}\n')
    for path, kind in ((".", "repository"), ("Area/App", "component")):
        docs = root / ("repo" if path == "." else path) / "docs"
        document(docs, "LOCAL-001")
        (docs / "README.md").write_text(
            f"- {kind}: [LOCAL-001](06-acceptance/rules.md#local-001) — manual: review\n",
            encoding="utf-8",
        )
    suite = root / "Area/tests"
    suite.mkdir()
    (suite / "test_case.py").write_text("def test_case(): pass\n")
    index = root / "Area/App/docs/README.md"
    index.write_text(
        index.read_text().replace(
            "manual: review", "[test_case](../../tests/test_case.py)"
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="LOCAL-001.*test_case.py.*outside"):
        acceptance.check(root)
    catalog.write_text(
        start + f'groups {{ ["Area"] {{ components {{ ["App"] {member} }} }} }}\n'
    )
    document(root / "Area/docs", "SHARED-001")
    (root / "Area/docs/README.md").write_text(
        "- group: [SHARED-001](06-acceptance/rules.md#shared-001) — manual: review\n",
        encoding="utf-8",
    )
    assert any(
        r.get("test") == "Area/tests/test_case.py" for r in acceptance.check(root)
    )


def test_joint_contract_routes(git_worktree: Path) -> None:
    """JOINT-001: no participant may lend a missing decision or delivery kind."""
    root = git_worktree
    copy_catalog_modules(root)
    (root / "repo/repoCatalog.pkl").write_text(
        'amends "verification/catalog/Catalog.pkl"\n'
        'components { ["Orders"] { primaryProject = "Orders.csproj" }\n'
        '             ["Billing"] { primaryProject = "Billing.csproj" } }\n'
        'jointContracts { ["Settlement"] { participants { "Orders"; "Billing" } } }\n'
    )
    for scope in (".", "Orders", "Billing"):
        docs = root / ("repo" if scope == "." else scope) / "docs"
        document(docs, "PRICE-001")
        kind = "repository" if scope == "." else "component"
        (docs / "README.md").write_text(
            f"- {kind}: [PRICE-001](06-acceptance/rules.md#price-001) — manual: compare quotes\n",
            encoding="utf-8",
        )
    with pytest.raises(ValueError, match="Settlement.*missing documentation index"):
        acceptance.check(root)
    joint = root / "Settlement/docs"
    document(joint, "PRICE-001")
    index = joint / "README.md"
    route = "- joint-contract: [PRICE-001](06-acceptance/rules.md#price-001) — manual: verify settlement\n"
    for wrong in ("group", "lib"):
        index.write_text(route.replace("joint-contract", wrong), encoding="utf-8")
        with pytest.raises(ValueError, match="Settlement.*unexpected kind"):
            acceptance.check(root)
    index.write_text(route, encoding="utf-8")
    assert {(r["owner"], r["kind"]) for r in acceptance.check(root)} == {
        (".", "repository"),
        ("Orders", "component"),
        ("Billing", "component"),
        ("Settlement", "joint-contract"),
    }


def test_group_and_member_routes(git_worktree: Path) -> None:
    root = git_worktree
    copy_catalog_modules(root)
    (root / "repo/repoCatalog.pkl").write_text(
        'amends "verification/catalog/Catalog.pkl"\n'
        'groups { ["Billing"] { components { ["Tax"] {\n'
        'primaryProject = "src/Tax.csproj"\n'
        'contracts { ["lib"] = "public"; ["app"] = "private" }\n'
        "} } } }\n",
        encoding="utf-8",
    )
    for name, kind in (
        (".", "repository"),
        ("Billing", "group"),
        ("Billing/Tax", "lib"),
    ):
        docs = root / ("repo" if name == "." else name) / "docs"
        document(docs, "PRICE-001")
        (docs / "README.md").write_text(
            f"- {kind}: [PRICE-001](06-acceptance/rules.md#price-001) — manual: compare quotes\n",
            encoding="utf-8",
        )
    with pytest.raises(ValueError, match="Tax.*missing 'app'"):
        acceptance.check(root)
    with (docs / "README.md").open("a", encoding="utf-8") as index:
        index.write(
            "- app: [CLI-001](06-acceptance/rules.md#cli-001) — [test_price](../tests/test_cli.py)\n"
        )
    with pytest.raises(ValueError, match="## CLI-001"):
        acceptance.check(root)
    document(docs, "CLI-001")
    with pytest.raises(ValueError, match="test_cli.py"):
        acceptance.check(root)
    test = root / "Billing/Tax/tests/test_cli.py"
    test.parent.mkdir()
    test.write_text("def test_unrelated(): pass\n")
    with pytest.raises(ValueError, match="missing test name test_price"):
        acceptance.check(root)
    test.write_text("def test_price(): pass\n")
    routes = acceptance.check(root)
    assert len(routes) == 4
    assert sum("manual" in route for route in routes) == 3
    (docs / "orphan.md").touch()
    with pytest.raises(ValueError, match="orphan.md"):
        acceptance.check(root)


@pytest.mark.parametrize(
    "fault", ["fenced", "fragment", "duplicate", "missing", "outside"]
)
def test_invalid_index(tmp_path: Path, fault: str) -> None:
    docs = tmp_path / "docs"
    document(docs, "SAMPLE-001")
    record = docs / "06-acceptance/rules.md"
    line = "- app: [SAMPLE-001](06-acceptance/rules.md#sample-001) — manual: device required"
    index = docs / "README.md"
    index.write_text(line + "\n", encoding="utf-8")
    files = {p.relative_to(tmp_path) for p in tmp_path.rglob("*") if p.is_file()}
    assert not list(acceptance.inspect(tmp_path, files, Path(), {"app"}))
    if fault == "fenced":
        line = "~~~markdown\n" + line + "\n~~~"
    elif fault == "fragment":
        line = line.replace("#sample", "#other")
    elif fault == "duplicate":
        record.write_text(
            record.read_text() + "\n## SAMPLE-001\nDuplicate.\n", encoding="utf-8"
        )
    elif fault == "outside":
        line = line.split("manual:")[0] + "[test](../../tests/test_foreign.py)"
    if fault == "missing":
        index.unlink()
    else:
        index.write_text(line + "\n", encoding="utf-8")
    assert list(acceptance.inspect(tmp_path, files, Path(), {"app"}))


@pytest.mark.parametrize(
    "fault",
    [
        "basis",
        "orphan",
        "duplicate",
        "symbol",
        "method",
        "operator",
        "property",
        "conflict",
    ],
)
def test_incomplete_guarantee(tmp_path: Path, fault: str) -> None:
    docs = tmp_path / "docs"
    document(docs, "SALE-001")
    (docs / "README.md").write_text(
        "- app: [SALE-001](06-acceptance/rules.md#sale-001) — manual: inspect display\n",
        encoding="utf-8",
    )
    case = docs / "06-acceptance/rules.md"
    (tmp_path / "specs").mkdir()
    (tmp_path / "verification").mkdir()
    spec = tmp_path / "specs/Quote.tla"
    spec.write_text("Quote(x) == x\n")
    cfg = tmp_path / "verification/Quote.cfg"
    cfg.write_text("INVARIANT Preserved\n")
    predicate = "Predicate: compare the returned amount; no shared state."
    model = "TLA+: [Quote](../../specs/Quote.tla) → [Preserved](../../verification/Quote.cfg)"
    case.write_text(case.read_text().replace(predicate, model), encoding="utf-8")
    files = {
        path.relative_to(tmp_path) for path in tmp_path.rglob("*") if path.is_file()
    }
    assert not list(acceptance.inspect(tmp_path, files, Path(), {"app"}))
    if fault == "basis":
        (tmp_path / "decision.md").unlink()
    elif fault == "orphan":
        document(docs, "SALE-002")
    elif fault == "duplicate":
        document(docs, "SALE-001")
    elif fault == "symbol":
        (tmp_path / "quote.py").write_text("def other(): pass\n")
    elif fault == "method":
        case.write_text(case.read_text().replace(model, ""))
    elif fault == "operator":
        spec.write_text("\\* Quote(x) == x\nOther == TRUE\n")
    elif fault == "property":
        cfg.write_text("INVARIANT Other \\* Preserved\nCONSTANT Preserved = TRUE\n")
    else:
        case.write_text(case.read_text() + predicate + "\n")
    assert list(acceptance.inspect(tmp_path, files, Path(), {"app"}))
