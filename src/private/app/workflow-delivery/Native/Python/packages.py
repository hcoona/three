"""Native distribution metadata and registered installed-product checks.

UV owns selection, builds and installation. Hatchling and nbgv-python own
project metadata/version projection; this helper does not parse their config.
"""

from __future__ import annotations

import email.policy
import hashlib
import importlib
import importlib.metadata
import json
import os
import shutil
import stat
import subprocess
import sys
import tarfile
import tomllib
import zipfile
from email.parser import BytesParser
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from hatchling.metadata.core import ProjectMetadata
    from packaging.version import Version

# Iterating a compressed sdist decompresses every member, so declared contents
# and member headers bound that expansion. A wheel reads only its directory and
# METADATA, so neither bound applies to it.
MAX_SDIST_CONTENTS = 256 * 1024 * 1024
MAX_SDIST_MEMBERS = 20000
MAX_METADATA = 1024 * 1024
MAX_INDEX_FILES = 4096
QUALITY = "python/hcoona-release-smoke-python-v1"
DESCRIPTOR = "workflow-delivery.release-unit.yml"


def _discover_unit(name: str, repo_root: Path) -> tuple[Path, list[str]] | None:
    import yaml  # noqa: PLC0415

    roots = (
        repo_root / "src/public",
        repo_root / "tests/private/app/workflow-delivery/fixtures/products",
    )
    for base in roots:
        if not base.is_dir():
            continue
        for decl_path in sorted(base.rglob(DESCRIPTOR)):
            unit = yaml.safe_load(decl_path.read_text(encoding="utf-8"))
            builds = (unit or {}).get("builds") or []
            if len(builds) != 1:
                continue
            build = builds[0]
            if build.get("definition") != "python/distribution-set-v1":
                continue
            manifest = (decl_path.parent / build["entry-point"]).resolve()
            if not manifest.is_file():
                continue
            data = tomllib.loads(manifest.read_text(encoding="utf-8"))
            if (data.get("project") or {}).get("name") == name:
                qual = build.get("qualification") or {}
                return manifest.parent, list(qual.get("api") or [])
    return None


def _find_declared_api(project_dir: Path) -> list[str]:
    import yaml  # noqa: PLC0415

    manifest = (project_dir / "pyproject.toml").resolve()
    for candidate in (project_dir.resolve(), *project_dir.resolve().parents):
        decl_path = candidate / DESCRIPTOR
        if decl_path.is_file():
            unit = yaml.safe_load(decl_path.read_text(encoding="utf-8"))
            for build in (unit or {}).get("builds") or []:
                entry = build.get("entry-point")
                if entry and (decl_path.parent / entry).resolve() == manifest:
                    qual = build.get("qualification") or {}
                    return list(qual.get("api") or [])
        if (candidate / "dirs.proj").is_file():
            break
    message = f"Missing release-unit declaration for {project_dir}"
    raise ValueError(message)


def _project_spec(
    project_dir: Path, api_override: list[str] | None = None
) -> dict:
    pyproject = tomllib.loads(
        (project_dir / "pyproject.toml").read_text(encoding="utf-8")
    )
    proj = pyproject["project"]
    requires = list(proj.get("dependencies", []))
    src_root = project_dir / "src"
    pkg_dirs = [
        p
        for p in sorted(src_root.iterdir())
        if p.is_dir() and (p / "__init__.py").is_file()
    ]
    if len(pkg_dirs) != 1:
        message = f"Expected one src package in {project_dir}"
        raise ValueError(message)
    module = pkg_dirs[0].name
    wheel_files = {
        p.relative_to(src_root).as_posix()
        for p in pkg_dirs[0].rglob("*.py")
        if p.is_file()
    }
    if (pkg_dirs[0] / "py.typed").is_file():
        wheel_files.add(f"{module}/py.typed")
    sdist_files = {f"src/{rel}" for rel in wheel_files} | {
        "pyproject.toml",
        "README.md",
    }
    if (project_dir / "LICENSE").is_file():
        sdist_files.add("LICENSE")
    if (project_dir / "CHANGELOG.md").is_file():
        sdist_files.add("CHANGELOG.md")
    api = (
        api_override
        if api_override is not None
        else _find_declared_api(project_dir)
    )
    return {
        "module": module,
        "wheel": wheel_files,
        "sdist": sdist_files,
        "requires": requires,
        "api": api,
    }


