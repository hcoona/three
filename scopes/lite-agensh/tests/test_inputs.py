"""The same local inputs are checked by hk and by the Linux suite."""

import os
import shutil
import subprocess
from pathlib import Path

from repo.tests.tlc import tla_jar

from .lite_workspace.evidence import OWNER

ROOT = OWNER.parents[1]
TESTS = OWNER / "tests"
SCENARIOS = TESTS / "LiteAgensh.Tests/LiteAgensh.Tests.csproj"
PROJECTS = (
    OWNER / "src/LiteAgensh.csproj",
    SCENARIOS,
    TESTS / "LiteAgensh.WorkspaceTrace/LiteAgensh.WorkspaceTrace.csproj",
)


def modules(work: Path) -> list[Path]:
    work.mkdir()
    files = []
    for folder in [OWNER / "specs", OWNER / "verification"]:
        for file in sorted(folder.glob("*.tla")):
            target = work / file.name
            assert not target.exists()
            shutil.copyfile(file, target)
            files.append(target)
    assert files
    return files


def sany(work: Path, files: list[Path]) -> subprocess.CompletedProcess[str]:
    # Use the API driver: SANY's own main returns zero on some semantic errors.
    return subprocess.run(
        [
            "java",
            f"-Djava.io.tmpdir={work}",
            "-cp",
            tla_jar(),
            TESTS / "TlaSanyCheck.java",
            "--",
            *files,
        ],
        cwd=work,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )


def test_sany(tmp_path: Path) -> None:
    result = sany(tmp_path, modules(tmp_path / "modules"))
    assert result.returncode == 0, result.stdout


def test_semantic_error(tmp_path: Path) -> None:
    file = tmp_path / "BadInput.tla"
    file.write_text("---- MODULE BadInput ----\nAnswer == UnknownName\n====\n")
    result = sany(tmp_path, [file])
    assert result.returncode == 1 and "UnknownName" in result.stdout, result.stdout


def test_dotnet_inputs(tmp_path: Path) -> None:
    raw = subprocess.check_output(
        [
            "git",
            "ls-files",
            "-z",
            "--cached",
            "--others",
            "--exclude-standard",
            "--",
            OWNER.relative_to(ROOT) / "*.cs",
        ],
        cwd=ROOT,
    )
    files = [os.fsdecode(path) for path in raw.split(b"\0") if path]
    assert files
    subprocess.run(
        [
            "dotnet",
            "format",
            "whitespace",
            "--folder",
            "--verify-no-changes",
            "--include",
            *files,
        ],
        cwd=ROOT,
        check=True,
    )
    for project in PROJECTS:
        subprocess.run(
            [
                "dotnet",
                "restore",
                project,
                "--locked-mode",
                "--artifacts-path",
                tmp_path / project.stem,
            ],
            cwd=ROOT,
            check=True,
        )
