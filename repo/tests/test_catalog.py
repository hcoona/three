"""Check project registration with the catalog schema used by hk."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from repo.tests.worktrees import copy_catalog_modules

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "repo/verification/catalog"
EMPTY_CATALOG = {"components": {}, "groups": {}, "jointContracts": {}}


def render(path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["pkl", "eval", "-f", "json", path], capture_output=True, text=True
    )


def export_catalog(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "pkl",
            "eval",
            "--no-project",
            "--root-dir",
            ".",
            "--allowed-modules",
            "pkl:,file:",
            "--allowed-resources",
            "^$",
            "repo/verification/catalog/Export.pkl",
        ],
        cwd=root,
        capture_output=True,
        text=True,
    )


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    root = tmp_path / "sample checkout"
    copy_catalog_modules(root)
    (root / "repo/repoCatalog.pkl").write_text(
        'amends "verification/catalog/Catalog.pkl"\n', encoding="utf-8"
    )
    return root


def test_export_preserves_the_complete_example(checkout: Path) -> None:
    source = CATALOG / "example.pkl"
    sample = source.read_text(encoding="utf-8").replace(
        'amends "Catalog.pkl"', 'amends "verification/catalog/Catalog.pkl"'
    )
    (checkout / "repo/repoCatalog.pkl").write_text(sample, encoding="utf-8")
    expected = render(source)
    assert expected.returncode == 0, expected.stderr
    result = export_catalog(checkout)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == json.loads(expected.stdout)


def test_lookalike_module_is_not_a_typed_catalog(checkout: Path) -> None:
    path = checkout / "repo/repoCatalog.pkl"
    path.write_text(
        "components = new Dynamic {}\ngroups = new Dynamic {}\njointContracts = new Dynamic {}\n",
        encoding="utf-8",
    )
    direct = render(path)
    assert direct.returncode == 0, direct.stderr
    assert json.loads(direct.stdout) == EMPTY_CATALOG
    result = export_catalog(checkout)
    assert result.returncode != 0
    assert "Catalog" in result.stderr


def test_hook_checks_the_catalog_even_with_custom_output(checkout: Path) -> None:
    shutil.copyfile(ROOT / "hk.pkl", checkout / "hk.pkl")
    subprocess.run(["git", "init", "-q"], cwd=checkout, check=True)
    hook = ["hk", "check", "--all", "--step", "catalog-schema"]
    subprocess.run(hook, cwd=checkout, check=True)
    path = checkout / "repo/repoCatalog.pkl"
    with path.open("a", encoding="utf-8") as file:
        file.write(orders('contracts { ["app"] = "unknown" }'))
        file.write(
            '\noutput { text = #"{"components":{},"groups":{},"jointContracts":{}}"# }\n'
        )
    direct = render(path)
    assert direct.returncode == 0, direct.stderr
    assert json.loads(direct.stdout) == EMPTY_CATALOG
    result = subprocess.run(hook, cwd=checkout, capture_output=True, text=True)
    assert result.returncode != 0
    assert "unknown" in result.stderr + result.stdout


def test_export_ignores_unrelated_project_settings(checkout: Path) -> None:
    (checkout / "PklProject").write_text("invalid project syntax\n", encoding="utf-8")
    result = export_catalog(checkout)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {
        "components": {},
        "groups": {},
        "jointContracts": {},
    }


@pytest.mark.parametrize(
    "expression",
    ['read("data.txt").text', 'import("../outside.pkl").path'],
)
def test_export_is_limited_to_checkout_modules(checkout: Path, expression: str) -> None:
    (checkout / "repo/data.txt").write_text("package.json", encoding="utf-8")
    (checkout.parent / "outside.pkl").write_text(
        'path = "package.json"\n', encoding="utf-8"
    )
    path = checkout / "repo/repoCatalog.pkl"
    # The catalog is one directory below the checkout. Preserve the
    # external import probe across this move.
    expression = expression.replace("../outside.pkl", "../../outside.pkl")
    with path.open("a", encoding="utf-8") as file:
        file.write(f'components {{ ["Client"] {{ primaryProject = {expression} }} }}\n')
    direct = render(path)
    assert direct.returncode == 0, direct.stderr
    result = export_catalog(checkout)
    assert result.returncode != 0
    assert "Refusing" in result.stderr, result.stderr


def test_joint_contract_registration(checkout: Path) -> None:
    """JOINT-001: a participant reference is never a member declaration."""
    catalog = checkout / "repo/repoCatalog.pkl"
    base = catalog.read_text()
    participants = 'participants { "Orders"; "Billing" }'
    cases = [
        'groups { ["Empty"] {} }',
        'groups { ["Empty"] { projects { "tests/Only.csproj" } } }',
    ]
    for body in (
        "",
        'participants { "Orders" }',
        'participants { "Orders"; "Orders" }',
        'participants { "Orders"; " " }',
        participants + "; components {}",
        participants + '; components { ["Member"] { primaryProject = "App.csproj" } }',
        participants + '; primaryProject = "Agent.csproj"',
        participants + '; projects { "src/Product.csproj" }',
        participants + '; projects { "tests/../Product.csproj" }',
        participants + '; projects { "tests/Suite.csproj"; "tests/Suite.csproj" }',
        participants + '; contracts { ["lib"] = "public" }',
    ):
        cases.append('jointContracts { ["Paid"] { ' + body + " } }")
    for declaration in cases:
        catalog.write_text(base + declaration + "\n")
        assert export_catalog(checkout).returncode != 0, declaration

    catalog.write_text(
        base + 'components { ["Orders"] { primaryProject = "Orders.csproj" }\n'
        '  ["Billing"] { primaryProject = "Billing.csproj" } }\n'
        'jointContracts { ["Paid"] { ' + participants + " } }\n"
    )
    result = export_catalog(checkout)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["jointContracts"] == {
        "Paid": {"participants": ["Orders", "Billing"], "projects": []}
    }


def test_component_and_group_registrations() -> None:
    result = render(CATALOG / "example.pkl")
    assert result.returncode == 0, result.stderr
    catalog = json.loads(result.stdout)
    assert set(catalog["components"]) == {"scopes/eng"}
    assert set(catalog["groups"]) == {"scopes/Checkout"}
    assert catalog["jointContracts"] == {
        "scopes/OrderAudit": {
            "participants": ["eng", "Orders"],
            "projects": ["tests/Audit/Audit.csproj"],
        }
    }
    checkout = catalog["groups"]["scopes/Checkout"]
    assert set(checkout["components"]) == {
        "scopes/Orders",
        "scopes/Client",
        "scopes/Parser",
        "scopes/Worker",
    }
    orders = checkout["components"]["scopes/Orders"]
    assert orders == {
        "primaryProject": "src/Orders.csproj",
        "additionalProjects": [
            "Rules/Orders.Rules.csproj",
            "tests/Orders.UnitTests/Orders.UnitTests.csproj",
            "tests/Orders.IntegrationTests/Orders.IntegrationTests.csproj",
            "tests/Orders.TestUtilities/Orders.TestUtilities.csproj",
        ],
        "contracts": {},
    }
    assert checkout["projects"] == [
        "tests/Checkout.EndToEndTests/Checkout.EndToEndTests.csproj"
    ]
    assert set(checkout) == {"components", "projects"}
    assert catalog["components"]["scopes/eng"]["additionalProjects"] == []


def orders(registrations: str, *, primary_project: str = "Orders.csproj") -> str:
    return (
        f'components {{ ["Orders"] {{ primaryProject = "{primary_project}"\n'
        f"{registrations}\n}} }}"
    )


def render_declaration(
    directory: Path, declaration: str
) -> subprocess.CompletedProcess[str]:
    shutil.copyfile(CATALOG / "Catalog.pkl", directory / "Catalog.pkl")
    path = directory / "example.pkl"
    path.write_text(f'amends "Catalog.pkl"\n{declaration}\n', encoding="utf-8")
    return render(path)


def test_empty_catalog_is_a_complete_result(tmp_path: Path) -> None:
    result = render_declaration(tmp_path, "")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {
        "components": {},
        "groups": {},
        "jointContracts": {},
    }


def test_reading_one_component_can_miss_an_invalid_sibling(tmp_path: Path) -> None:
    result = render_declaration(
        tmp_path,
        """