def _repo_root() -> Path:
    here = Path(__file__).resolve()
    return next(
        (p for p in here.parents if (p / "dirs.proj").is_file()), here.parent
    )


def product(
    name: str,
    quality: str,
    *,
    project_dir: Path | None = None,
    api_override: list[str] | None = None,
) -> dict:
    """Resolve a declared Python release unit from native project metadata."""
    if quality != QUALITY:
        message = "Unsupported registered Python package quality"
        raise ValueError(message)
    if project_dir is not None:
        if not project_dir.is_dir():
            message = "Unsupported registered Python package quality"
            raise ValueError(message)
        return _project_spec(project_dir, api_override)
    discovered = _discover_unit(name, _repo_root())
    if discovered is None or not discovered[0].is_dir():
        message = "Unsupported registered Python package quality"
        raise ValueError(message)
    resolved_dir, discovered_api = discovered
    return _project_spec(
        resolved_dir,
        api_override if api_override is not None else discovered_api,
    )


def _project_metadata(project: Path) -> ProjectMetadata:
    from hatchling.builders.wheel import WheelBuilder  # noqa: PLC0415

    return WheelBuilder(str(project.resolve())).metadata


def _interpreter_facts() -> dict[str, str]:
    return {
        "implementation": sys.implementation.name,
        "interpreter_version": ".".join(
            str(part) for part in sys.version_info[:3]
        ),
    }


def native_identity(project: Path) -> dict:
    """Use the maintained backend, including its maintained version plugin."""
    metadata = _project_metadata(project)
    return {"name": metadata.core.name, "version": metadata.version}


def _version_facts(metadata: ProjectMetadata, version: Version) -> dict:
    return {
        "name": metadata.core.name,
        "version": str(version),
        "local_version": version.local,
        "dependencies": metadata.core.dependencies,
        **_interpreter_facts(),
    }


def native_version_facts(project: Path) -> dict:
    """Expose maintained backend and version facts for the caller."""
    from packaging.version import Version  # noqa: PLC0415

    metadata = _project_metadata(project)
    source = metadata.hatch.version.source
    if source.PLUGIN_NAME != "nbgv":
        message = "Unsupported selected native version source"
        raise ValueError(message)
    data = source.get_version_data()
    version = Version(metadata.version)
    if Version(data["version"]) != version:
        message = "Native backend version recomputation differs"
        raise ValueError(message)
    native = data["metadata"]
    return {
        **_version_facts(metadata, version),
        "commit": native["GitCommitId"],
        "public_release": native["PublicRelease"],
    }


def native_static_version_facts(project: Path) -> dict:
    """Expose maintained backend facts of a static [project].version."""
    from packaging.version import Version  # noqa: PLC0415

    metadata = _project_metadata(project)
    if "version" in metadata.core.dynamic:
        message = "Unsupported selected native version source"
        raise ValueError(message)
    return _version_facts(metadata, Version(metadata.version))


def member_path(name: str) -> str:
    """Reject reader-ambiguous archive coordinates before metadata lookup."""
    value = name.removesuffix("/")
    if (
        not value
        or "\\" in value
        or ":" in value
        or "\x00" in value
        or any(part in ("", ".", "..") for part in value.split("/"))
        or PurePosixPath(value).is_absolute()
    ):
        message = "Invalid archive member path"
        raise ValueError(message)
    return value


def metadata_identity(
    data: bytes, name: str, version: str, requires: list
) -> None:
    """Compare native metadata through maintained packaging semantics."""
    from packaging.utils import canonicalize_name  # noqa: PLC0415
    from packaging.version import Version  # noqa: PLC0415

    message = BytesParser(policy=email.policy.compat32).parsebytes(data)
    names = message.get_all("Name", [])
    versions = message.get_all("Version", [])
    if (
        len(names) != 1
        or len(versions) != 1
        or canonicalize_name(names[0]) != canonicalize_name(name)
        or Version(versions[0]) != Version(version)
        or message.get_all("Requires-Dist", []) != requires
    ):
        message = "Distribution metadata identity differs"
        raise ValueError(message)


