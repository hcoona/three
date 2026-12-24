"""Common finite checks for Three's Worker apps and their joint contract."""

import re
from pathlib import Path
from subprocess import CompletedProcess
from typing import NamedTuple

from repo.tests.sany import modules, sany
from repo.tests.tlc import expect_invariant, expect_states, run_tlc


class Search(NamedTuple):
    states: int
    branches: int = 0


class Action(NamedTuple):
    property: str
    abstract: str = ""


def check_sources(owner: Path, work: Path, participants: tuple[Path, ...]) -> None:
    """SANY must see the same unique module names as TLC, not undeclared imports."""
    files = modules(owner, work)
    for participant in participants:
        for source in sorted((participant / "specs").glob("*.tla")):
            assert not source.is_symlink() and source.is_file()
            path = work / source.name
            with path.open("xb") as stream:
                stream.write(source.read_bytes())
            files.append(path)
    result = sany(work, files)
    assert result.returncode == 0, result.stdout
    for file in files:
        assert f"Semantic processing of module {file.stem}\n" in result.stdout


def check_search(result: CompletedProcess[str], expected: Search) -> None:
    expect_states(result, expected.states)
    before, success, _ = result.stdout.partition(
        "Model checking completed. No error has been found."
    )
    assert success and "\nError:" not in result.stdout, result.stdout
    if expected.branches:
        prefix = "" if expected.branches == 1 else f"{expected.branches} branches of "
        states = expected.branches * expected.states
        lines = [line for line in before.splitlines() if "temporal properties" in line]
        assert lines[-2].startswith(
            f"Checking {prefix}temporal properties for the complete state space with "
            f"{states} total distinct states at ("
        ) and lines[-1].startswith("Finished checking temporal properties in "), before


def action_name(action: Action, scopes: tuple[Path, ...]) -> str:
    # 1.7.4 prints the source span of an instantiated abstract Spec.
    if not action.abstract:
        return action.property
    (source,) = [
        path
        for root in scopes
        if (path := root / "specs" / f"{action.abstract}.tla").is_file()
    ]
    (position,) = [
        (n, line)
        for n, line in enumerate(source.read_text().splitlines(), 1)
        if line.startswith("Spec == Init ")
    ]
    n, line = position
    return f"line {n}, col {line.index('[][') + 1} to line {n}, col {len(line)} of module {action.abstract}"


def check_preset(
    owner: Path,
    tmp_path: Path,
    participants: tuple[Path, ...],
    model: str,
    config: str,
    expected: Search | Action | str,
    *,
    workers: int = 1,
) -> str:
    result = run_tlc(
        owner,
        tmp_path,
        model,
        config,
        participants=participants,
        fingerprint=0,
        workers=workers,
    )
    log = result.stdout
    assert f"Parsing file {owner}/specs/{model}.tla\n" in log
    if isinstance(expected, Search):
        check_search(result, expected)
    else:
        if isinstance(expected, Action):
            assert result.returncode == 13, log
            violation = "Action property " + action_name(
                expected, (owner, *participants)
            )
            prop = expected.property
        else:
            expect_invariant(result, expected)
            violation = "Invariant " + expected
            prop = expected
        assert prop in (owner / "verification" / f"{config}.cfg").read_text().split()
        assert re.findall("^Error: (.*)$", log, re.MULTILINE) == [
            f"{violation} is violated.",
            "The behavior up to this point is:",
        ], log
        assert "State 1: <Initial predicate>" in log and "State 2:" in log
    return log
