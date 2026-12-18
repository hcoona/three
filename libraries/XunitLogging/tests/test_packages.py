"""XLOG-001: prove the two packages retain distinct xUnit dependencies."""

import json
import subprocess
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

import pytest

from tests.library import FRAMEWORKS, check_package

GROUP = Path(__file__).resolve().parents[1]
V2 = "MicrosoftExtensions.Logging.Xunit"


def logging_version(project: Path, *settings: str) -> str:
    data = json.loads(
        subprocess.check_output(
            [
                "dotnet",
                "msbuild",
                project,
                "-nologo",
                "-p:Configuration=Release",
                "-getProperty:ManagePackageVersionsCentrally",
                "-getItem:PackageVersion",
                *settings,
            ],
            cwd=GROUP,
        )
    )
    assert data["Properties"]["ManagePackageVersionsCentrally"] == "true"
    (version,) = [
        item["Version"]
        for item in data["Items"]["PackageVersion"]
        if item["Identity"] == "Microsoft.Extensions.Logging"
    ]
    return version


@pytest.mark.parametrize(
    ("component", "suite"),
    [
        (V2, "MicrosoftExtensions.Logging.Xunit.v2.Tests"),
        (f"{V2}.V3", "MicrosoftExtensions.Logging.Xunit.v3.Tests"),
    ],
)
def test_ordinary_suite_keeps_shared_logging(
    component: str, suite: str
) -> None:
    """XLOG-001: a source-only override must not reach the ordinary suite."""
    project = GROUP / component / "tests" / suite / f"{suite}.csproj"
    shared = GROUP.parent / "Directory.Packages.props"
    expected = logging_version(
        project, f"-p:DirectoryPackagesPropsPath={shared}"
    )
    assert logging_version(project) == expected, project


@pytest.mark.parametrize(
    ("project", "package", "frameworks", "xunit", "modern_logging"),
    [
        (V2, V2, FRAMEWORKS, ("xunit.abstractions", "2.0.1"), "10.0.14"),
        (
            f"{V2}.V3",
            "Hcoona.Extensions.Logging.Xunit.V3",
            ("netstandard2.0", "net11.0"),
            ("xunit.v3.extensibility.core", "1.0.0"),
            "8.0.0",
        ),
    ],
    ids=["v2", "v3"],
)
def test_adapter_dependencies(
    tmp_path: Path,
    project: str,
    package: str,
    frameworks: tuple[str, ...],
    xunit: tuple[str, str],
    modern_logging: str,
) -> None:
    archive = check_package(
        GROUP / project, tmp_path, project, package, frameworks
    )
    with ZipFile(archive) as files:
        manifest = ElementTree.fromstring(files.read(f"{package}.nuspec"))
    groups = manifest.findall(".//{*}dependencies/{*}group")
    names = {
        "netstandard2.0": ".NETStandard2.0",
        "netstandard2.1": ".NETStandard2.1",
        "net462": ".NETFramework4.6.2",
    }
    assert sorted(g.attrib["targetFramework"] for g in groups) == sorted(
        names.get(tfm, tfm) for tfm in frameworks
    )
    for group in groups:
        deps = {
            child.attrib["id"]: child.attrib["version"]
            for child in group.findall("{*}dependency")
        }
        assert {k: v for k, v in deps.items() if k.startswith("xunit")} == {
            xunit[0]: xunit[1]
        }
        modern = group.attrib["targetFramework"] == "net11.0"
        expected = modern_logging if modern else "2.1.0"
        assert deps["Microsoft.Extensions.Logging"] == expected
