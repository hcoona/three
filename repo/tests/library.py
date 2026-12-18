"""Check Three's local NuGet artifacts without publishing them."""

import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.sax.saxutils import quoteattr
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
FRAMEWORKS = ("net462", "netstandard2.0", "netstandard2.1", "net10.0", "net11.0")


def pack(component: Path, tmp_path: Path, project: str) -> Path:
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
    return artifact


def check_package(
    component: Path,
    tmp_path: Path,
    project: str,
    package_id: str,
    frameworks: tuple[str, ...] = FRAMEWORKS,
    extra_dlls: tuple[str, ...] = (),
) -> Path:
    """Run SDK package validation against the project's compatibility baseline."""
    artifact = pack(component, tmp_path, project)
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
    output = build_consumer(
        tmp_path, component / "tests/fixtures/Program.cs.in", {package_id: artifact}
    )
    assert (output / f"{project}.dll").read_bytes() == expected_library
    subprocess.run(
        ["dotnet", output / "Consumer.dll"], cwd=tmp_path / "consumer", check=True
    )
    return artifact


def check_readme(text: str, files: set[str]) -> None:
    """Check inline Markdown targets relative to the archive, not the checkout."""
    for link in re.findall(r"\]\(([^)\s]+)\)", text):
        target = urlsplit(link)
        if not target.scheme and target.path:
            path = unquote(target.path).removeprefix("./")
            assert path in files, f"Missing README target in package: {link}"


def build_consumer(
    directory: Path, source: Path, archives: dict[str, Path], *options: str
) -> Path:
    """Build an isolated client of exactly these local package versions."""
    consumer = directory / "consumer"
    consumer.mkdir()
    feed = directory / "feed"
    feed.mkdir(exist_ok=True)
    references = []
    patterns = []
    for name, archive in archives.items():
        if archive.parent != feed:
            shutil.copyfile(archive, feed / archive.name)
        version = archive.stem.removeprefix(f"{name}.")
        references.append(
            f'<PackageReference Include={quoteattr(name)} Version="[{version}]" />'
        )
        patterns.append(f"<package pattern={quoteattr(name)} />")
    template = (ROOT / "repo/tests/fixtures/Consumer.csproj.in").read_text(
        encoding="utf-8"
    )
    caller = consumer / "Consumer.csproj"
    caller.write_text(
        template.replace("PACKAGE_REFERENCES", "\n    ".join(references)),
        encoding="utf-8",
    )
    shutil.copyfile(source, consumer / "Program.cs")
    (consumer / "nuget.config").write_text(
        f"""<configuration>
  <packageSources>
    <clear />
    <add key="candidate" value={quoteattr(str(feed))} />
    <add key="upstream" value="https://api.nuget.org/v3/index.json" />
  </packageSources>
  <packageSourceMapping>
    <clear />
    <packageSource key="candidate">{"".join(patterns)}</packageSource>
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
            *options,
        ],
        cwd=ROOT,
        check=True,
    )
    return consumer / "bin/Release/net11.0"
