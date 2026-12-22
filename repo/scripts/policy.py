"""Check the conventions for repository automation, leaving product code native."""

import ast
import glob
import os
import re
import subprocess
import sys
import tomllib
from importlib import import_module
from pathlib import Path

SHELL = frozenset(".sh .bash .ksh .zsh .fish .ps1 .bat .cmd".split())
OTHER = frozenset(".js .jsx .ts .tsx .mjs .cjs .mts .cts .cs .csx .rb .pl".split())
ENTRY = Path("repo/scripts/__main__.py")


# PLATFORM-001: compatibility ceiling, not a menu of new commands.
RETAINED = frozenset(
    {
        "adr-index",
        "check-acceptance",
        "script-policy",
        "protect-inputs",
        "commit-title",
        "test-dotnet",
        "test-python",
        "test-node",
        "review-scope",
        "ci",
    }
)


def check_commands(registered: set[str]) -> None:
    extra = registered - RETAINED
    if extra:
        raise ValueError(
            f"Unexpected script commands: {', '.join(sorted(extra))}. "
            "See repo/docs/02-architecture/engineering-platform.md#where-to-add-behavior"
        )

    # The package-wide check still exercises the imports formerly made
    # by every command, including those used only by the private handoffs.
    import_module(".acceptance", __package__)
    import_module(".adr_index", __package__)
    import_module(".bootstrap", __package__)
    import_module(".ci", __package__)
    import_module(".commit_title", __package__)
    import_module(".protect_inputs", __package__)
    import_module(".review", __package__)
    import_module(".trace_input", __package__)


def python_violation(path: Path, text: str) -> str | None:
    if re.search(r"^# /// script\s*$", text, re.MULTILINE):
        return "declare dependencies in the root pyproject.toml"
    try:
        module = ast.parse(text, filename=str(path))
    except SyntaxError as exc:
        return f"invalid Python on line {exc.lineno}: {exc.msg}"
    if path != ENTRY:
        for node in module.body:
            if isinstance(node, ast.If) and any(
                isinstance(part, ast.Name) and part.id == "__name__"
                for part in ast.walk(node.test)
            ):
                return f"register commands in {ENTRY.as_posix()}"
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                return "move top-level calls into the command or a pytest test"
    if path.is_relative_to(ENTRY.parent):
        for node in ast.walk(module):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                names = [node.module]
            else:
                continue
            for name in names:
                top = name.partition(".")[0]
                if top not in sys.stdlib_module_names:
                    return f"keep script imports on the standard library (found {name})"
    return None


def violation(path: Path, root: Path, test_roots: tuple[Path, ...] = ()) -> str | None:
    parts = path.as_posix().lower().split("/")
    suffix = path.suffix.lower()
    file = root / path
    in_scripts = "scripts" in parts[:-1]
    at_root = len(parts) == 1 or (len(parts) == 2 and parts[0] == "repo")
    python_area = in_scripts or "verification" in parts[:-1]
    automation = (
        python_area
        or parts[0] in {"tools", "mise-tasks", ".mise"}
        or parts[:2] == ["repo", "build"]
    )
    if suffix in SHELL:
        return "use the repository Python runner"
    if in_scripts and (
        not path.is_relative_to(ENTRY.parent) or suffix not in {".py", ".md"}
    ):
        return "put automation modules in the repo/scripts package"
    if suffix in OTHER and (
        automation or (at_root and not path.stem.endswith(".config"))
    ):
        return "use the repository Python runner"
    if suffix == ".pkl" and path.parent.name.lower() == "verification":
        return "move executable checks into scripts"
    # Shared suites can also contain extensionless launchers. Native
    # project files beside the Python tests keep their own tooling.
    suite = suffix in ("", ".py") and any(path.is_relative_to(p) for p in test_roots)
    if not (automation or at_root or suite) or file.is_symlink():
        return None
    if not suffix:
        with file.open("rb") as stream:
            if stream.read(2) == b"#!":
                return "standalone scripts are not allowed"
    if suffix == ".py":
        if at_root or not (python_area or suite):
            return "put commands in scripts and checks in pytest"
        text = file.read_text(encoding="utf-8-sig")
        if text.startswith("#!") or (path.name == "__main__.py" and path != ENTRY):
            return f"register commands in {ENTRY.as_posix()}"
        return python_violation(path, text)
    return None


def skill_deployment(root: Path, path: Path) -> Path | None:
    """Recognize a plugin resource layout; frozen installation checks the bytes."""
    if path.suffix != ".py" or path.parent.name != "scripts" or len(path.parts) < 7:
        return None
    skill = path.parent.parent
    package = skill.parent.parent
    if (
        skill.parent.name != "skills"
        or package.parent.name != "src"
        or any(
            part.lower()
            in {"tests", "scripts", "verification", ".mise", "mise-tasks", "tools"}
            for part in skill.parts
        )
        or any((root / parent).is_symlink() for parent in path.parents)
    ):
        return None
    for item in (
        package / "apm.yml",
        package / "plugin.json",
        skill / "SKILL.md",
        path,
    ):
        if (root / item).is_symlink() or not (root / item).is_file():
            return None
    return Path(".agents/skills") / skill.name / "scripts" / path.name


def check(root: Path) -> dict[Path, Path]:
    config = root / "pyproject.toml"
    test_roots: tuple[Path, ...] = ()
    if config.is_file():
        with config.open("rb") as stream:
            pytest = tomllib.load(stream).get("tool", {}).get("pytest", {})
        test_roots = tuple(
            Path(path)
            for pattern in pytest.get("testpaths", [])
            for path in glob.iglob(pattern, root_dir=root, recursive=True)
        )
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=root,
    )
    resources: dict[Path, Path] = {}
    errors = []
    for raw in sorted(set(paths.split(b"\0")) - {b""}):
        path = Path(os.fsdecode(raw))
        if target := skill_deployment(root, path):
            if target in resources:
                errors.append(f"{path} and {resources[target]} both supply {target}")
            resources[target] = path
        elif (root / path).is_file() and (reason := violation(path, root, test_roots)):
            errors.append(f"{path}: {reason}")
    if errors:
        raise ValueError("\n".join(errors))
    return resources