class _Inventory:
    """Unique native member inventory used by both standard archive readers."""

    def __init__(
        self,
        contents_limit: int | None = None,
        member_limit: int | None = None,
    ) -> None:
        self.contents_limit = contents_limit
        self.member_limit = member_limit
        self.members: set[str] = set()
        self.files: set[str] = set()
        self.total = 0

    def add(self, coordinate: str, size: int, *, regular: bool) -> str:
        coordinate = member_path(coordinate)
        if (
            coordinate in self.members
            or size < 0
            or (
                self.member_limit is not None
                and len(self.members) >= self.member_limit
            )
        ):
            message = "Ambiguous or oversized archive"
            raise ValueError(message)
        self.members.add(coordinate)
        self.total += size
        if self.contents_limit is not None and self.total > self.contents_limit:
            message = "Oversized archive contents"
            raise ValueError(message)
        if regular:
            self.files.add(coordinate)
        return coordinate


def _wheel(path: Path, payload: set[str]) -> tuple[set[str], bytes, set[str]]:
    inventory = _Inventory()
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        for info in infos:
            if stat.S_ISLNK(info.external_attr >> 16):
                message = "Unsupported archive link"
                raise ValueError(message)
            inventory.add(
                info.filename, info.file_size, regular=not info.is_dir()
            )
        metadata = [
            info
            for info in infos
            if info.filename in inventory.files
            and info.filename.count("/") == 1
            and info.filename.endswith(".dist-info/METADATA")
        ]
        if len(metadata) != 1 or metadata[0].file_size > MAX_METADATA:
            message = "Missing or ambiguous wheel metadata"
            raise ValueError(message)
        data = archive.read(metadata[0])
    return inventory.files, data, payload


def _sdist(path: Path, payload: set[str]) -> tuple[set[str], bytes, set[str]]:
    inventory = _Inventory(MAX_SDIST_CONTENTS, MAX_SDIST_MEMBERS)
    metadata = []
    with tarfile.open(path, "r:*") as archive:
        for info in archive:
            if not (info.isfile() or info.isdir()):
                message = "Unsupported archive member type"
                raise ValueError(message)
            coordinate = inventory.add(
                info.name, info.size, regular=info.isfile()
            )
            if (
                info.isfile()
                and coordinate.count("/") == 1
                and coordinate.endswith("/PKG-INFO")
            ):
                metadata.append(info)
        roots = {coordinate.split("/")[0] for coordinate in inventory.members}
        if len(roots) != 1 or len(metadata) != 1:
            message = "Missing or ambiguous sdist metadata/root"
            raise ValueError(message)
        if metadata[0].size > MAX_METADATA:
            message = "Oversized sdist metadata"
            raise ValueError(message)
        stream = archive.extractfile(metadata[0])
        if stream is None:
            message = "Missing sdist metadata"
            raise ValueError(message)
        with stream:
            data = stream.read(MAX_METADATA + 1)
    root = roots.pop()
    return inventory.files, data, {root + "/" + item for item in payload}


def inspect_archive(  # noqa: PLR0913 - optional project_dir override for transferred control.
    path: Path,
    name: str,
    version: str,
    quality: str,
    *,
    check_contents: bool = True,
    project_dir: Path | None = None,
) -> dict:
    """Inspect supported native archives without extracting source payload."""
    # Consumers use the standard library; inspection uses prepared tools.
    from packaging.utils import (  # noqa: PLC0415
        canonicalize_name,
        parse_sdist_filename,
        parse_wheel_filename,
    )
    from packaging.version import Version  # noqa: PLC0415

    selected = product(name, quality, project_dir=project_dir, api_override=[])
    if not path.is_file():
        message = "Invalid original distribution"
        raise ValueError(message)
    if path.suffix == ".whl":
        native_name, native_version, _, _ = parse_wheel_filename(path.name)
        kind = "python-wheel"
        files, data, required = _wheel(path, selected["wheel"])
    else:
        native_name, native_version = parse_sdist_filename(path.name)
        kind = "python-sdist"
        files, data, required = _sdist(path, selected["sdist"])
    metadata_identity(data, name, version, selected["requires"])
    if (
        canonicalize_name(name) != native_name
        or Version(version) != native_version
    ):
        message = "Distribution filename identity differs"
        raise ValueError(message)
    if check_contents and not required.issubset(files):
        message = "Missing registered product payload"
        raise ValueError(message)
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {
        "kind": kind,
        # Keep the caller's spelling for its lexical directory comparison.
        "path": str(path.absolute()),
        "length": path.stat().st_size,
        "sha256": digest,
    }


