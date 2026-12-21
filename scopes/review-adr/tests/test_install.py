"""Install the skill alongside a second local dependency and replay its lock."""

import shutil
import subprocess
from pathlib import Path

import pytest


def contents(directory: Path) -> dict[Path, bytes]:
    return {
        file.relative_to(directory): file.read_bytes()
        for file in directory.rglob("*")
        if file.is_file()
    }


def check_deployment(workspace: Path, bundle: Path) -> None:
    installed = workspace / ".agents/skills" / bundle.name
    assert contents(installed) == contents(bundle)


@pytest.mark.apm
def test_frozen_replay(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APM_HOME", str(tmp_path / "apm-home"))
    producer = tmp_path / "producer"
    consumer = tmp_path / "consumer"
    replay = tmp_path / "replay"
    for repo in (producer, consumer, replay):
        subprocess.run(["git", "init", "-q", repo], check=True)

    package = producer / "scopes/review-adr/src/review-adr"
    shutil.copytree(Path(__file__).resolve().parents[1] / "src/review-adr", package)
    template = package / "templates/decision.md"
    template.parent.mkdir(exist_ok=True)
    template.write_text("# Example decision\n", encoding="utf-8")
    test_file = producer / "scopes/review-adr/tests/test_install.py"
    test_file.parent.mkdir()
    shutil.copyfile(__file__, test_file)
    # A consumer may also depend on a classic APM package rooted at src.
    other = producer / "scopes/other/src"
    other_skill = other / ".apm/skills/review-other"
    other_skill.mkdir(parents=True)
    (other / "apm.yml").write_text(
        "name: review-other\nversion: 0.1.0\ndescription: A second local skill.\n",
        encoding="utf-8",
    )
    (other_skill / "SKILL.md").write_text(
        "---\nname: review-other\ndescription: Exercise a second local package.\n---\n\n# Review\n",
        encoding="utf-8",
    )
    (consumer / "apm.yml").write_text(
        """name: test-consumer
version: 0.1.0
targets: [agent-skills]
dependencies:
    apm:
        - path: ../producer/scopes/review-adr/src/review-adr
        - path: ../producer/scopes/other/src
""",
        encoding="utf-8",
    )

    subprocess.run(["apm", "install", "--no-frozen"], cwd=consumer, check=True)
    lock = (consumer / "apm.lock.yaml").read_bytes()
    for filename in ("apm.yml", "apm.lock.yaml"):
        shutil.copyfile(consumer / filename, replay / filename)
    test_file.write_bytes(test_file.read_bytes() + b"\n# Test-only change.\n")
    subprocess.run(["apm", "install", "--frozen"], cwd=replay, check=True)
    for workspace in (consumer, replay):
        check_deployment(workspace, package)
        check_deployment(workspace, other_skill)
    assert (replay / "apm.lock.yaml").read_bytes() == lock

    source = package / "SKILL.md"
    original = contents(replay / ".agents/skills")
    source.write_bytes(source.read_bytes() + b"\nCheck the scope.\n")
    failed = subprocess.run(
        ["apm", "install", "--frozen"], cwd=replay, capture_output=True, text=True
    )
    assert failed.returncode != 0
    assert "content differs from its locked snapshot" in failed.stdout + failed.stderr
    assert (replay / "apm.lock.yaml").read_bytes() == lock
    assert contents(replay / ".agents/skills") == original

    subprocess.run(["apm", "install", "--no-frozen"], cwd=replay, check=True)
    subprocess.run(["apm", "install", "--frozen"], cwd=replay, check=True)
    check_deployment(replay, package)
    check_deployment(replay, other_skill)