components {
    ["Orders"] { primaryProject = "src/Orders.csproj" }
    ["Client"] {
        primaryProject = "package.json"
        contracts { ["lib"] = "unknown" }
    }
}
""",
    )
    assert result.returncode != 0
    assert "unknown" in result.stderr, result.stderr
    selected = subprocess.run(
        ["pkl", "eval", "-x", 'components["Orders"].primaryProject', "example.pkl"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert selected.returncode == 0, selected.stderr
    assert selected.stdout.strip() == "src/Orders.csproj"


def test_registration_alone_cannot_supply_a_component_id(tmp_path: Path) -> None:
    missing = render_declaration(
        tmp_path, 'components { ["Client"] { primaryProject = "package.json" } }'
    )
    assert missing.returncode == 0, missing.stderr
    manifest = tmp_path / "Client" / "package.json"
    manifest.parent.mkdir()
    for content in ('{"name":"@example/client"}', '{"name":"renamed"}', "{"):
        manifest.write_text(content, encoding="utf-8")
        result = render(tmp_path / "example.pkl")
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout) == json.loads(missing.stdout)


@pytest.mark.parametrize("path", ["tests/Unit.csproj", "src/Unit.csproj"])
def test_additional_path_does_not_classify_a_suite(tmp_path: Path, path: str) -> None:
    declaration = orders(f'additionalProjects {{ "{path}" }}')
    result = render_declaration(tmp_path, declaration)
    assert result.returncode == 0, result.stderr
    component = json.loads(result.stdout)["components"]["Orders"]
    assert component["primaryProject"] == "Orders.csproj"
    assert component["additionalProjects"] == [path]


@pytest.mark.parametrize(
    "declaration",
    [
        orders("", primary_project="tests/Orders.csproj"),
        orders('additionalProjects { "Orders.csproj" }'),
        orders('additionalProjects { "Rules.csproj"; "Rules.csproj" }'),
        orders('additionalProjects { "tests/Unit.csproj"; "tests/Unit.csproj" }'),
        orders('additionalProjects { "../Rules.csproj" }'),
        orders('additionalProjects { "tests/../Unit.csproj" }'),
        'groups { ["Checkout"] { projects { "Orders/tests/Unit.csproj" } } }',
        'groups { ["Checkout"] { projects { "tests/E2E.csproj"; "tests/E2E.csproj" } } }',
    ],
)
def test_invalid_project_registration(tmp_path: Path, declaration: str) -> None:
    # Keep project errors independent of the nonempty membership rule.
    if declaration.startswith("groups"):
        declaration = declaration.replace(
            "projects {",
            'components { ["Client"] { primaryProject = "Client.csproj" } }; projects {',
        )
    result = render_declaration(tmp_path, declaration)
    assert result.returncode != 0
    assert "type constraint" in result.stderr.lower(), result.stderr


@pytest.mark.parametrize(
    "declaration",
    [
        'projects { ["Orders"] { primaryProject = "Orders.csproj" } }',
        'components { ["Orders"] { entry = "Orders.csproj" } }',
        'groups { ["Checkout"] { projects { ["Orders"] { primaryProject = "Orders.csproj" } } } }',
        'groups { ["Checkout"] { additionalProjects { "tests/E2E.csproj" } } }',
        'groups { ["Checkout"] { primaryProject = "Checkout.csproj" } }',
        'components { ["Orders"] { additionalProjects { "Rules.csproj" } } }',
    ],
)
def test_reject_mixed_or_incomplete_owner_declarations(
    tmp_path: Path, declaration: str
) -> None:
    result = render_declaration(tmp_path, declaration)
    assert result.returncode != 0
