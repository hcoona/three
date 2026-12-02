"""Print committed tool versions as GitHub Actions output lines.

Root mise.lock selects every tool except the .NET SDK, which global.json
selects. The repository framework profile selects an installation-only SDK
provider. Workflows read versions once instead of repeating them as literals.
"""

from __future__ import annotations

import argparse
import json
import re
import tomllib
from pathlib import Path

EXACT = re.compile(r"\A\d+(?:\.\d+)+\Z")
JAVA = re.compile(
    r"\A(?:[a-z][a-z0-9-]*-)?\d+(?:\.\d+)+(?:\+\d+(?:\.[A-Za-z0-9]+)*)?\Z"
)


def locked_version(root: Path, tool: str) -> str:
    """Return the single exact committed version of one tool."""
    if tool == "dotnet":
        source = "global.json sdk.version"
        sdk = json.loads((root / "global.json").read_text(encoding="utf-8"))
        versions = {sdk.get("sdk", {}).get("version")}
    elif tool == "z3-solver":
        source = "uv.lock z3-solver package"
        lock = tomllib.loads((root / "uv.lock").read_text(encoding="utf-8"))
        versions = {
            package.get("version")
            for package in lock["package"]
            if package["name"] == tool
        }
    else:
        profile = tool == "dotnet-frameworks"
        path = (
            Path("eng/dotnet-frameworks/mise.lock")
            if profile
            else Path("mise.lock")
        )
        key = "dotnet" if profile else tool
        source = f"{path} [[tools.{key}]]"
        lock = tomllib.loads((root / path).read_text(encoding="utf-8"))
        entries = lock.get("tools", {}).get(key, [])
        versions = {entry.get("version") for entry in entries}
    if len(versions) != 1:
        message = f"{tool}: {source} must select exactly one version"
        raise ValueError(message)
    (version,) = versions
    pattern = JAVA if tool == "java" else EXACT
    if not isinstance(version, str) or not pattern.fullmatch(version):
        message = f"{tool}: {source} is not an exact version: {version!r}"
        raise ValueError(message)
    return version


def main() -> int:
    """Print one name=version line per requested tool."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tools", nargs="+")
    parser.add_argument("--root", type=Path, default=Path())
    options = parser.parse_args()
    try:
        lines = [
            f"{tool}={locked_version(options.root, tool)}"
            for tool in options.tools
        ]
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from error
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
