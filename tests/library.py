"""Check Three's local NuGet artifacts without publishing them."""

import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.sax.saxutils import quoteattr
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
        check_readme(package.read("README.md").decode("utf-8-sig"), set(files))
        expected_library = package.read(f"lib/net11.0/{project}.dll")
    consume(component, artifact, package_id, project, expected_library)
    return artifact


def check_readme(text: str, files: set[str]) -> None:
    """Check inline Markdown targets relative to the archive, not the checkout."""
    for link in re.findall(r"\]\(([^)\s]+)\)", text):
        target = urlsplit(link)
        if not target.scheme and target.path:
            path = unquote(target.path).removeprefix("./")
            assert path in files, f"Missing README target in package: {link}"


def consume(
    component: Path, archive: Path, package_id: str, project: str, library: bytes
) -> None:
    """Resolve exactly the archive just produced and run the owner's probe."""
    directory = archive.parent.parent
    consumer = directory / "consumer"
    consumer.mkdir()
    version = archive.stem.removeprefix(f"{package_id}.")
    template = (ROOT / "tests/fixtures/Consumer.csproj.in").read_text(encoding="utf-8")
    caller = consumer / "Consumer.csproj"
    caller.write_text(
        template.replace("PACKAGE_ID", package_id).replace("PACKAGE_VERSION", version),
        encoding="utf-8",
    )
    shutil.copyfile(component / "tests/fixtures/Program.cs.in", consumer / "Program.cs")
    (consumer / "nuget.config").write_text(
        f"""<configuration>
  <packageSources>
    <clear />
    <add key="candidate" value={quoteattr(str(archive.parent))} />
    <add key="upstream" value="https://api.nuget.org/v3/index.json" />
  </packageSources>
  <packageSourceMapping>
    <clear />
    <packageSource key="candidate"><package pattern="{package_id}" /></packageSource>
    <packageSource key="upstream"><package pattern="*" /></packageSource>
  </packageSourceMapping>
</configuration>
""",
        encoding="utf-8",
    )
    subprocess.run(
        [
            "dotnet",
            "build",
            caller,
            "-c",
            "Release",
            f"-p:RestorePackagesPath={directory / 'packages'}",
        ],
        cwd=ROOT,
        check=True,
    )
    output = consumer / "bin/Release/net11.0"
    assert (output / f"{project}.dll").read_bytes() == library
    subprocess.run(["dotnet", output / "Consumer.dll"], cwd=consumer, check=True)
