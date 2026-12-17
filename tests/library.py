"""Check Three's local NuGet artifacts without publishing them."""

import subprocess
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORKS = ("net462", "netstandard2.0", "netstandard2.1", "net10.0", "net11.0")


def check_package(
    component: Path,
    tmp_path: Path,
    project: str,
    package_id: str,
    frameworks: tuple[str, ...] = FRAMEWORKS,
    extra_dlls: tuple[str, ...] = (),
) -> Path:
    """Run SDK package validation against the project's compatibility baseline."""
    output = tmp_path / "feed"
    subprocess.run(
        [
            "dotnet",
            "pack",
            component / "src" / f"{project}.csproj",
            "-c",
            "Release",
            "-p:RestoreLockedMode=true",
            "--artifacts-path",
            tmp_path / "artifacts",
            "--output",
            output,
        ],
        cwd=ROOT,
        check=True,
    )
    (artifact,) = output.glob("*.nupkg")
    with ZipFile(artifact) as package:
        files = package.namelist()
        assert f"{package_id}.nuspec" in files
        assert len(files) == len(set(files))
        expected = {f"lib/{tfm}/{project}.dll" for tfm in frameworks}
        assert {f for f in files if f.endswith(".dll")} == expected.union(extra_dlls)
        for path in ("README.md", "CHANGELOG.md"):
            assert package.read(path) == (component / path).read_bytes()
        for path in (
            "COPYING",
            "COPYING.LESSER",
            "LICENSES/LGPL-3.0-linking-exception.txt",
        ):
            assert package.read(path) == (ROOT / path).read_bytes()
    return artifact