def inspect_outputs(
    directory: Path,
    name: str,
    version: str,
    quality: str,
    *,
    project_dir: Path | None = None,
) -> list:
    """Retain the complete output set without product payload checks."""
    outputs = [
        inspect_archive(
            path,
            name,
            version,
            quality,
            check_contents=False,
            project_dir=project_dir,
        )
        for path in directory.iterdir()
    ]
    if sorted(output["kind"] for output in outputs) != [
        "python-sdist",
        "python-wheel",
    ]:
        message = "Incomplete or undeclared native distribution set"
        raise ValueError(message)
    return sorted(outputs, key=lambda output: output["kind"])


def consume(
    name: str,
    version: str,
    quality: str,
    *,
    project_dir: Path | None = None,
    api_override: list[str] | None = None,
) -> dict:
    """Check native installed metadata and the registered API from this venv."""
    selected = product(
        name, quality, project_dir=project_dir, api_override=api_override
    )
    distribution = importlib.metadata.distribution(name)
    if distribution.metadata["Name"] != name or distribution.version != version:
        message = "Installed native metadata identity differs"
        raise ValueError(message)
    root = Path(sys.prefix).resolve()
    files = distribution.files
    if files is None:
        message = "Installed distribution has no native file inventory"
        raise ValueError(message)
    installed = {_installed_path(distribution, file) for file in files}
    module = importlib.import_module(selected["module"])
    origin = Path(cast("str", module.__file__)).resolve()
    if (
        sys.prefix == sys.base_prefix
        or not origin.is_relative_to(root)
        or origin not in installed
        or not all(
            callable(getattr(module, api, None)) for api in selected["api"]
        )
        or ("project_id" in selected["api"] and module.project_id() != name)
        or not _installed_requirements(selected["requires"], root)
    ):
        message = "Installed origin or registered API differs"
        raise ValueError(message)
    return {
        "name": distribution.metadata["Name"],
        "version": distribution.version,
        "origin": str(origin),
    }


def _installed_path(
    distribution: importlib.metadata.Distribution, file: str | PurePosixPath
) -> Path:
    # Only filesystem-backed distributions can supply installed origins.
    return Path(cast("Path", distribution.locate_file(file))).resolve()


def nbgv_consumer(checkout: Path, version: str) -> dict:
    """Exercise Hatchling and the installed script in a separate checkout."""
    project = Path.cwd() / "project"
    config = project / ".config"
    config.mkdir(parents=True)
    shutil.copyfile(
        checkout / ".config/dotnet-tools.json", config / "dotnet-tools.json"
    )
    shutil.copyfile(checkout / "global.json", project / "global.json")
    (project / "pyproject.toml").write_text(
        """[build-system]
requires = ["hatchling", "nbgv-python"]
build-backend = "hatchling.build"

[project]
name = "installed-nbgv-consumer"
dynamic = ["version"]

[tool.hatch.version]
source = "nbgv"

[tool.hatch.version.nbgv]
version-field = "SemVer2"
channel = "public-index"
""",
        encoding="utf-8",
    )
    (project / "version.json").write_text(
        '{"version":"1.2.3-beta.{height}",'
        '"publicReleaseRefSpec":["^refs/heads/consumer$"]}',
        encoding="utf-8",
    )
    # CI and Release can supply a GitHub Actions projection for the outer
    # checkout. This fixture must derive its ref and commit from its own Git.
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("GIT_", "GITHUB_", "NBGV_"))
    }
    git = shutil.which("git")
    if git is None:
        message = "Git is required for the installed plugin consumer"
        raise FileNotFoundError(message)
    for args in (
        ["init", "--template=", "--initial-branch=consumer"],
        ["add", "."],
        [
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "-c",
            "commit.gpgSign=false",
            "-c",
            "core.hooksPath=.git/hooks",
            "commit",
            "-m",
            "Set up consumer",
        ],
    ):
        subprocess.run(  # noqa: S603 -- All Git arguments are fixed above.
            [git, *args],
            cwd=project,
            env=env,
            check=True,
            capture_output=True,
        )

    dist = importlib.metadata.distribution("nbgv-python")
    basename = "nbgv-python.exe" if os.name == "nt" else "nbgv-python"
    script = Path(sys.executable).with_name(basename).resolve()
    if dist.version != version or script not in {
        _installed_path(dist, file) for file in dist.files or ()
    }:
        message = "Installed nbgv-python script is not part of the candidate"
        raise ValueError(message)
    env["NBGV_PYTHON_COMMAND"] = "dotnet tool run nbgv"
    metadata = subprocess.run(
        [sys.executable, "-I", "-m", "hatchling", "metadata"],
        cwd=project,
        env=env,
        check=True,
        capture_output=True,
    )
    cli = subprocess.run(  # noqa: S603 -- The installed inventory binds the launcher.
        [str(script), "get-version", "--format", "json"],
        cwd=project,
        env=env,
        check=True,
        capture_output=True,
    )
    hatch_version = json.loads(metadata.stdout)["version"]
    semver = json.loads(cli.stdout)["SemVer2"]
    if hatch_version != "1.2.3b1" or semver != "1.2.3-beta.1":
        message = "Installed Hatch version or CLI SemVer2 differs"
        raise ValueError(message)
    return {"hatch-version": hatch_version, "semver2": semver}


