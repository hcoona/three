"""Run the locked workspace type check when its committed inputs change."""

from __future__ import annotations

import argparse
import os
import subprocess
import tempfile
import tomllib
from pathlib import Path, PurePosixPath

from workflow_delivery_v3_hk import changed_paths

SHARED_INPUTS = {
    ".config/dotnet-tools.json",
    ".config/uv/uv.toml",
    ".github/workflows/ci.yml",
    ".python-version",
    "eng/scripts/check_python_types.py",
    "eng/scripts/workflow_delivery_v3_hk.py",
    "global.json",
    "mise.lock",
    "mise.toml",
    "pyproject.toml",
    "uv.lock",
    "uv.toml",
}
MEMBER_INPUT_NAMES = {
    "py.typed",
    "pyproject.toml",
    "pyrefly.toml",
    "version.json",
}
MEMBER_INPUT_SUFFIXES = {".ipynb", ".py", ".pyi"}


def _toml_at(root: Path, revision: str, path: str) -> dict:
    source = subprocess.check_output(
        ["git", "show", f"{revision}:{path}"], cwd=root, text=True
    )
    return tomllib.loads(source)


def _locked_members(root: Path, revision: str) -> set[PurePosixPath]:
    lock = _toml_at(root, revision, "uv.lock")
    members = set(lock["manifest"]["members"])
    paths = {
        path
        for package in lock["package"]
        if package["name"] in members
        for kind, path in package["source"].items()
        if kind in {"editable", "virtual"} and path != "."
    }
    return {PurePosixPath(path) for path in paths}


def _member_input(path: PurePosixPath, members: set[PurePosixPath]) -> bool:
    if path.name == "version.json" and any(
        member.is_relative_to(path.parent) for member in members
    ):
        return True
    return (
        path.name in MEMBER_INPUT_NAMES or path.suffix in MEMBER_INPUT_SUFFIXES
    ) and any(path.is_relative_to(member) for member in members)


def selected(root: Path, base: str, candidate: str, *, full: bool) -> bool:
    """Select from the same committed endpoint pair as source conformance."""
    if full:
        return True
    changes = changed_paths(root, base, candidate)
    if SHARED_INPUTS.intersection(changes):
        return True
    members = _locked_members(root, base) | _locked_members(root, candidate)
    return any(_member_input(PurePosixPath(path), members) for path in changes)


def _validate_includes(root: Path, candidate: str) -> None:
    config = _toml_at(root, candidate, "pyproject.toml")
    includes = set(config["tool"]["pyrefly"]["project-includes"])
    members = {path.as_posix() for path in _locked_members(root, candidate)}
    if includes != members:
        message = (
            f"Pyrefly project-includes must match locked uv member roots. "
            f"Missing: {sorted(members - includes)}. "
            f"Unexpected: {sorted(includes - members)}."
        )
        raise SystemExit(message)


def main() -> int:
    """Select and run Pyrefly in an environment owned by this invocation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--full", choices=["true", "false"], required=True)
    args = parser.parse_args()
    root = Path.cwd()
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], text=True
    ).strip()
    if args.candidate != head:
        parser.error("the checkout must be at the tested candidate commit")
    if not selected(root, args.base, head, full=args.full == "true"):
        print(
            "Skipping Pyrefly because no workspace type inputs changed.",
            flush=True,
        )
        return 0

    _validate_includes(root, head)
    print("Checking the locked Python workspace with Pyrefly.", flush=True)
    with tempfile.TemporaryDirectory(
        prefix="python-types-", dir=os.environ.get("RUNNER_TEMP")
    ) as directory:
        env = {
            **os.environ,
            "UV_PROJECT_ENVIRONMENT": str(Path(directory) / "venv"),
        }
        subprocess.run(
            ["uv", "sync", "--locked", "--all-packages"], env=env, check=True
        )
        return subprocess.run(
            [
                "uv",
                "run",
                "--locked",
                "--no-sync",
                "pyrefly",
                "check",
                "--config",
                "pyproject.toml",
                "--progress-bar",
                "no",
            ],
            env=env,
            check=False,
        ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
