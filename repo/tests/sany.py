"""Run Three's strict SANY checks on isolated, owner-local TLA+ modules."""

import shutil
import subprocess
from pathlib import Path

from .tlc import tla_jar


def modules(owner: Path, work: Path) -> list[Path]:
    work.mkdir()
    files = []
    for folder in [owner / "specs", owner / "verification"]:
        for file in sorted(folder.glob("*.tla")):
            target = work / file.name
            assert file.is_file() and not file.is_symlink()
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
            Path(__file__).with_name("TlaSanyCheck.java"),
            "--",
            *files,
        ],
        cwd=work,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
