"""Git-only scope hints shared by local review and full CI."""

import os
import subprocess
from pathlib import Path


def git(root: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=root)


def review_scope(
    root: Path,
    base: str,
    candidate: str | None = None,
    *,
    inventory: dict[str, str] | None = None,
) -> dict[str, list[str]]:
    """Show both sides of moves. These are review prompts, not test filters."""
    old = (
        git(root, "rev-parse", "--verify", "--end-of-options", base + "^{commit}")
        .decode()
        .strip()
    )
    end = [candidate] if candidate is not None else []
    fields = git(
        root, "diff", "--no-renames", "--name-status", "-z", old, *end, "--"
    ).split(b"\0")[:-1]
    changes = {
        os.fsdecode(file): status.decode()
        for status, file in zip(fields[::2], fields[1::2], strict=True)
    }
    if candidate is None:
        for raw in git(root, "ls-files", "-z", "--others", "--exclude-standard").split(
            b"\0"
        ):
            if raw:
                changes[os.fsdecode(raw)] = "A"
    if inventory is not None:
        inventory.update(changes)
    review: dict[str, list[str]] = {"deleted": [], "criteria": [], "automation": []}
    for name, status in sorted(changes.items()):
        file = Path(name)
        if status == "D":
            review["deleted"].append(name)
        if {"tests", "specs", "verification", "docs"} & set(file.parts):
            review["criteria"].append(name)
        reader = any(
            file.is_relative_to(area)
            for area in (
                "scopes/eng/src",
                "repo/verification/catalog",
                "eng/src",
                "verification/catalog",
            )
        )
        build = file.suffix.lower() in {".csproj", ".props", ".targets"}
        if build or file.name == "repoCatalog.pkl":
            # A new ancestor can change effective imports without a project edit.
            review["guidance"] = [
                "repo/docs/02-architecture/repository-layout.md#msbuild-imports",
                "repo/verification/component-layout.md#shared-properties-and-package-versions",
            ]
        if (
            reader
            or file.parts[0] in {"scripts", ".github"}
            or file.is_relative_to("repo/scripts")
            or file.parent.parts[-2:] == (".apm", "hooks")
            or file.name
            in {
                "hk.pkl",
                "repoCatalog.pkl",
                "AGENTS.md",
                "SKILL.md",
                "pyproject.toml",
                "Gemfile",
                "Gemfile.lock",
                "Rakefile",
                ".rspec",
                ".rspec-local",
                ".standard.yml",
                "uv.lock",
                "package.json",
                "pnpm-workspace.yaml",
                "pnpm-lock.yaml",
                "aube-lock.yaml",
                "mise.toml",
                "mise.lock",
                "dotnet-tools.json",
                "apm.yml",
                "apm.lock.yaml",
                "global.json",
            }
            or file.parts[-2:] == (".bundle", "config")
            or file.name.casefold().endswith(".gemspec")
            or file.name.casefold() in {"nuget.config", "packages.lock.json"}
            or file.match("packages.*.lock.json", case_sensitive=False)
            or file.name.startswith(("tsconfig", "vitest.config"))
            or build
        ):
            review["automation"].append(name)
    if review["automation"]:
        review.setdefault("guidance", []).append(
            "repo/docs/02-architecture/engineering-platform.md#where-to-add-behavior"
        )
    return review
