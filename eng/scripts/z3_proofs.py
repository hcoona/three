"""Discover and run repository Z3 proof suites."""

from __future__ import annotations

import argparse
import ast
import contextlib
import importlib.metadata
import importlib.util
import json
import re
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from collections.abc import Iterator

ROOT = Path(__file__).resolve().parents[2]
SUITE_TIMEOUT_SECONDS = 1200
CASE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
PASS_OUTCOMES = frozenset({"sat", "unsat", "proved", "decoded", "validated"})
METADATA_KEYS = frozenset({"PROOF_CASES", "PROOF_INPUTS"})
SUITE_SUFFIX = ("proofs", "z3", "suite.py")
RESULT_FIELD_COUNT = 3


class SuiteError(Exception):
    """An invalid suite declaration or failed proof check."""


class Suite(NamedTuple):
    """A module and its declared proof cases and source inputs."""

    module: str
    cases: tuple[str, ...]
    inputs: tuple[str, ...]


def _is_suite(path: PurePosixPath) -> bool:
    return (
        len(path.parts) > len(SUITE_SUFFIX) + 1
        and path.parts[0] == "src"
        and path.parts[-len(SUITE_SUFFIX) :] == SUITE_SUFFIX
    )


def _repository_files(*, tracked: bool) -> tuple[PurePosixPath, ...]:
    command = ["git", "ls-files", "--cached", "-z"]
    if not tracked:
        command.extend(("--others", "--exclude-standard"))
    result = subprocess.run(
        command, cwd=ROOT, check=True, stdout=subprocess.PIPE
    )
    return tuple(
        sorted(
            {
                PurePosixPath(path)
                for path in result.stdout.decode("utf-8").split("\0")
                if path
            },
        ),
    )


def _assignments(
    tree: ast.Module,
) -> Iterator[tuple[ast.Name, ast.expr | None]]:
    for statement in tree.body:
        if isinstance(statement, ast.Assign):
            for target in statement.targets:
                if isinstance(target, ast.Name):
                    yield target, statement.value
        elif isinstance(statement, ast.AnnAssign) and isinstance(
            statement.target,
            ast.Name,
        ):
            yield statement.target, statement.value


def _literal_tuple(value: ast.expr | None, key: str) -> tuple[str, ...]:
    if not isinstance(value, ast.Tuple):
        message = f"{key} must be a literal tuple of strings"
        raise SuiteError(message)
    entries = ast.literal_eval(value)
    if not all(isinstance(entry, str) for entry in entries):
        message = f"{key} must be a literal tuple of strings"
        raise SuiteError(message)
    return entries


def _declared_metadata(tree: ast.Module) -> dict[str, tuple[str, ...]]:
    metadata: dict[str, tuple[str, ...]] = {}
    for target, value in _assignments(tree):
        key = target.id
        if key not in METADATA_KEYS:
            continue
        if key in metadata:
            message = f"{key} is declared more than once"
            raise SuiteError(message)
        metadata[key] = _literal_tuple(value, key)
    cases = metadata.get("PROOF_CASES", ())
    if (
        not cases
        or len(cases) != len(set(cases))
        or any(not CASE_ID.fullmatch(case) for case in cases)
    ):
        message = "PROOF_CASES must contain unique, stable case identifiers"
        raise SuiteError(message)
    return metadata


def _suite_metadata(module: PurePosixPath) -> dict[str, tuple[str, ...]]:
    path = ROOT / module
    try:
        tree = ast.parse(path.read_bytes(), filename=module.as_posix())
        return _declared_metadata(tree)
    except (OSError, ValueError, SyntaxError, SuiteError) as error:
        message = f"{module}: {error}"
        raise SuiteError(message) from error


def _source_path(value: str) -> PurePosixPath:
    path = PurePosixPath(value)
    if (
        not path.parts
        or path.is_absolute()
        or ".." in path.parts
        or "\\" in value
        or ":" in value
        or value != path.as_posix()
    ):
        message = f"expected a repository-relative path, got {value!r}"
        raise SuiteError(message)
    return path


def _suite_inputs(
    module: PurePosixPath,
    declared: tuple[str, ...],
    files: tuple[PurePosixPath, ...],
) -> tuple[str, ...]:
    inputs = {path for path in files if path.is_relative_to(module.parent)}
    for value in declared:
        path = _source_path(value)
        matched = {
            candidate for candidate in files if candidate.is_relative_to(path)
        }
        if not matched:
            message = (
                f"{module}: PROOF_INPUTS entry {value!r} has no source files"
            )
            raise SuiteError(message)
        inputs.update(matched)
    return tuple(sorted(path.as_posix() for path in inputs))


def _discover(*, tracked: bool, module: str | None = None) -> list[Suite]:
    files = _repository_files(tracked=tracked)
    suites = []
    for path in files:
        if not _is_suite(path) or (
            module is not None and path.as_posix() != module
        ):
            continue
        if not tracked and not (ROOT / path).is_file():
            continue
        metadata = _suite_metadata(path)
        cases = tuple(sorted(metadata["PROOF_CASES"]))
        inputs = _suite_inputs(path, metadata.get("PROOF_INPUTS", ()), files)
        suites.append(Suite(path.as_posix(), cases, inputs))
    return sorted(suites)


