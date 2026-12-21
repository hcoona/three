"""Exercise the published host without launching an SDK conversation."""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

from .lite_workspace.capture import install_proxy
from .lite_workspace.evidence import OWNER


@pytest.fixture(scope="module")
def output(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("distribution")
    output = work / "published"
    subprocess.run(
        [
            "dotnet",
            "publish",
            OWNER / "src/LiteAgensh.csproj",
            "-c",
            "Release",
            "-p:RestoreLockedMode=true",
            "--artifacts-path",
            work / "build",
            "-o",
            output,
        ],
        check=True,
    )
    notice = "THIRD-PARTY-NOTICES.txt"
    assert (output / notice).read_bytes() == (OWNER / notice).read_bytes()
    assert not list(output.glob("LiteAgensh.*Trace*"))
    return output


@pytest.mark.parametrize("policy", ["deny", "trusted"])
def test_published_init(tmp_path: Path, output: Path, policy: str) -> None:
    host = ["dotnet", output / "LiteAgensh.dll"]
    proxy = install_proxy(tmp_path / "bin").parent
    git = shutil.which("git")
    assert git
    state = tmp_path / "state"
    goal = tmp_path / "goal.md"
    goal.write_text("# Keep this checkout local\n")
    request = tmp_path / "config.yaml"
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("GIT_", "WORKSPACE_TRACE_"))
    }
    env.update(
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
        WORKSPACE_TRACE_GIT=git,
        WORKSPACE_TRACE_INIT=str(state),
        PATH=os.pathsep.join(
            [str(proxy), str(Path(sys.executable).parent), env["PATH"]]
        ),
    )
    fields = {
        "statePath": "state",
        "repositoryPath": "local",
        "goalFile": goal.name,
        "createRepository": True,
    }
    request.write_text(json.dumps(fields | {"nativePermissionPolicy": "invalid"}))
    command = [*host, "init", "--config", request]
    invalid = subprocess.run(
        command, cwd=output, env=env, text=True, capture_output=True, check=False
    )
    assert (
        invalid.returncode == 1
        and json.loads(invalid.stdout)["code"] == "invalid_config"
    )
    assert not state.exists() and not (tmp_path / "local").exists()
    if policy == "trusted":
        fields["nativePermissionPolicy"] = policy
    request.write_text(json.dumps(fields))
    data = json.loads(subprocess.check_output(command, cwd=output, env=env))["data"]
    assert data["phase"] == "Idle" and data["meter"] == 0 and len(data["peers"]) == 2
    rows = [
        json.loads(line) for line in (state / "bindings.jsonl").read_text().splitlines()
    ]
    assert len(rows) == 3
    for row in rows:
        assert (
            row["init_state"] == "initializing"
            and row["base_commit"] == data["targetOid"]
        )
        assert row["goal"] == goal.read_text()
        resolved = json.loads(row["configuration_json"])
        assert resolved["statePath"] == str(state)
        assert resolved["repositoryPath"] == str(tmp_path / "local")
        assert resolved["goalFile"] == str(goal)
        assert resolved["nativePermissionPolicy"] == policy
    request.unlink()
    goal.unlink()
    observed = json.loads(
        subprocess.check_output(
            [*host, "status", "--state", state], cwd=output, env=env
        )
    )
    assert observed["ok"] and observed["data"] == data
    with closing(
        sqlite3.connect((state / "run.sqlite").as_uri() + "?mode=ro", uri=True)
    ) as db:
        assert db.execute("PRAGMA journal_mode").fetchone() == ("wal",)
        assert db.execute(
            "SELECT value FROM meta WHERE key='init_state'"
        ).fetchone() == ("ready",)
        assert db.execute("SELECT COUNT(*) FROM session_meters").fetchone() == (0,)


def test_demo_paths() -> None:
    example = (OWNER / "examples/run.yaml").read_text().splitlines()
    schema = json.loads((OWNER / "schemas/run.schema.json").read_bytes())
    assert schema["additionalProperties"] is False
    assert schema["required"] == ["repositoryPath", "statePath", "goalFile"]
    for key, name in [("statePath", "run"), ("repositoryPath", "repo")]:
        (value,) = [
            line.split(": ", 1)[1] for line in example if line.startswith(key + ": ")
        ]
        assert (OWNER / "examples" / value).resolve() == OWNER.parents[2] / (
            "lite-agensh-demo-" + name
        )
    assert (
        "goalFile: ./goal.md" in example
        and (OWNER / "examples/goal.md").read_text().strip()
    )
    assert "nativePermissionPolicy: trusted" in example
    assert set(schema["properties"]["nativePermissionPolicy"]["enum"]) == {
        "deny",
        "trusted",
    }
