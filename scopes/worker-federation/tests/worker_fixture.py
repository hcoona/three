"""Stage only the private Worker sources, frozen build inputs and the synthetic peer."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import yaml

OWNER = Path(__file__).resolve().parents[1]
ROOT = OWNER.parents[1]
DEPLOYER = OWNER.parent / "cloudflare-worker-deployer"
BROKER = OWNER.parent / "r2-oidc-broker"
PARTICIPANTS = (DEPLOYER, BROKER)


def stage(work: Path) -> Path:
    # This is a test fixture, not the workspace build or the three Vitest runs.
    # Only dependency resolution inputs are present during installation.
    manifests = ["package.json", "pnpm-lock.yaml", "pnpm-workspace.yaml"]
    workspace = yaml.safe_load((ROOT / "pnpm-workspace.yaml").read_text())
    for owner in PARTICIPANTS:
        manifests.append((owner / "package.json").relative_to(ROOT).as_posix())
    for relative in [*manifests, *workspace["patchedDependencies"].values()]:
        path = Path(relative)
        assert not path.is_absolute() and ".." not in path.parts
        assert (ROOT / path).resolve() == ROOT / path
        target = work / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, target)
    subprocess.run(
        [
            "pnpm",
            "--filter",
            "@hcoona/cloudflare-worker-deployer",
            "install",
            "--offline",
            "--frozen-lockfile",
            "--ignore-scripts",
        ],
        cwd=work,
        check=True,
        timeout=60,
    )
    for owner in PARTICIPANTS:
        shutil.copytree(owner / "src", work / owner.relative_to(ROOT) / "src")
    for file in (OWNER / "tests").glob("*.mjs"):
        target = work / file.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(file, target)
    return work


def mutation(source: Path, work: Path, owner: Path, before: str, after: str) -> Path:
    # Keep the control and the clean call independent even on failure.
    copy = shutil.copytree(
        source,
        work / "changed",
        symlinks=True,
        ignore=shutil.ignore_patterns("broker-v1.mjs"),
    )
    path = copy / owner.relative_to(ROOT) / "src/index.js"
    text = path.read_text()
    assert text.count(before) == 1
    path.write_text(text.replace(before, after))
    return copy


def observe(work: Path, data: dict[str, Any]) -> list[dict[str, Any]]:
    node = shutil.which("node")
    assert node
    if data["scenarios"]:
        # Use the actual reviewed image in the handoff, not the inert schema
        # example or the dependency tree of a prior workspace build.
        root = work / DEPLOYER.relative_to(ROOT)
        assert not (root / "broker-v1.mjs").exists()
        subprocess.run(
            [
                "pnpm",
                "exec",
                "rolldown",
                "../r2-oidc-broker/src/index.js",
                "--format",
                "esm",
                "--platform",
                "browser",
                "--file",
                "broker-v1.mjs",
            ],
            cwd=root,
            check=True,
            timeout=60,
        )
    result = subprocess.run(
        [
            node,
            "--permission",
            f"--allow-fs-read={work}",
            (OWNER / "tests/observe.mjs").relative_to(ROOT),
        ],
        cwd=work,
        input=json.dumps(data),
        env={"HOME": str(work), "TMPDIR": str(work), "LANG": "C.UTF-8"},
        stdout=subprocess.PIPE,
        text=True,
        check=True,
        timeout=60,
    )
    output = json.loads(result.stdout)
    assert len(output) == len(data["examples"]) + len(data["scenarios"])
    assert isinstance(output, list) and all(isinstance(row, dict) for row in output)
    return output