def _require_solver(planned: str | None) -> None:
    helper = Path(__file__).with_name("locked_tool_versions.py")
    locked = runpy.run_path(str(helper))["locked_version"](ROOT, "z3-solver")
    if planned is not None and planned != locked:
        message = (
            f"planned z3-solver {planned} disagrees with uv.lock ({locked})"
        )
        raise SuiteError(message)
    try:
        installed = importlib.metadata.version("z3-solver")
    except importlib.metadata.PackageNotFoundError as error:
        message = f"z3-solver {locked} is required from the locked uv z3 group"
        raise SuiteError(message) from error
    if installed != locked:
        message = (
            f"installed z3-solver {installed} disagrees with uv.lock ({locked})"
        )
        raise SuiteError(message)


def _check_result(
    item: object,
    remaining: set[str],
    *,
    module: PurePosixPath,
) -> None:
    if (
        not isinstance(item, tuple)
        or len(item) != RESULT_FIELD_COUNT
        or not all(isinstance(value, str) for value in item)
    ):
        message = f"{module}: invalid proof observation {item!r}"
        raise SuiteError(message)
    case, expected, observed = item
    if case not in remaining:
        message = f"{module}: unexpected or duplicate proof case {case!r}"
        raise SuiteError(message)
    if expected not in PASS_OUTCOMES or observed != expected:
        message = (
            f"{module}: {case} expected {expected!r}, observed {observed!r}"
        )
        raise SuiteError(message)
    remaining.remove(case)


def _check_suite(module: PurePosixPath, planned: str | None) -> tuple[str, ...]:
    _require_solver(planned)
    cases = tuple(sorted(_suite_metadata(module)["PROOF_CASES"]))
    path = ROOT / module
    spec = importlib.util.spec_from_file_location("_repository_z3_suite", path)
    if spec is None or spec.loader is None:
        message = f"{module}: cannot load proof suite"
        raise SuiteError(message)
    suite = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = suite
    sys.path.append(str(path.parent))
    remaining = set(cases)
    try:
        spec.loader.exec_module(suite)
        for item in suite.run_proofs():
            _check_result(item, remaining, module=module)
    except SuiteError:
        raise
    except (Exception, SystemExit) as error:
        message = f"{module}: {type(error).__name__}: {error}"
        raise SuiteError(message) from error
    if remaining:
        message = (
            f"{module}: missing proof cases: {', '.join(sorted(remaining))}"
        )
        raise SuiteError(message)
    return cases


def _execute_suite(suite: Suite, planned: str | None) -> None:
    command = [
        sys.executable,
        "-I",
        str(Path(__file__).resolve()),
        "run",
        suite.module,
        "--internal-check-suite",
    ]
    if planned is not None:
        command.extend(("--solver-version", planned))
    try:
        result = subprocess.run(
            command,
            cwd=ROOT,
            check=False,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            timeout=SUITE_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        message = (
            f"{suite.module}: timed out after {SUITE_TIMEOUT_SECONDS} seconds"
        )
        raise SuiteError(message) from error
    if result.returncode or result.stdout.strip() != json.dumps(suite.cases):
        message = (
            f"{suite.module}: proof execution did not complete successfully"
        )
        raise SuiteError(message)


def _write_report(path: Path, suite: Suite) -> None:
    report = [{"id": case, "status": "passed"} for case in suite.cases]
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=path.parent,
        delete=False,
    ) as output:
        temporary = Path(output.name)
        try:
            output.write(json.dumps(report, indent=2) + "\n")
            output.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def _run(arguments: argparse.Namespace) -> None:
    if arguments.worker:
        module = _source_path(arguments.module)
        if not _is_suite(module):
            message = f"{module}: invalid proof suite location"
            raise SuiteError(message)
        # Reserve stdout for the worker receipt and leave project logs visible.
        with contextlib.redirect_stdout(sys.stderr):
            cases = _check_suite(module, arguments.solver_version)
        print(json.dumps(cases))
        return
    suites = _discover(
        tracked=arguments.solver_version is not None,
        module=arguments.module,
    )
    if not suites:
        message = f"no proof suite found: {arguments.module or 'src'}"
        raise SuiteError(message)
    for suite in suites:
        _execute_suite(suite, arguments.solver_version)
        if arguments.report is not None:
            _write_report(arguments.report, suite)
        print(f"{suite.module}: {len(suite.cases)} proof cases passed")


def main(argv: list[str] | None = None) -> int:
    """Parse arguments and dispatch suite discovery or execution."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list", help="List discovered suites")
    listing.add_argument(
        "--json",
        action="store_true",
        help="Emit suites, case IDs and inputs as JSON",
    )
    listing.add_argument(
        "--tracked",
        action="store_true",
        help="Select files from the Git index",
    )
    run = commands.add_parser("run", help="Run one or all proof suites")
    run.add_argument(
        "module", nargs="?", help="Repository-relative suite.py path"
    )
    run.add_argument(
        "--report", type=Path, help="Write a named report for one suite"
    )
    run.add_argument(
        "--solver-version", help="Require the solver version from a CI plan"
    )
    run.add_argument(
        "--internal-check-suite",
        dest="worker",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    arguments = parser.parse_args(argv)
    if (
        arguments.command == "run"
        and (arguments.report is not None or arguments.worker)
        and arguments.module is None
    ):
        parser.error("a report or worker requires exactly one module")
    try:
        if arguments.command == "list":
            suites = _discover(tracked=arguments.tracked)
            if arguments.json:
                print(json.dumps([suite._asdict() for suite in suites]))
            else:
                print("\n".join(suite.module for suite in suites))
        else:
            _run(arguments)
    except (
        OSError,
        ValueError,
        subprocess.SubprocessError,
        SuiteError,
    ) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