def _installed_requirements(requires: list, root: Path) -> bool:
    """Declared runtime requirements resolve from this venv, not the base."""
    for value in requires:
        # Only a product declaring requirements has packaging installed here.
        from packaging.requirements import Requirement  # noqa: PLC0415

        dependency = importlib.metadata.distribution(Requirement(value).name)
        if not _installed_path(dependency, "").is_relative_to(root):
            return False
    return True


def index_facts(path: Path, name: str, version: str) -> dict:
    """Interpret Simple Index coordinates through maintained packaging."""
    from packaging.specifiers import SpecifierSet  # noqa: PLC0415
    from packaging.utils import (  # noqa: PLC0415
        canonicalize_name,
        parse_sdist_filename,
        parse_wheel_filename,
    )
    from packaging.version import Version  # noqa: PLC0415

    index = json.loads(path.read_bytes())
    api = Version(index["meta"]["api-version"])
    if (
        api.major != 1
        or api.is_prerelease
        or not isinstance(index["files"], list)
    ):
        message = "Unsupported Simple Index metadata"
        raise ValueError(message)
    expected_name = canonicalize_name(name)
    matches_name = canonicalize_name(index["name"]) == expected_name
    expected_version = Version(version)
    selected = []
    if len(index["files"]) > MAX_INDEX_FILES:
        message = "Simple Index inventory exceeds its bound"
        raise ValueError(message)
    for entry in index["files"]:
        filename = entry["filename"]
        identity = (
            parse_wheel_filename(filename)
            if filename.endswith(".whl")
            else parse_sdist_filename(filename)
        )
        matches_name = matches_name and identity[0] == expected_name
        if identity[1] != expected_version:
            continue
        yanked = entry.get("yanked", False)
        if not isinstance(yanked, (bool, str)):
            message = "Unsupported native file visibility"
            raise TypeError(message)
        requires_python = entry.get("requires-python")
        if requires_python is not None:
            SpecifierSet(requires_python)
        selected.append(
            {
                "filename": filename,
                "url": entry["url"],
                "sha256": entry["hashes"]["sha256"],
                "yanked": yanked is not False,
                "size": entry.get("size"),
            }
        )
    return {"matches_name": matches_name, "files": selected}


PROJECT_FACTS = {
    "identity": "native_identity",
    "version-facts": "native_version_facts",
    "static-version-facts": "native_static_version_facts",
}


def _dispatch() -> dict | list:
    match sys.argv[1:]:
        case [command, project] if command in PROJECT_FACTS:
            return globals()[PROJECT_FACTS[command]](Path(project))
        case ["outputs", directory, name, version, quality, *extra]:
            proj = Path(extra[0]) if extra else None
            return inspect_outputs(
                Path(directory), name, version, quality, project_dir=proj
            )
        case ["archive", path, name, version, quality, *extra]:
            proj = Path(extra[0]) if extra else None
            return inspect_archive(
                Path(path), name, version, quality, project_dir=proj
            )
        case ["consume", name, version, quality, *extra]:
            proj = Path(extra[0]) if extra else None
            apis = json.loads(extra[1]) if len(extra) > 1 else None
            return consume(
                name, version, quality, project_dir=proj, api_override=apis
            )
        case ["nbgv-consumer", checkout, version]:
            return nbgv_consumer(Path(checkout), version)
        case ["index-facts", path, name, version]:
            return index_facts(Path(path), name, version)
        case _:
            message = "Invalid package helper request"
            raise ValueError(message)


def main() -> int:
    """Emit complete facts or a sanitized terminal failure."""
    try:
        result = _dispatch()
    except Exception as error:  # noqa: BLE001 -- Native failures yield no partial facts.
        sys.stderr.write(
            f"Python package check failed ({type(error).__name__}).\n"
        )
        return 1
    else:
        sys.stdout.write(json.dumps(result, sort_keys=True) + "\n")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
